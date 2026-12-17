package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import com.coop.platformer.session.PlayerLink;
import com.coop.platformer.wire.ByteSink;
import com.coop.platformer.wire.FrameEncoder;
import java.lang.management.ManagementFactory;
import org.junit.jupiter.api.Test;

/**
 * Allocation profile for the hot path: one tick of simulation plus the delta
 * frames for four clients.  Runs a warmup phase first so the encoders, sinks and
 * Netty buffers have reached steady state, then asserts the loop is allocation
 * free.  This is the measurable form of the "no allocations in the tick" rule.
 */
class TickAllocationTest {
    private static final int WARMUP_TICKS = 2000;
    private static final int MEASURED_TICKS = 4000;

    @Test
    void tickLoopDoesNotAllocateAfterWarmup() throws Exception {
        com.sun.management.ThreadMXBean bean =
                (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        if (!bean.isThreadAllocatedMemorySupported()) {
            return;
        }
        bean.setThreadAllocatedMemoryEnabled(true);

        World world = World.generate(4242);
        Simulation simulation = new Simulation(world);
        ByteSink sink = new ByteSink(16 * 1024);
        PlayerLink[] links = new PlayerLink[GameConstants.MAX_PLAYERS];
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            CharacterConfig config = ConfigFactory.build(
                    ConfigFactory.seedFor(4242, slot + 1, "bot" + slot));
            simulation.spawn(slot, slot + 1, config);
            links[slot] = Links.create(slot, slot + 1, config, simulation);
        }

        runTicks(bean, simulation, sink, links, WARMUP_TICKS);
        long threadId = Thread.currentThread().threadId();
        long before = bean.getThreadAllocatedBytes(threadId);
        runTicks(bean, simulation, sink, links, MEASURED_TICKS);
        long allocated = bean.getThreadAllocatedBytes(threadId) - before;

        long perTick = allocated / MEASURED_TICKS;
        assertTrue(perTick <= 64,
                "hot tick allocated " + perTick + " bytes/tick over " + MEASURED_TICKS + " ticks");
    }

    private static void runTicks(com.sun.management.ThreadMXBean bean, Simulation simulation,
                                 ByteSink sink, PlayerLink[] links, int ticks) {
        for (int i = 0; i < ticks; i++) {
            simulation.step();
            for (int slot = 0; slot < links.length; slot++) {
                FrameEncoder.encodeUpdate(sink, simulation, links[slot], simulation.tick());
            }
        }
    }

    /**
     * The Stage 5 form of the rule: the same hot loop must stay allocation
     * free while the combat path is live — hostiles populate the spatial hash,
     * auto-fire keeps a projectile stream in flight, and the delta encoder
     * writes every live projectile each tick.
     */
    @Test
    void combatTickLoopDoesNotAllocateAfterWarmup() throws Exception {
        com.sun.management.ThreadMXBean bean =
                (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        if (!bean.isThreadAllocatedMemorySupported()) {
            return;
        }
        bean.setThreadAllocatedMemoryEnabled(true);

        World world = World.generate(4242);
        Simulation simulation = new Simulation(world);
        ByteSink sink = new ByteSink(16 * 1024);
        PlayerLink[] links = new PlayerLink[GameConstants.MAX_PLAYERS];
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            CharacterConfig config = ConfigFactory.build(
                    ConfigFactory.seedFor(4242, slot + 1, "bot" + slot));
            simulation.spawn(slot, slot + 1, config);
            PlayerState p = simulation.player(slot);
            // Auto-fire plasma: a projectile every tick, arcing ahead.
            p.primaryId = "plasma_gun";
            p.primaryAuto = true;
            p.primaryRatePermille = GameConstants.TICK_HZ * 1000;
            p.primaryDamage = 10;
            p.aimX = 1;
            p.aimY = 0;
            links[slot] = Links.create(slot, slot + 1, config, simulation);
        }
        // A wall of hostiles ahead of the muzzles so hits, armour and the
        // spatial hash are all exercised, not just the empty-grid path.
        int ground = GameConstants.GROUND_Y;
        for (int i = 0; i < 200 && i < GameConstants.MAX_HOSTILES; i++) {
            int col = World.sectionOf(i) * Section.COLS + i % Section.COLS;
            simulation.spawnHostile(1000 + i, col * GameConstants.TILE_PX, ground,
                    10, 60, 100_000, i % 2 == 0 ? 0 : 500);
        }

        combatTicks(bean, simulation, sink, links, WARMUP_TICKS);
        long threadId = Thread.currentThread().threadId();
        long before = bean.getThreadAllocatedBytes(threadId);
        int peakProjectiles = combatTicks(bean, simulation, sink, links, MEASURED_TICKS);
        long allocated = bean.getThreadAllocatedBytes(threadId) - before;

        long perTick = allocated / MEASURED_TICKS;
        assertTrue(perTick <= 64,
                "combat hot tick allocated " + perTick + " bytes/tick over "
                        + MEASURED_TICKS + " ticks");
        assertTrue(peakProjectiles > 0,
                "the combat tick must have had live projectiles to encode");
    }

