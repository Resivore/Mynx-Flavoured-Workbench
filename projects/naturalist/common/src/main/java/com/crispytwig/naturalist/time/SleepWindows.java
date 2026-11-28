package com.crispytwig.naturalist.time;
/** Original species windows, expressed in normalized daily units; unrelated AI gates stay at the call site. */
public final class SleepWindows {
    private SleepWindows() {}
    public static boolean midday(double phase) { return phase > 6000 && phase < 13000; }
    public static boolean bear(double phase) { return (phase < 12000 || phase > 18000) && phase < 23000 && phase > 6000; }
    public static boolean snake(double phase) { return !(phase > 18000 && phase < 23000) && (phase > 12000 || phase < 4000); }
}
