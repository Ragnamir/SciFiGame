package com.coop.platformer.session;

import com.coop.platformer.GameConstants;
import org.jctools.queues.MpmcArrayQueue;
import org.jctools.queues.MpscArrayQueue;

/**
 * Cross-thread command channel for one session.  Netty threads claim a pooled
 * command, fill it in and publish; the session thread polls, applies and
 * releases.  Both queues are array backed, so neither side allocates.
 *
 * <p>The work queue is MPSC (many Netty threads produce, one session thread
 * consumes).  The free list is MPMC: every Netty thread claims from it while
 * the session thread returns entries, so a single-consumer queue there would
 * hand the same command to two producers and silently drop a request.
 */
public final class CommandQueue {
    private final MpscArrayQueue<Command> queue;
    private final MpmcArrayQueue<Command> free;

    public CommandQueue() {
        this(GameConstants.COMMAND_QUEUE_CAPACITY);
    }

    public CommandQueue(int capacity) {
        this.queue = new MpscArrayQueue<>(capacity);
        this.free = new MpmcArrayQueue<>(capacity);
        for (int i = 0; i < capacity; i++) {
            free.offer(new Command());
        }
    }

    /** Claims a reusable command, or null when the pool is exhausted. */
    public Command claim() {
        Command command = free.poll();
        if (command != null) {
            command.reset();
        }
        return command;
    }

    /**
     * Claims a command for a lifecycle request that must not be dropped.  The
     * pool only runs dry while a tick is in flight, so a short spin is enough;
     * giving up here would leak a player slot forever.
     */
    public Command claimOrSpin(long timeoutNanos) {
        Command command = claim();
        long deadline = System.nanoTime() + timeoutNanos;
        while (command == null && System.nanoTime() < deadline) {
            Thread.onSpinWait();
            command = claim();
        }
        return command;
    }

    public boolean publish(Command command) {
        return queue.offer(command);
    }

    public Command poll() {
        return queue.poll();
    }

    public void release(Command command) {
        free.offer(command);
    }

    public int depth() {
        return queue.size();
    }
}
