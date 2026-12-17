package com.coop.platformer.net;

import com.coop.platformer.GameConstants;
import com.coop.platformer.Log;
import com.coop.platformer.proto.GameProto;
import com.coop.platformer.session.JoinOutcome;
import com.coop.platformer.session.Session;
import com.coop.platformer.session.SessionStatus;
import com.coop.platformer.wire.ProtoMapper;
import com.google.protobuf.Message;
import com.google.protobuf.util.JsonFormat;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpHeaderValues;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http.QueryStringDecoder;
import java.nio.charset.StandardCharsets;

/**
 * HTTP control plane: create a session, join it, read its status.
 *
 * <p>Bodies are protobuf binary by default; {@code ?format=json} switches to the
 * canonical protobuf JSON mapping so a browser client can use the same schema
 * without a codec.  The game tick itself never touches this path.
 */
final class HttpApi {
    private HttpApi() {
    }

    static void handle(ChannelHandlerContext ctx, FullHttpRequest request, SessionRegistry registry,
                       String publicWsBase) {
        QueryStringDecoder query = new QueryStringDecoder(request.uri());
        String path = query.path();
        boolean json = "json".equalsIgnoreCase(first(query, "format"));
        try {
            if (path.equals("/healthz")) {
                send(ctx, HttpResponseStatus.OK, "application/json",
                        ("{\"status\":\"ok\",\"sessions\":" + registry.size() + "}")
                                .getBytes(StandardCharsets.UTF_8));
                return;
            }
            if (path.equals("/api/sessions") && request.method() == HttpMethod.POST) {
                create(ctx, request, registry, publicWsBase, json);
                return;
            }
            if (path.equals("/api/sessions") && request.method() == HttpMethod.GET) {
                GameProto.SessionList list = GameProto.SessionList.newBuilder()
                        .setCount(registry.size())
                        .setProtocolVersion(GameConstants.PROTOCOL_VERSION)
                        .build();
                sendMessage(ctx, HttpResponseStatus.OK, list, json);
                return;
            }
            if (path.startsWith("/api/sessions/") && path.endsWith("/join")
                    && request.method() == HttpMethod.POST) {
                join(ctx, path, request, registry, publicWsBase, json);
                return;
            }
            if (path.startsWith("/api/sessions/") && request.method() == HttpMethod.GET) {
                status(ctx, path, registry, json);
                return;
            }
            if (path.equals("/api/assets/manifest") && request.method() == HttpMethod.GET) {
                assets(ctx);
                return;
            }
            fail(ctx, HttpResponseStatus.NOT_FOUND, GameProto.ErrorCode.BAD_REQUEST,
                    "unknown endpoint", json);
        } catch (RuntimeException e) {
            Log.warn("http error on " + path + ": " + e);
            fail(ctx, HttpResponseStatus.INTERNAL_SERVER_ERROR, GameProto.ErrorCode.INTERNAL,
                    "internal error", json);
        }
    }

    private static void create(ChannelHandlerContext ctx, FullHttpRequest request,
                               SessionRegistry registry, String publicWsBase, boolean json) {
        GameProto.CreateSessionRequest parsed;
        try {
            parsed = GameProto.CreateSessionRequest.parseFrom(bytes(request));
        } catch (Exception e) {
            fail(ctx, HttpResponseStatus.BAD_REQUEST, GameProto.ErrorCode.BAD_REQUEST,
                    "expected CreateSessionRequest", json);
            return;
        }
        Session session = registry.create(parsed.getSessionId(), parsed.getSeed());
        if (session == null) {
            fail(ctx, HttpResponseStatus.CONFLICT, GameProto.ErrorCode.BAD_REQUEST,
                    "session id already exists", json);
            return;
        }
        GameProto.CreateSessionResponse response = GameProto.CreateSessionResponse.newBuilder()
                .setSessionId(session.id())
                .setSeed(session.seed())
                .setWsUrl(publicWsBase + "/ws?session=" + session.id())
                .setProtocolVersion(GameConstants.PROTOCOL_VERSION)
                .setTickHz(GameConstants.TICK_HZ)
                .build();
        sendMessage(ctx, HttpResponseStatus.CREATED, response, json);
    }

    private static void join(ChannelHandlerContext ctx, String path, FullHttpRequest request,
                             SessionRegistry registry, String publicWsBase, boolean json) {
        String sessionId = path.substring("/api/sessions/".length(), path.length() - "/join".length());
        Session session = registry.get(sessionId);
        if (session == null) {
            fail(ctx, HttpResponseStatus.NOT_FOUND, GameProto.ErrorCode.SESSION_NOT_FOUND,
                    "session not found", json);
            return;
        }
        GameProto.JoinSessionRequest parsed;
        try {
            parsed = GameProto.JoinSessionRequest.parseFrom(bytes(request));
        } catch (Exception e) {
            fail(ctx, HttpResponseStatus.BAD_REQUEST, GameProto.ErrorCode.BAD_REQUEST,
                    "expected JoinSessionRequest", json);
            return;
        }
        // The session thread owns the slot table, so the answer arrives
        // asynchronously and the response is written back on the event loop.
        session.requestJoin(parsed.getName()).whenComplete((outcome, error) ->
                ctx.channel().eventLoop().execute(() -> {
                    if (error != null) {
                        fail(ctx, HttpResponseStatus.INTERNAL_SERVER_ERROR,
                                GameProto.ErrorCode.INTERNAL, "join failed", json);
                        return;
                    }
                    if (!outcome.accepted()) {
                        fail(ctx, statusFor(outcome.error()), outcome.error(), outcome.message(), json);
                        return;
                    }
                    GameProto.JoinSessionResponse response = GameProto.JoinSessionResponse.newBuilder()
                            .setSessionId(session.id())
                            .setPlayerId(outcome.playerId())
                            .setToken(outcome.token())
                            .setWsUrl(publicWsBase + "/ws?session=" + session.id()
                                    + "&token=" + outcome.token())
                            .setSeed(outcome.seed())
                            .setProtocolVersion(GameConstants.PROTOCOL_VERSION)
                            .setConfig(ProtoMapper.toProto(outcome.config()))
                            .setJoinTick(outcome.joinTick())
                            .build();
                    sendMessage(ctx, HttpResponseStatus.OK, response, json);
                }));
    }

