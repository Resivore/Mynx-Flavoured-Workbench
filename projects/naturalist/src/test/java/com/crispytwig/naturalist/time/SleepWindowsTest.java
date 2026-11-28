package com.crispytwig.naturalist.time;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class SleepWindowsTest {
    @Test void everySpeciesWindowRecursOverMultipleDaysAndArbitraryPeriods() {
        for(int period:new int[]{24000,72000,48000,100003}) {
            for(long t=0;t<period*3L;t++) {
                double p=new CelestialPhase(t,period).nominalTicks();
                assertEquals(p>6000 && p<13000,SleepWindows.midday(p));
                assertEquals((p>6000 && p<12000)||(p>18000 && p<23000),SleepWindows.bear(p));
                assertEquals((p>12000 && p<=18000)||p>=23000||p<4000,SleepWindows.snake(p));
                assertEquals(SleepWindows.snake(p),SleepWindows.snake(new CelestialPhase(t+period,period).nominalTicks()));
            }
        }
        assertFalse(SleepWindows.midday(6000));assertFalse(SleepWindows.midday(13000));
        assertFalse(SleepWindows.bear(12000));assertFalse(SleepWindows.bear(18000));
        assertFalse(SleepWindows.snake(4000));assertTrue(SleepWindows.snake(0));
    }
}
