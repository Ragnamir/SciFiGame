/**
 * Thin wrapper around the generated protobuf static module.  Keeps the wire
 * names (camelCase from proto3) in one place and normalises the oneof
 * dispatch plus uint64 Long values so the rest of the client never touches
 * the generated types directly.
 */
import pbModule from './gen/game_pb.cjs';

const pb = pbModule;
const ServerMessage = pb.coopgame.ServerMessage;
const ClientMessage = pb.coopgame.ClientMessage;

export const MSG = {
  WELCOME: 'welcome',
  UPDATE: 'update',
  SNAPSHOT: 'snapshot',
  EVENTS: 'events',
  TIME_SYNC: 'timeSync',
  ERROR: 'error',
  CLOSED: 'closed',
};

function num(v) {
  // protobufjs Long instances carry a .toNumber() and are not plain numbers.
  return typeof v === 'object' && v !== null && 'toNumber' in v
    ? v.toNumber()
    : v;
}

export { num };

/** Normalise an ArrayBuffer or possibly-shared Uint8Array/Buffer. */
function toExactBytes(input) {
  if (input instanceof Uint8Array) {
    const view = input;
    if (view.byteOffset === 0 && view.byteLength === view.buffer.byteLength) {
      return view;
    }
    return new Uint8Array(view.buffer, view.byteOffset, view.byteLength);
  }
  return new Uint8Array(input);
}

function normalizeEntity(e) {
  if (!e || typeof e !== 'object') return e;
  const out = { ...e };
  if (out.pos) out.pos = { x: num(out.pos.x), y: num(out.pos.y) };
  if (out.vel) out.vel = { x: num(out.vel.x), y: num(out.vel.y) };
  return out;
}

/**
 * Decode a ServerMessage binary frame.  Accepts an ArrayBuffer (from a
 * WebSocket `Blob.arrayBuffer()`) or a Uint8Array (from a node socket
 * `Buffer`).  Long fields come back as plain JS numbers.
 */
export function decodeServerMessage(arrayBuffer) {
  const bytes = toExactBytes(arrayBuffer);
  const msg = ServerMessage.decode(bytes);
  const body = msg.body;
  let payload = msg[body];
  if (payload && typeof payload === 'object') {
    switch (body) {
      case MSG.WELCOME:
        payload = { ...payload, tick: num(payload.tick) };
        if (payload.timeSync) payload.timeSync = { ...payload.timeSync,
          clientTimeMs: num(payload.timeSync.clientTimeMs),
          serverTimeMs: num(payload.timeSync.serverTimeMs),
          tick: num(payload.timeSync.tick) };
        break;
      case MSG.UPDATE:
      case MSG.SNAPSHOT:
        payload = { ...payload, tick: num(payload.tick),
          entities: (payload.entities || []).map(normalizeEntity) };
        break;
      case MSG.TIME_SYNC:
        payload = { ...payload, clientTimeMs: num(payload.clientTimeMs),
          serverTimeMs: num(payload.serverTimeMs), tick: num(payload.tick) };
        break;
      case MSG.EVENTS:
        payload = { ...payload,
          events: (payload.events || []).map((e) => ({ ...e, tick: num(e.tick) })) };
        break;
      default:
        break;
    }
  }
  return { body, payload };
}

/** Encode a ClientMessage from a partial (`{ inputs: {...} }` etc). */
export function encodeClientMessage(partial) {
  return ClientMessage.encode(ClientMessage.fromObject(partial)).finish();
}

/** Encode an InputBatch payload (without the outer ClientMessage). */
export function encodeInputBatch({ playerId, inputs }) {
  return encodeClientMessage({
    inputs: {
      playerId,
      inputs: inputs.map((i) => ({
        seq: i.seq,
        moveX: i.moveX,
        moveY: i.moveY,
        buttons: i.buttons,
        aimX: i.aimX,
        aimY: i.aimY,
      })),
    },
  });
}

export function encodeTimeSync(clientTimeMs, serverTimeMs, tick) {
  return encodeClientMessage({
    timeSync: { clientTimeMs, serverTimeMs, tick },
  });
}

export function encodeLeave() {
  return encodeClientMessage({ leave: {} });
}

export const EntityKind = pb.coopgame.EntityKind;
export const EntityStateCode = pb.coopgame.EntityStateCode;
export const ErrorCode = pb.coopgame.ErrorCode;

export default { decodeServerMessage, encodeClientMessage, encodeInputBatch, MSG };