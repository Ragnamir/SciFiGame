package com.coop.platformer.client;

import com.coop.platformer.GameConstants;
import com.coop.platformer.proto.GameProto;
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpClientCodec;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http.websocketx.BinaryWebSocketFrame;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketClientHandshaker;
import io.netty.handler.codec.http.websocketx.WebSocketClientHandshakerFactory;
import io.netty.handler.codec.http.websocketx.WebSocketHandshakeException;
import io.netty.buffer.Unpooled;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

/**
 * Programmatic client used by the multiplayer tests and by {@link HeadlessClientMain}.
 * It speaks the real protocol over the real socket, so a passing test proves
 * the wire contract end to end rather than only the encoders in isolation.
 */
public final class HeadlessClient implements AutoCloseable {
    private final String httpBase;
    private final EventLoopGroup group = new NioEventLoopGroup(1);
    private final CompletableFuture<GameProto.Welcome> welcome = new CompletableFuture<>();
    private final CompletableFuture<GameProto.Snapshot> firstSnapshot = new CompletableFuture<>();
    private final List<GameProto.SnapshotUpdate> updates = new ArrayList<>();
    private final List<GameProto.EventBatch> events = new ArrayList<>();
    private final List<GameProto.TimeSync> timeSyncs = new ArrayList<>();
    private final AtomicInteger snapshots = new AtomicInteger();
    private final AtomicInteger seq = new AtomicInteger();
    private final AtomicReference<String> closedReason = new AtomicReference<>();
    private volatile Channel channel;
    private volatile int playerId;
    private volatile String token;
    private volatile GameProto.JoinSessionResponse join;

    public HeadlessClient(String httpBase) {
        this.httpBase = httpBase;
    }

    public HeadlessClient connect(String sessionId, String name) throws Exception {
        reserve(sessionId, name);
        return connectTo(join.getWsUrl());
    }

    /**
     * Joins and stops after the WebSocket upgrade, before the server's welcome.
     * Tests use this to act inside the window between upgrade and attach.
     */
    public HeadlessClient connectWithoutWaiting(String sessionId, String name) throws Exception {
        reserve(sessionId, name);
        return openSocket(join.getWsUrl());
    }

    private void reserve(String sessionId, String name) throws Exception {
        join = join(sessionId, name);
        playerId = join.getPlayerId();
        token = join.getToken();
    }

    /** Connects with a token this client did not obtain through join. */
    public HeadlessClient connectWithToken(String sessionId, String token) throws Exception {
        this.token = token;
        return connectTo(httpBase.replaceFirst("^http", "ws") + "/ws?session=" + sessionId
                + "&token=" + token);
    }

    private HeadlessClient connectTo(String wsUrl) throws Exception {
        openSocket(wsUrl);
        // The handshake only proves the socket upgraded; the server attaches the
        // player on its next tick and confirms it with the welcome frame.  Waiting
        // here makes "connected" mean "joined", so callers cannot race the attach.
        welcome.get(5, TimeUnit.SECONDS);
        return this;
    }

