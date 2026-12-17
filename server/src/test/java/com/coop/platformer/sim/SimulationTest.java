package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import org.junit.jupiter.api.Test;

class SimulationTest {
    @Test
    void sameSeedProducesSameLayout() {
        World a = World.generate(12345);
        World b = World.generate(12345);
        assertEquals(a.layoutHash(), b.layoutHash());
        assertEquals(a.platforms().length, b.platforms().length);
        for (int i = 0; i < a.platforms().length; i++) {
            assertEquals(a.platforms()[i], b.platforms()[i]);
        }
    }

    @Test
    void differentSeedsProduceDifferentLayouts() {
        assertNotEquals(World.generate(1).layoutHash(), World.generate(2).layoutHash());
    }

    @Test
    void configIsDeterministicAndValid() {
        int seed = ConfigFactory.seedFor(7, 3, "bot");
        CharacterConfig first = ConfigFactory.build(seed);
        CharacterConfig second = ConfigFactory.build(seed);
        assertEquals(first, second);
        assertTrue(first.archetype().equals(ConfigFactory.DESANTNIK)
                || first.archetype().equals(ConfigFactory.RANCEVIK));
        assertTrue(first.stats().movePermille() > 0);
        assertTrue(first.stats().jumpPermille() > 0);
        assertTrue(first.stats().health() > 0);
        assertFalse(first.sprite().parts().isEmpty());
        assertEquals("rebels", first.sprite().race());
    }

    @Test
    void movementIsDeterministicAndStopsAtWall() {
        World world = World.generate(3);
        Simulation a = new Simulation(world);
        Simulation b = new Simulation(world);
        CharacterConfig config = ConfigFactory.build(ConfigFactory.seedFor(3, 1, "p"));
        a.spawn(0, 1, config);
        b.spawn(0, 1, config);
        for (int i = 0; i < 120; i++) {
            a.applyInput(0, i + 1, 1, 0, 0);
            b.applyInput(0, i + 1, 1, 0, 0);
            a.step();
            b.step();
        }
        assertEquals(a.player(0).posX, b.player(0).posX);
        assertEquals(a.player(0).posY, b.player(0).posY);
        assertTrue(a.player(0).posX
                <= world.maxX() * GameConstants.SUBPIXELS_PER_PIXEL);
    }

    @Test
    void jumpRaisesAndGravityBringsBackDown() {
        Simulation sim = new Simulation(World.generate(4));
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(4, 1, "p")));
        sim.applyInput(0, 1, 0, 0, Simulation.Buttons.JUMP);
        sim.step();
        int apex = 0;
        for (int i = 0; i < 120; i++) {
            sim.step();
            apex = Math.max(apex, sim.player(0).posY);
        }
        assertTrue(apex > 0);
        assertEquals(0, sim.player(0).posY);
        assertTrue(sim.player(0).grounded);
    }

    @Test
    void staleInputIsIgnored() {
        Simulation sim = new Simulation(World.generate(5));
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(5, 1, "p")));
        sim.applyInput(0, 10, 1, 0, 0);
        assertEquals(1, sim.player(0).moveX);
        sim.applyInput(0, 5, -1, 0, 0);
        assertEquals(1, sim.player(0).moveX);
    }

    @Test
    void stepAllocatesNoPlayerObjects() {
        Simulation sim = new Simulation(World.generate(6));
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(6, 1, "p")));
        PlayerState before = sim.player(0);
        for (int i = 0; i < 1000; i++) {
            sim.step();
        }
        assertTrue(before == sim.player(0));
    }
}