    /**
     * Serve the baked asset manifest written by the asset board at build time.
     * The body is plain JSON (not protobuf): the client reads it directly as
     * text, so {@code ?format=json} is irrelevant here.
     */
    private static void assets(ChannelHandlerContext ctx) {
        byte[] body = AssetManifest.load();
        if (body == null) {
            fail(ctx, HttpResponseStatus.NOT_FOUND, GameProto.ErrorCode.BAD_REQUEST,
                    "assets/baked_manifest.json missing - run the asset board before packing",
                    true);
            return;
        }
        send(ctx, HttpResponseStatus.OK, "application/json; charset=utf-8", body);
    }

    private static void status(ChannelHandlerContext ctx, String path, SessionRegistry registry,
                               boolean json) {
        String sessionId = path.substring("/api/sessions/".length());
        Session session = registry.get(sessionId);
        if (session == null) {
            fail(ctx, HttpResponseStatus.NOT_FOUND, GameProto.ErrorCode.SESSION_NOT_FOUND,
                    "session not found", json);
            return;
        }
        SessionStatus.Snapshot snapshot = session.status();
        GameProto.SessionStatus response = GameProto.SessionStatus.newBuilder()
                .setSessionId(snapshot.id())
                .setState(snapshot.state())
                .setTick(snapshot.tick())
                .setPlayers(snapshot.players())
                .setReserved(snapshot.reserved())
                .setSeed(snapshot.seed())
                .setProtocolVersion(snapshot.protocolVersion())
                .setMaxPlayers(snapshot.maxPlayers())
                .setTickHz(snapshot.tickHz())
                .setP99TickNanos(snapshot.p99TickNanos())
                .setMaxTickNanos(snapshot.maxTickNanos())
                .build();
        sendMessage(ctx, HttpResponseStatus.OK, response, json);
    }

    private static HttpResponseStatus statusFor(GameProto.ErrorCode error) {
        return switch (error) {
            case SESSION_FULL, NAME_TAKEN -> HttpResponseStatus.CONFLICT;
            case SESSION_NOT_FOUND -> HttpResponseStatus.NOT_FOUND;
            case SESSION_CLOSED -> HttpResponseStatus.GONE;
            case INVALID_TOKEN -> HttpResponseStatus.FORBIDDEN;
            case RATE_LIMITED -> HttpResponseStatus.TOO_MANY_REQUESTS;
            default -> HttpResponseStatus.BAD_REQUEST;
        };
    }

    private static byte[] bytes(FullHttpRequest request) {
        ByteBuf content = request.content();
        byte[] out = new byte[content.readableBytes()];
        content.getBytes(content.readerIndex(), out);
        return out;
    }

    private static String first(QueryStringDecoder query, String key) {
        var values = query.parameters().get(key);
        return values == null || values.isEmpty() ? null : values.get(0);
    }

    private static void sendMessage(ChannelHandlerContext ctx, HttpResponseStatus status,
                                    Message message, boolean json) {
        byte[] body;
        String contentType;
        try {
            if (json) {
                body = JsonFormat.printer().omittingInsignificantWhitespace().print(message)
                        .getBytes(StandardCharsets.UTF_8);
                contentType = "application/json; charset=utf-8";
            } else {
                body = message.toByteArray();
                contentType = "application/x-protobuf";
            }
        } catch (Exception e) {
            fail(ctx, HttpResponseStatus.INTERNAL_SERVER_ERROR, GameProto.ErrorCode.INTERNAL,
                    "encoding failed", json);
            return;
        }
        send(ctx, status, contentType, body);
    }

    private static void fail(ChannelHandlerContext ctx, HttpResponseStatus status,
                             GameProto.ErrorCode code, String text, boolean json) {
        GameProto.Error error = GameProto.Error.newBuilder().setCode(code).setMessage(text).build();
        if (json) {
            send(ctx, status, "application/json; charset=utf-8",
                    ("{\"code\":\"" + code.name() + "\",\"message\":\""
                            + text.replace("\"", "'") + "\"}").getBytes(StandardCharsets.UTF_8));
        } else {
            send(ctx, status, "application/x-protobuf", error.toByteArray());
        }
    }

    static void sendRaw(ChannelHandlerContext ctx, HttpResponseStatus status,
                        String contentType, byte[] body) {
        FullHttpResponse response = new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1, status, Unpooled.wrappedBuffer(body));
        response.headers().set(HttpHeaderNames.CONTENT_TYPE, contentType);
        response.headers().setInt(HttpHeaderNames.CONTENT_LENGTH, body.length);
        response.headers().set(HttpHeaderNames.CONNECTION, HttpHeaderValues.CLOSE);
        ctx.writeAndFlush(response).addListener(ChannelFutureListener.CLOSE);
    }

    private static void send(ChannelHandlerContext ctx, HttpResponseStatus status,
                             String contentType, byte[] body) {
        sendRaw(ctx, status, contentType, body);
    }
}
