package dev.resivore.matchaheart;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import net.minecraft.SharedConstants;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.server.Bootstrap;
import net.minecraft.sounds.SoundEvents;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

final class HeartUseFeedbackTest {
    private static final Path PROJECT = Path.of(System.getProperty("workbenchRoot"))
            .resolve("projects/matcha-heart-death-compat");

    @BeforeAll
    static void bootstrapRegistries() {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
    }

    @Test
    void reinforcedSuccessSelectsLowerBeaconToneAndGlowProfile() {
        int before = 18;
        int after = HeartRules.afterReinforced(before);

        assertEquals(20, after, "Reinforced Crystal Heart state transition changed");
        HeartUseFeedback.Profile profile = HeartUseFeedback.profileForSuccessfulUse(
                before, after).orElseThrow();

        assertSame(HeartUseFeedback.REINFORCED, profile);
        assertSame(SoundEvents.BEACON_POWER_SELECT, profile.sound());
        assertEquals(Identifier.withDefaultNamespace("block.beacon.power_select"),
                BuiltInRegistries.SOUND_EVENT.getKey(profile.sound()));
        assertEquals(0.75F, profile.volume());
        assertEquals(0.90F, profile.pitch());
        assertEquals(Identifier.withDefaultNamespace("glow"),
                BuiltInRegistries.PARTICLE_TYPE.getKey(profile.particle()));
        assertEquals(14, profile.particleCount());
        assertEquals(0.30D, profile.xSpread());
        assertEquals(0.35D, profile.ySpread());
        assertEquals(0.30D, profile.zSpread());
        assertEquals(0.010D, profile.speed());
    }

    @Test
    void onlySuccessfulReinforcedTransitionsSelectFeedback() {
        for (int before = 10; before <= 60; before += 2) {
            assertTrue(HeartUseFeedback.profileForSuccessfulUse(before, HeartRules.afterCrystal(before)).isEmpty());
            assertEquals(before < 60, HeartUseFeedback.profileForSuccessfulUse(
                    before, HeartRules.afterReinforced(before)).isPresent());
        }
    }

    @Test
    void productionDispatchRemainsServerMainHandSuccessOnlyAndPostState() throws Exception {
        String initializer = Files.readString(PROJECT.resolve(
                "src/main/java/dev/resivore/matchaheart/MatchaHeartDeathCompat.java"),
                StandardCharsets.UTF_8);
        String feedback = Files.readString(PROJECT.resolve(
                "src/main/java/dev/resivore/matchaheart/HeartUseFeedback.java"),
                StandardCharsets.UTF_8);

        int serverMainHandGuard = initializer.indexOf(
                "if (hand != InteractionHand.MAIN_HAND) return InteractionResult.FAIL");
        int rejectionGate = initializer.indexOf("if (after == before)");
        int consume = initializer.indexOf("HeartUse.apply(stack, hand, before)");
        int stateChange = initializer.indexOf("setState(serverPlayer, after)");
        int feedbackDispatch = initializer.indexOf("HeartUseFeedback.emitSuccessful(");
        int success = initializer.lastIndexOf("return InteractionResult.SUCCESS");

        assertTrue(serverMainHandGuard >= 0);
        assertTrue(serverMainHandGuard < rejectionGate);
        assertTrue(serverMainHandGuard < consume);
        assertTrue(consume < rejectionGate);
        assertTrue(consume < stateChange);
        assertTrue(stateChange < feedbackDispatch,
                "Success feedback must dispatch only after the existing state change");
        assertTrue(feedbackDispatch < success);

        assertTrue(feedback.contains("ServerLevel level = player.level()"));
        assertTrue(feedback.contains("player.getY(CHEST_HEIGHT_FRACTION)"));
        assertTrue(feedback.contains("level.playSound("));
        assertTrue(feedback.contains("level.sendParticles("));
        assertFalse(feedback.contains("ParticleTypes.HEART"));
    }
}
