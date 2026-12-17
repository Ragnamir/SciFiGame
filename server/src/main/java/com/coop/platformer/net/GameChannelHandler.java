package com.coop.platformer.net;

import com.coop.platformer.GameConstants;
import com.coop.platformer.Log;
import com.coop.platformer.proto.GameProto;
import com.coop.platformer.session.Session;
import com.google.protobuf.InvalidProtocolBufferException;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.BinaryWebSocketFrame;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;

/**
 * Game transport.  Frames are decoded on the Netty thread and translated into
 * queued commands; no session state is read or written here, so the tick stays
 * the only place the simulation changes.
 */
final class GameChannelHandler extends SimpleChannelInboundHandler<WebSocketFrame> {
    private final Session session;
    private final WebSocketSink sink;
    private final int playerId;
    private int lastSeq;
    private long droppedInputs;

    GameChannelHandler(Session session, WebSocketSink sink, int playerId) {
        this.session = session;
        this.sink = sink;
        this.playerId = playerId;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, WebSocketFrame frame) {
        if (frame instanceof CloseWebSocketFrame) {
            ctx.close();
            return;
        }
        if (frame instanceof PingWebSocketFrame ping) {
            ctx.writeAndFlush(new PongWebSocketFrame(ping.content().retain()));
            return;
        }
        if (!(frame instanceof BinaryWebSocketFrame binary)) {
            return;
        }
        ByteBuf content = binary.content();
        byte[] payload = new byte[content.readableBytes()];
        content.getBytes(content.readerIndex(), payload);
        GameProto.ClientMessage message;
        try {
            message = GameProto.ClientMessage.parseFrom(payload);
        } catch (InvalidProtocolBufferException e) {
            sendError(GameProto.ErrorCode.PROTOCOL_MISMATCH, "undecodable frame");
            return;
        }
        switch (message.getBodyCase()) {
            case INPUTS -> handleInputs(message.getInputs());
            case TIME_SYNC -> session.submitTimeSync(playerId, message.getTimeSync().getClientTimeMs());
            case LEAVE -> session.submitDetach(playerId);
            default -> {
            }
        }
    }

    private void handleInputs(GameProto.InputBatch batch) {
        int inputs = batch.getInputsCount();
        if (inputs > GameConstants.MAX_INPUTS_PER_TICK) {
            droppedInputs += inputs - GameConstants.MAX_INPUTS_PER_TICK;
            inputs = GameConstants.MAX_INPUTS_PER_TICK;
        }
        for (int i = 0; i < inputs; i++) {
            GameProto.PlayerInput input = batch.getInputs(i);
            int seq = input.getSeq();
            if (seq <= lastSeq) {
                continue;
            }
            lastSeq = seq;
            session.submitInput(playerId, seq, input.getMoveX(), input.getMoveY(),
                    input.getAimX(), input.getAimY(), input.getButtons());
        }
    }

    private void sendError(GameProto.ErrorCode code, String text) {
        byte[] bytes = GameProto.ServerMessage.newBuilder()
                .setError(GameProto.Error.newBuilder().setCode(code).setMessage(text))
                .build()
                .toByteArray();
        sink.offer(bytes, 0, bytes.length);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        session.submitDetach(playerId);
        if (droppedInputs > 0) {
            Log.info("player " + playerId + " socket closed, dropped " + droppedInputs + " inputs");
        }
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        Log.warn("websocket error for player " + playerId + ": " + cause);
        ctx.close();
    }
}
