package com.coop.platformer.net;

import com.coop.platformer.GameConstants;
import com.coop.platformer.Log;
import com.coop.platformer.proto.GameProto;
import com.coop.platformer.session.Session;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.QueryStringDecoder;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerHandshaker;
import io.netty.handler.codec.http.websocketx.WebSocketServerHandshakerFactory;
import java.util.ArrayList;
import java.util.List;

/**
 * Entry point for every connection.  Plain requests go to {@link HttpApi}; an
 * upgrade on {@code /ws} becomes a game connection.
 *
 * <p>The join token is validated on the session thread before the handshake is
 * answered, so an unauthenticated client never gets a usable socket.  Every
 * continuation hops back to the channel's event loop, and the request is
 * retained for the asynchronous window and released once the handshake starts.
 */
final class FrontHandler extends SimpleChannelInboundHandler<FullHttpRequest> {
    private final SessionRegistry registry;
    private final GameServer server;

    FrontHandler(SessionRegistry registry, GameServer server) {
        this.registry = registry;
        this.server = server;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, FullHttpRequest request) {
        QueryStringDecoder query = new QueryStringDecoder(request.uri());
        boolean upgrade = query.path().equals("/ws")
                && "websocket".equalsIgnoreCase(request.headers().get(HttpHeaderNames.UPGRADE));
        if (!upgrade) {
            HttpApi.handle(ctx, request, registry, server.wsBase());
            return;
        }
        Session session = registry.get(first(query, "session"));
        if (session == null) {
            reject(ctx, HttpResponseStatus.NOT_FOUND, GameProto.ErrorCode.SESSION_NOT_FOUND,
                    "session not found");
            return;
        }
        String token = first(query, "token");
        if (token == null || token.isBlank()) {
            reject(ctx, HttpResponseStatus.BAD_REQUEST, GameProto.ErrorCode.INVALID_TOKEN,
                    "missing token");
            return;
        }
        request.retain();
        session.requestCheckToken(token).whenComplete((valid, error) ->
                ctx.channel().eventLoop().execute(() -> {
                    if (error != null || !Boolean.TRUE.equals(valid)) {
                        request.release();
                        reject(ctx, HttpResponseStatus.FORBIDDEN,
                                GameProto.ErrorCode.INVALID_TOKEN, "token rejected");
                        return;
                    }
                    handshake(ctx, request, session, token);
                }));
    }

    private void handshake(ChannelHandlerContext ctx, FullHttpRequest request, Session session,
                           String token) {
        WebSocketServerHandshakerFactory factory = new WebSocketServerHandshakerFactory(
                server.wsBase() + "/ws", null, false, GameConstants.MAX_FRAME_BYTES);
        WebSocketServerHandshaker handshaker = factory.newHandshaker(request);
        if (handshaker == null) {
            request.release();
            WebSocketServerHandshakerFactory.sendUnsupportedVersionResponse(ctx.channel());
            return;
        }
        handshaker.handshake(ctx.channel(), request).addListener(future -> {
            request.release();
            if (!future.isSuccess()) {
                Log.warn("websocket handshake failed: " + future.cause());
                ctx.close();
                return;
            }
            WebSocketSink sink = new WebSocketSink(ctx.channel());
            AttachBuffer buffer = new AttachBuffer(() -> session.submitDetachToken(token));
            ctx.pipeline().replace(this, "attach-buffer", buffer);
            session.requestAttach(token, sink).whenComplete((playerId, error) ->
                    ctx.channel().eventLoop().execute(() -> {
                        if (error != null || playerId == null || playerId < 0) {
                            buffer.releaseHeld();
                            ctx.close();
                            return;
                        }
                        // The buffer stays in the pipeline while the held
                        // frames are replayed into the new game handler; firing
                        // from a removed context would silently drop them.
                        ChannelHandlerContext bufferCtx = ctx.pipeline().context(buffer);
                        if (bufferCtx == null) {
                            buffer.releaseHeld();
                            ctx.close();
                            return;
                        }
                        ctx.pipeline().addAfter(bufferCtx.name(), "game",
                                new GameChannelHandler(session, sink, playerId));
                        buffer.replay(bufferCtx);
                        ctx.pipeline().remove(buffer);
                        Log.info("player " + playerId + " attached to session " + session.id());
                    }));
        });
    }

    /**
     * Bounded holding pen for frames that arrive between the upgrade and the
     * attach.  The cap is one maximum frame, so a client that floods before
     * attaching costs bounded memory and is disconnected.
     */
    private static final class AttachBuffer extends SimpleChannelInboundHandler<WebSocketFrame> {
        private final List<WebSocketFrame> held = new ArrayList<>();
        private final Runnable onAbandon;
        private int heldBytes;
        private boolean attached;

        AttachBuffer(Runnable onAbandon) {
            this.onAbandon = onAbandon;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, WebSocketFrame frame) {
            heldBytes += frame.content().readableBytes();
            if (heldBytes > GameConstants.MAX_FRAME_BYTES) {
                releaseHeld();
                ctx.close();
                return;
            }
            held.add(frame.retain());
        }

        /** Hands held frames to the next handler, which is the game handler. */
        void replay(ChannelHandlerContext self) {
            attached = true;
            for (WebSocketFrame frame : held) {
                self.fireChannelRead(frame);
            }
            held.clear();
        }

        void releaseHeld() {
            for (WebSocketFrame frame : held) {
                frame.release();
            }
            held.clear();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            releaseHeld();
            if (!attached) {
                // Died inside the attach window: hand the slot back now instead
                // of leaving the name reserved until the token expires.
                onAbandon.run();
            }
            ctx.fireChannelInactive();
        }
    }

    private static void reject(ChannelHandlerContext ctx, HttpResponseStatus status,
                               GameProto.ErrorCode code, String message) {
        byte[] body = GameProto.Error.newBuilder().setCode(code).setMessage(message).build().toByteArray();
        HttpApi.sendRaw(ctx, status, "application/x-protobuf", body);
    }

    private static String first(QueryStringDecoder query, String key) {
        var values = query.parameters().get(key);
        return values == null || values.isEmpty() ? null : values.get(0);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        Log.warn("connection error: " + cause);
        ctx.close();
    }
}