    private HeadlessClient openSocket(String wsUrl) throws Exception {
        URI uri = URI.create(wsUrl);
        WebSocketClientHandshaker handshaker = WebSocketClientHandshakerFactory.newHandshaker(
                uri, io.netty.handler.codec.http.websocketx.WebSocketVersion.V13, null, false,
                new io.netty.handler.codec.http.DefaultHttpHeaders(), GameConstants.MAX_FRAME_BYTES);
        CompletableFuture<Void> handshake = new CompletableFuture<>();
        Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel socket) {
                        socket.pipeline()
                                .addLast(new HttpClientCodec())
                                .addLast(new HttpObjectAggregator(GameConstants.MAX_FRAME_BYTES))
                                .addLast(new GameFrameHandler(handshaker, handshake));
                    }
                });
        channel = bootstrap.connect(uri.getHost(), uri.getPort()).sync().channel();
        handshake.get(5, TimeUnit.SECONDS);
        return this;
    }

    public GameProto.JoinSessionResponse joinInfo() {
        return join;
    }

    public int playerId() {
        return playerId;
    }

    public String token() {
        return token;
    }

    public GameProto.Welcome welcome() throws Exception {
        return welcome.get(5, TimeUnit.SECONDS);
    }

    public GameProto.Snapshot firstSnapshot() throws Exception {
        return firstSnapshot.get(5, TimeUnit.SECONDS);
    }

    public int snapshotCount() {
        return snapshots.get();
    }

    public List<GameProto.SnapshotUpdate> updates() {
        synchronized (updates) {
            return List.copyOf(updates);
        }
    }

    public List<GameProto.EventBatch> events() {
        synchronized (events) {
            return List.copyOf(events);
        }
    }

    public List<GameProto.TimeSync> timeSyncs() {
        synchronized (timeSyncs) {
            return List.copyOf(timeSyncs);
        }
    }

    public String closedReason() {
        return closedReason.get();
    }

    /** Sends one input batch with the next sequence number. */
    public int sendInput(int moveX, int buttons) {
        int next = seq.incrementAndGet();
        GameProto.PlayerInput input = GameProto.PlayerInput.newBuilder()
                .setSeq(next)
                .setMoveX(moveX)
                .setButtons(buttons)
                .build();
        GameProto.ClientMessage message = GameProto.ClientMessage.newBuilder()
                .setInputs(GameProto.InputBatch.newBuilder()
                        .setPlayerId(playerId)
                        .addInputs(input))
                .build();
        send(message);
        return next;
    }

    public void sendTimeSync(long clientTimeMs) {
        send(GameProto.ClientMessage.newBuilder()
                .setTimeSync(GameProto.TimeSync.newBuilder().setClientTimeMs(clientTimeMs))
                .build());
    }

    public void leave() {
        Channel ch = channel;
        if (ch != null && ch.isActive()) {
            send(GameProto.ClientMessage.newBuilder()
                    .setLeave(GameProto.LeaveRequest.getDefaultInstance())
                    .build());
        }
    }

    private void send(GameProto.ClientMessage message) {
        Channel ch = channel;
        if (ch == null || !ch.isActive()) {
            return;
        }
        ch.writeAndFlush(new BinaryWebSocketFrame(
                Unpooled.wrappedBuffer(message.toByteArray())));
    }

    private GameProto.JoinSessionResponse join(String sessionId, String name) throws Exception {
        GameProto.JoinSessionRequest request = GameProto.JoinSessionRequest.newBuilder()
                .setName(name)
                .build();
        byte[] body = http(URI.create(httpBase + "/api/sessions/" + sessionId + "/join"),
                HttpMethod.POST, request.toByteArray());
        return GameProto.JoinSessionResponse.parseFrom(body);
    }

    /** Creates a session and returns its id. */
    public static String createSession(String httpBase, String sessionId, int seed) throws Exception {
        GameProto.CreateSessionRequest request = GameProto.CreateSessionRequest.newBuilder()
                .setSessionId(sessionId)
                .setSeed(seed)
                .build();
        byte[] body = http(URI.create(httpBase + "/api/sessions"), HttpMethod.POST,
                request.toByteArray());
        return GameProto.CreateSessionResponse.parseFrom(body).getSessionId();
    }

    /** GETs a URL and returns the body, throwing on a non-2xx status. */
    public static byte[] get(String url) throws Exception {
        return http(URI.create(url), HttpMethod.GET, new byte[0]);
    }

    private static byte[] http(URI uri, HttpMethod method, byte[] body) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);
        try {
            CompletableFuture<FullHttpResponse> response = new CompletableFuture<>();
            Bootstrap bootstrap = new Bootstrap()
                    .group(group)
                    .channel(NioSocketChannel.class)
                    .handler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel socket) {
                            socket.pipeline()
                                    .addLast(new HttpClientCodec())
                                    .addLast(new HttpObjectAggregator(GameConstants.MAX_FRAME_BYTES))
                                    .addLast(new SimpleChannelInboundHandler<FullHttpResponse>() {
                                        @Override
                                        protected void channelRead0(ChannelHandlerContext ctx,
                                                                    FullHttpResponse msg) {
                                            response.complete(msg.retain());
                                        }
                                    });
                        }
                    });
            Channel channel = bootstrap.connect(uri.getHost(), uri.getPort()).sync().channel();
            DefaultFullHttpRequest request = new DefaultFullHttpRequest(
                    HttpVersion.HTTP_1_1, method, uri.getRawPath(),
                    Unpooled.wrappedBuffer(body));
            request.headers().set(HttpHeaderNames.HOST, uri.getHost() + ":" + uri.getPort());
            request.headers().setInt(HttpHeaderNames.CONTENT_LENGTH, body.length);
            request.headers().set(HttpHeaderNames.CONTENT_TYPE, "application/x-protobuf");
            channel.writeAndFlush(request);
            FullHttpResponse result = response.get(5, TimeUnit.SECONDS);
            int status = result.status().code();
            byte[] bytes = new byte[result.content().readableBytes()];
            result.content().getBytes(result.content().readerIndex(), bytes);
            channel.close().sync();
            if (status >= 400) {
                String error;
                try {
                    GameProto.Error parsed = GameProto.Error.parseFrom(bytes);
                    error = parsed.getCode().name() + " " + parsed.getMessage();
                } catch (Exception e) {
                    error = "HTTP " + status;
                }
                throw new IllegalStateException("request failed: " + status + " " + error);
            }
            return bytes;
        } finally {
            group.shutdownGracefully(0, 1, TimeUnit.SECONDS);
        }
    }

    @Override
    public void close() {
        Channel ch = channel;
        if (ch != null) {
            ch.close();
        }
        group.shutdownGracefully(0, 1, TimeUnit.SECONDS);
    }

    private final class GameFrameHandler extends SimpleChannelInboundHandler<Object> {
        private final WebSocketClientHandshaker handshaker;
        private final CompletableFuture<Void> handshake;

        GameFrameHandler(WebSocketClientHandshaker handshaker, CompletableFuture<Void> handshake) {
            this.handshaker = handshaker;
            this.handshake = handshake;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            handshaker.handshake(ctx.channel());
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, Object msg) throws Exception {
            if (!handshaker.isHandshakeComplete()) {
                try {
                    handshaker.finishHandshake(ctx.channel(), (FullHttpResponse) msg);
                    handshake.complete(null);
                } catch (WebSocketHandshakeException e) {
                    handshake.completeExceptionally(e);
                }
                return;
            }
            if (msg instanceof CloseWebSocketFrame close) {
                if (closedReason.get() == null) {
                    String text = close.reasonText();
                    closedReason.set(text == null || text.isEmpty() ? "closed" : text);
                }
                ctx.close();
                return;
            }
            if (!(msg instanceof BinaryWebSocketFrame frame)) {
                return;
            }
            byte[] payload = new byte[frame.content().readableBytes()];
            frame.content().getBytes(frame.content().readerIndex(), payload);
            dispatch(GameProto.ServerMessage.parseFrom(payload));
        }

        private void dispatch(GameProto.ServerMessage message) {
            switch (message.getBodyCase()) {
                case WELCOME -> welcome.complete(message.getWelcome());
                case SNAPSHOT -> {
                    snapshots.incrementAndGet();
                    firstSnapshot.complete(message.getSnapshot());
                }
                case UPDATE -> {
                    synchronized (updates) {
                        updates.add(message.getUpdate());
                    }
                }
                case EVENTS -> {
                    synchronized (events) {
                        events.add(message.getEvents());
                    }
                }
                case TIME_SYNC -> {
                    synchronized (timeSyncs) {
                        timeSyncs.add(message.getTimeSync());
                    }
                }
                case CLOSED -> closedReason.set(message.getClosed().getReason());
                case ERROR -> closedReason.set("error:" + message.getError().getCode());
                default -> {
                }
            }
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            handshake.completeExceptionally(cause);
            ctx.close();
        }
    }
}