    /**
     * The Stage 6 form of the rule: the hot loop must stay allocation free
     * while AI hostiles are live — pathing, target acquisition and enemy
     * rounds all run inside {@code Simulation.step()}.
     */
    @Test
    void aiTickLoopDoesNotAllocateAfterWarmup() throws Exception {
        com.sun.management.ThreadMXBean bean =
                (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        if (!bean.isThreadAllocatedMemorySupported()) {
            return;
        }
        bean.setThreadAllocatedMemoryEnabled(true);

        World world = World.generate(4242);
        Simulation simulation = new Simulation(world);
        ByteSink sink = new ByteSink(16 * 1024);
        PlayerLink[] links = new PlayerLink[GameConstants.MAX_PLAYERS];
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            CharacterConfig config = ConfigFactory.build(
                    ConfigFactory.seedFor(4242, slot + 1, "bot" + slot));
            simulation.spawn(slot, slot + 1, config);
            PlayerState p = simulation.player(slot);
            p.primaryId = "plasma_gun";
            p.primaryAuto = true;
            p.primaryRatePermille = GameConstants.TICK_HZ * 1000;
            p.primaryDamage = 10;
            p.aimX = 1;
            p.aimY = 0;
            links[slot] = Links.create(slot, slot + 1, config, simulation);
        }
        // AI enemies of both roles, ahead of the muzzles, so the measured tick
        // exercises pathing, acquisition, melee strikes and enemy rounds.
        int ground = GameConstants.GROUND_Y;
        EnemyTemplate melee = EnemyTemplates.of(0, 1); // rebels/melee
        EnemyTemplate shooter = EnemyTemplates.of(0, 2); // rebels/shooter
        for (int i = 0; i < 30 && i < GameConstants.MAX_HOSTILES; i++) {
            int col = World.sectionOf(i) * Section.COLS + i % Section.COLS;
            EnemyTemplate tpl = (i & 1) == 0 ? melee : shooter;
            simulation.spawnEnemy(2000 + i, tpl,
                    col * GameConstants.TILE_PX, ground);
        }

        combatTicks(bean, simulation, sink, links, WARMUP_TICKS);
        long threadId = Thread.currentThread().threadId();
        long before = bean.getThreadAllocatedBytes(threadId);
        int peakProjectiles = combatTicks(bean, simulation, sink, links, MEASURED_TICKS);
        long allocated = bean.getThreadAllocatedBytes(threadId) - before;

        long perTick = allocated / MEASURED_TICKS;
        assertTrue(perTick <= 64,
                "AI hot tick allocated " + perTick + " bytes/tick over "
                        + MEASURED_TICKS + " ticks");
        assertTrue(peakProjectiles > 0,
                "the AI tick must have had live projectiles to encode");
    }

    /** Runs the fired loop and returns the peak live projectile count. */
    private static int combatTicks(com.sun.management.ThreadMXBean bean, Simulation simulation,
                                   ByteSink sink, PlayerLink[] links, int ticks) {
        int peak = 0;
        for (int i = 0; i < ticks; i++) {
            for (int slot = 0; slot < links.length; slot++) {
                simulation.player(slot).buttons = Simulation.Buttons.FIRE;
            }
            simulation.step();
            peak = Math.max(peak, simulation.projectileCount());
            for (int slot = 0; slot < links.length; slot++) {
                FrameEncoder.encodeUpdate(sink, simulation, links[slot], simulation.tick());
            }
        }
        return peak;
    }
}
