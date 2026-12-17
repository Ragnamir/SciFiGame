package com.coop.platformer.session;

/** Per-connection transport.  Implemented by the WebSocket handler. */
public interface ConnectionSink {
    /**
     * Copies {@code length} bytes out and queues them for writing.  Returns
     * false when the transport is closed or back-pressured; the caller then
     * skips the frame, since the next one supersedes it.
     */
    boolean offer(byte[] data, int offset, int length);

    void close(int statusCode, String reason);

    boolean isOpen();
}
