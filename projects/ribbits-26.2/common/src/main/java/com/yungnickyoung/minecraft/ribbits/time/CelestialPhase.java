package com.yungnickyoung.minecraft.ribbits.time;

/** Pure celestial arithmetic. 24,000 is a presentation/configuration unit, never a world period. */
public record CelestialPhase(long ticks, int period) {
    public CelestialPhase { if (period <= 0) throw new IllegalArgumentException("Non-periodic celestial timeline"); }
    public long day() { return Math.floorDiv(ticks, period); }
    public long phaseTicks() { return Math.floorMod(ticks, period); }
    public double normalized() { return (double) phaseTicks() / period; }
    public double nominalTicks() { return phaseTicks() * 24000.0 / period; }
    // Xaero truncates fractional nominal ticks before formatting. Encode the exact minute
    // at its first representable nominal tick (e.g. 12:40 is 12667, not 12666).
    public long displayTicks() { return (phaseTicks() * 1440L / period * 1000L + 59L) / 60L; }
    public int minuteOfDay() { return (int) ((phaseTicks() * 1440L / period + 360) % 1440); }
    public static boolean inWindow(double phase, double start, double end) {
        start = ((start % 24000) + 24000) % 24000;
        end = ((end % 24000) + 24000) % 24000;
        return start < end ? phase >= start && phase < end : start > end && (phase >= start || phase < end);
    }
}
