package com.coop.platformer.net;

import com.coop.platformer.session.ConnectionSink;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.handler.codec.http.websocketx.BinaryWebSocketFrame;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;

/**
 * WebSocket transport for one connection.  {@link #offer} is called from the
 * session thread, which is safe because Netty serialises writes per channel; a
 * frame is dropped while the channel is back-pressured so a slow client costs
 * bounded memory instead of unbounded tick latency.
 *
 * <p>Buffers come from the channel's pooled allocator and are released by Netty
 * when the write completes, so the broadcast does not churn the heap.
 */
final class WebSocketSink implements ConnectionSink {
    private final Channel channel;

    WebSocketSink(Channel channel) {
        this.channel = channel;
    }

    @Override
    public boolean offer(byte[] data, int offset, int length) {
        if (!channel.isActive() || !channel.isWritable()) {
            return false;
        }
        ByteBuf buffer = channel.alloc().buffer(length, length);
        buffer.writeBytes(data, offset, length);
        channel.writeAndFlush(new BinaryWebSocketFrame(buffer))
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        return true;
    }

    @Override
    public void close(int statusCode, String reason) {
        if (!channel.isActive()) {
            return;
        }
        channel.writeAndFlush(new CloseWebSocketFrame(statusCode, reason == null ? "" : reason))
                .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public boolean isOpen() {
        return channel.isActive();
    }
}
