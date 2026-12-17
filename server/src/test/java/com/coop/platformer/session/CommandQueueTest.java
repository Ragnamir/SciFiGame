package com.coop.platformer.session;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

/**
 * The free list is claimed by every Netty thread at once.  A single-consumer
 * queue there hands the same instance to two producers, and the second one
 * overwrites the first request - which shows up as a dropped join or leave.
 */
class CommandQueueTest {
    @Test
    void concurrentClaimsNeverReturnTheSameCommand() throws Exception {
        CommandQueue queue = new CommandQueue(64);
        int threads = 8;
        int claimsPerThread = 20_000;
        CountDownLatch start = new CountDownLatch(1);
        ConcurrentHashMap<Command, Boolean> seen = new ConcurrentHashMap<>();
        AtomicInteger duplicates = new AtomicInteger();
        List<Thread> workers = new ArrayList<>();
        for (int t = 0; t < threads; t++) {
            Thread worker = new Thread(() -> {
                try {
                    start.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
                for (int i = 0; i < claimsPerThread; i++) {
                    Command command = queue.claimOrSpin(10_000_000L);
                    if (command == null) {
                        duplicates.incrementAndGet();
                        continue;
                    }
                    if (seen.putIfAbsent(command, Boolean.TRUE) != null) {
                        duplicates.incrementAndGet();
                    }
                    seen.remove(command);
                    queue.release(command);
                }
            });
            worker.start();
            workers.add(worker);
        }
        start.countDown();
        for (Thread worker : workers) {
            worker.join(30_000);
        }
        assertEquals(0, duplicates.get(), "a command instance was handed out twice");
    }

    @Test
    void exhaustedPoolIsReportedAndRecovers() {
        CommandQueue queue = new CommandQueue(2);
        Command first = queue.claim();
        Command second = queue.claim();
        assertNotNull(first);
        assertNotNull(second);
        assertNull(queue.claim(), "an empty pool must report exhaustion");
        queue.release(first);
        assertNotNull(queue.claim());
    }
}
