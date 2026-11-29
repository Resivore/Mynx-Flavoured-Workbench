package dev.resivore.matchaheart;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

final class HeartRulesTest {
    @Test void everyPersistedEvenValueHasExactlyOneLegalTransitionPerEvent() {
        for (int value = 10; value <= 60; value += 2) {
            assertEquals(value, HeartRules.sanitize(value));
            assertEquals(Math.max(10, value - 2), HeartRules.afterDeath(value));
            assertEquals(value, HeartRules.afterCrystal(value));
            assertEquals(value < 60 ? value + 2 : value, HeartRules.afterReinforced(value));
        }
    }

    @Test void requestedProgressionMatrix() {
        for (int hearts : new int[] {5, 9, 10, 20, 29, 30}) {
            assertEquals(hearts * 2, HeartRules.afterCrystal(hearts * 2));
            assertEquals(Math.min(30, hearts + 1) * 2, HeartRules.afterReinforced(hearts * 2));
        }
    }

    @Test void deathMatrix() {
        assertEquals(28, HeartRules.afterDeath(30));
        assertEquals(20, HeartRules.afterDeath(22));
        assertEquals(18, HeartRules.afterDeath(20));
        assertEquals(16, HeartRules.afterDeath(18));
        assertEquals(10, HeartRules.afterDeath(12));
        assertEquals(10, HeartRules.afterDeath(10));
    }

    @Test void malformedStateFailsClosedToBaseline() {
        assertEquals(20, HeartRules.sanitize(19));
        assertEquals(20, HeartRules.sanitize(100));
    }
}
