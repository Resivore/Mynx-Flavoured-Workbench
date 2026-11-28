package com.yungnickyoung.minecraft.ribbits.time;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import net.minecraft.core.Holder;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.attribute.EnvironmentAttributes;
import net.minecraft.world.clock.ClockTimeMarker;
import net.minecraft.world.clock.WorldClock;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.dimension.BuiltinDimensionTypes;
import net.minecraft.world.timeline.Timeline;

/** Stateless: resolves current registry holders and synchronized clock on every observation.
 * No cached world, datapack, clock offset, client extrapolator, or global getter mutation.
 * Each independent project carries this small implementation in its own namespace.
 */
public final class CelestialTime {
    private CelestialTime() {}
    public record Snapshot(Holder<WorldClock> clock, CelestialPhase phase,
                           Map<ResourceKey<ClockTimeMarker>, ClockTimeMarker> markers) {
        public String identity() { return clock.unwrapKey().map(k -> k.identifier().toString()).orElse("direct") + "/" + phase.period(); }
    }
    public static Optional<Snapshot> resolve(Level level) {
        var dimensions = level.registryAccess().lookupOrThrow(Registries.DIMENSION_TYPE);
        var overworld = level.dimension().equals(Level.OVERWORLD) ? level.dimensionType()
                : dimensions.getOrThrow(BuiltinDimensionTypes.OVERWORLD).value();
        Timeline selected = null;
        // Use the active Overworld celestial track, not an independently named moon/schedule period.
        // Multiple sun tracks cannot be unambiguously interpreted as one daily clock: leave the consumer unchanged.
        for (var holder : overworld.timelines()) {
            Timeline timeline = holder.value();
            if (timeline.attributes().contains(EnvironmentAttributes.SUN_ANGLE)) {
                if (selected != null) return Optional.empty();
                selected = timeline;
            }
        }
        if (selected == null || selected.periodTicks().isEmpty()) return Optional.empty();
        int period = selected.periodTicks().get();
        if (period <= 0) return Optional.empty();
        Map<ResourceKey<ClockTimeMarker>, ClockTimeMarker> markers = new LinkedHashMap<>();
        selected.registerTimeMarkers(markers::put);
        return Optional.of(new Snapshot(selected.clock(),
                new CelestialPhase(level.clockManager().getTotalTicks(selected.clock()), period), Map.copyOf(markers)));
    }
    public static CelestialPhase phase(Level level) {
        return resolve(level).map(Snapshot::phase).orElseGet(() -> new CelestialPhase(level.getOverworldClockTime(), 24000));
    }
    public static String identity(Level level) {
        return resolve(level).map(Snapshot::identity).orElse("legacy/24000");
    }
}
