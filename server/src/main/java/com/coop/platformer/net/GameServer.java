package com.coop.platformer.net;

import com.coop.platformer.GameConstants;
import com.coop.platformer.Log;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.timeout.ReadTimeoutHandler;
import java.util.concurrent.TimeUnit;

/**
 * Netty front end: HTTP control plane plus WebSocket game transport on one
 * port.  The boss and worker groups are sized once and never grow per session;
 * each session owns exactly one simulation thread.
 */
public final class GameServer {
    /** Reaping is cheap (a map scan) and only frees sessions past retention. */
    private static final long REAP_INTERVAL_MS = 60_000L;

    private final SessionRegistry registry = new SessionRegistry();
    private final int port;
    private volatile String publicWsBase;
    private EventLoopGroup boss;
    private EventLoopGroup workers;
    private Channel channel;
    private io.netty.util.concurrent.ScheduledFuture<?> reapTask;

    public GameServer(int port, String publicWsBase) {
        this.port = port;
        this.publicWsBase = publicWsBase;
        String waveConfig = System.getenv("WAVE_CONFIG");
        if (waveConfig != null && !waveConfig.isBlank()) {
            com.coop.platformer.sim.WaveSpawn[] waves =
                    com.coop.platformer.content.WaveConfigs.load(waveConfig);
            if (waves != null && waves.length > 0) {
                registry.setWaves(waves);
                Log.info("test waves enabled: " + waveConfig + " (" + waves.length + " units)");
            }
        }
    }

    public void start() throws InterruptedException {
        boss = new NioEventLoopGroup(1);
        workers = new NioEventLoopGroup();
        ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel socket) {
                        socket.pipeline()
                                .addLast(new ReadTimeoutHandler(120, TimeUnit.SECONDS))
                                .addLast(new HttpServerCodec())
                                .addLast(new HttpObjectAggregator(GameConstants.MAX_FRAME_BYTES))
                                .addLast(new FrontHandler(registry, GameServer.this));
                    }
                });
        channel = bootstrap.bind(port).sync().channel();
        if (publicWsBase.contains("{port}")) {
            publicWsBase = publicWsBase.replace("{port}", Integer.toString(port()));
        }
        // Reaping runs on the boss loop, never on a tick: it only drops finished
        // sessions whose status retention window has elapsed.
        reapTask = boss.next().scheduleWithFixedDelay(registry::reap, REAP_INTERVAL_MS,
                REAP_INTERVAL_MS, TimeUnit.MILLISECONDS);
        Log.info("listening on port " + port() + " (ws " + publicWsBase + "/ws)");
    }

    public void awaitShutdown() throws InterruptedException {
        if (channel != null) {
            channel.closeFuture().sync();
        }
    }

    public void stop() {
        if (reapTask != null) {
            reapTask.cancel(false);
        }
        registry.shutdown();
        if (channel != null) {
            channel.close();
        }
        if (workers != null) {
            workers.shutdownGracefully();
        }
        if (boss != null) {
            boss.shutdownGracefully();
        }
    }

    String wsBase() {
        return publicWsBase;
    }

    public int port() {
        return channel == null ? port : ((java.net.InetSocketAddress) channel.localAddress()).getPort();
    }

    public SessionRegistry registry() {
        return registry;
    }
}
