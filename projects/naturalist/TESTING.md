# Testing Naturalist C9 celestial behavior

Use the exact current artifact filename/hash in WORKBENCH_STATUS.json on both client and server. Existing C8 acceptance does not apply to these new bytes. No owner migration or save editing is required. Record only owner-directed Minecraft observations, separately from builds and tests; automated work must not inspect or manipulate gameplay/testing profiles.

1. Observe Bear, Capybara, Lion, Snake and Tiger over at least three full celestial cycles under vanilla (24000), Matcha (72000) and a disposable 48000-tick timeline. Compare normalized phase to the windows below. Test immediately before/at/after each endpoint.

| Species | Original nominal window, normalized to the active period |
|---|---|
| Bear | (6000,12000) and (18000,23000) |
| Capybara, Lion, Tiger | (6000,13000) |
| Snake | (12000,28000), wrapping to 4000 next dawn, excluding (18000,23000) |

2. Confirm all existing nontime sleep gates still work: Bear wake cooldown/anger/water; Cat tame/target/water gates; Capybara ground/water/sit/love/injury; Snake anger/water. Check waking and interruption when a boundary is crossed, including through accelerated native Matcha sleep.
3. Check reconnect, chunk unload/reload, server restart, backward/forward time commands and timeline reload. Later days must repeat behavior instead of permanently failing absolute-tick comparisons.
4. Recheck Bird, Alligator, Firefly, Komodo Dragon, Rat and NocturnalHostile brightness-based behavior; those consumers were not changed. Check representative spawn conditions, growth, egg laying/hatching, digestion, tail regrowth, snail drops, FOLLOW/WANDER/STAY owner controls, rendered variants and eggs. Those elapsed timers and unrelated systems must remain unchanged.

Static procedure: Java 25, Gradle 9.6.1, Loom 1.17.19; provide `naturalistOriginalJar`, `naturalistLegacyMinecraftJar` and the exact accepted C8 `naturalistAcceptedArtifact` paths. Run `build persistenceTest itemModelTest`. The build includes lifecycle, resource-codec, optional-startup and recurring-window tests. The resource baseline test verifies the accepted C8 SHA-256 and compares all staged assets/data/mixin configurations byte-for-byte. Run the applicable tools/Verify-*.ps1 verifiers as additional source checks. No Minecraft runtime pass is inferred.
