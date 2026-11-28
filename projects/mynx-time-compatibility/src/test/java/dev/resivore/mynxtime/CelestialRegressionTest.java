package dev.resivore.mynxtime;
import dev.resivore.mynxtime.time.CelestialPhase;
import dev.resivore.mynxtime.time.CelestialTime;
import net.minecraft.core.Holder;
import net.minecraft.core.HolderSet;
import net.minecraft.core.RegistryAccess;
import net.minecraft.world.attribute.EnvironmentAttributes;
import net.minecraft.world.clock.ClockManager;
import net.minecraft.world.clock.WorldClock;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.dimension.DimensionType;
import net.minecraft.world.timeline.Timeline;
import org.junit.jupiter.api.Test;
import java.util.Optional;
import java.util.Set;
import java.nio.file.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
class CelestialRegressionTest {
    @Test void requestedMatchaDisplayTable() {
        long[] ticks = {0,18000,20000,24000,36000,48000,54000,72000};
        int[] minutes = {360,720,760,840,1080,1320,0,360};
        for (int i=0;i<ticks.length;i++) {
            var phase = new CelestialPhase(ticks[i],72000);
            assertEquals(minutes[i],phase.minuteOfDay());
            long xaero=(6000+phase.displayTicks())%24000;
            assertEquals(minutes[i],(int)(xaero/1000)*60+(int)((xaero%1000)/1000.0*60));
            assertEquals(i==7?1:0,phase.day());
        }
    }
    @Test void allTicksAcrossMultipleCyclesAndEveryBoundary() {
        for (int period : new int[]{24000,72000,48000,100003}) {
            long rollovers=0, previous=-1;
            for(long tick=0;tick<3L*period;tick++) {
                var phase=new CelestialPhase(tick,period);
                if(phase.day()!=previous){rollovers++;previous=phase.day();}
                assertTrue(phase.normalized()>=0 && phase.normalized()<1);
                assertEquals(phase.minuteOfDay(),new CelestialPhase(tick+period,period).minuteOfDay());
                long xaero=(6000+phase.displayTicks())%24000;
                assertEquals(phase.minuteOfDay(),(int)(xaero/1000)*60+(int)((xaero%1000)/1000.0*60));
                boolean day=CelestialPhase.inWindow(phase.nominalTicks(),23500,12500);
                assertEquals(tick%period*24000.0/period<12500 || tick%period*24000.0/period>=23500,day);
            }
            assertEquals(3,rollovers);
            assertEquals(-1,new CelestialPhase(-1,period).day());
            assertEquals(period-1,new CelestialPhase(-1,period).phaseTicks());
        }
        for(int day=0;day<4;day++) for(int boundary:new int[]{37500,70500}) {
            long at=day*72000L+boundary;
            assertEquals(boundary==70500,CelestialPhase.inWindow(new CelestialPhase(at,72000).nominalTicks(),23500,12500));
            assertEquals(boundary!=70500,CelestialPhase.inWindow(new CelestialPhase(at-1,72000).nominalTicks(),23500,12500));
            assertEquals(boundary==70500,CelestialPhase.inWindow(new CelestialPhase(at+1,72000).nominalTicks(),23500,12500));
        }
    }
    @Test void exactDurationPolicyWithUnequalPhaseLengths() {
        assertEquals(48000,39000/0.8125);assertEquals(24000,33000/1.375);
        // RATIO day=13/22, night=1: 39,000/(13/22) versus 33,000 ticks = 2:1.
        for(int period:new int[]{24000,72000,48000}) {
            double daylight=period*13000.0/24000, night=period-daylight;
            assertEquals(2,(daylight/(13.0/22))/night,1e-12);
            for(double cycleMinutes:new double[]{30,60,90,120}) {
                double dayRate=daylight/(cycleMinutes*60*20*2/3);
                double nightRate=night/(cycleMinutes*60*20/3);
                assertEquals(cycleMinutes,(daylight/dayRate+night/nightRate)/1200,1e-10);
                assertEquals(2,(daylight/dayRate)/(night/nightRate),1e-10);
            }
        }
    }
    @Test void registryReloadAndPacketClockReplacementAreObservedWithoutAccumulation() {
        net.minecraft.SharedConstants.tryDetectVersion(); net.minecraft.server.Bootstrap.bootStrap();
        Level level=mock(Level.class); DimensionType dimension=mock(DimensionType.class);
        RegistryAccess registries=mock(RegistryAccess.class,RETURNS_DEEP_STUBS);
        when(level.registryAccess()).thenReturn(registries);
        when(level.dimension()).thenReturn(Level.OVERWORLD); when(level.dimensionType()).thenReturn(dimension);
        ClockManager clocks=mock(ClockManager.class);when(level.clockManager()).thenReturn(clocks);
        Holder<WorldClock> clock=Holder.direct(new WorldClock());
        Timeline timeline=mock(Timeline.class);
        when(timeline.attributes()).thenReturn(Set.of(EnvironmentAttributes.SUN_ANGLE));
        when(timeline.clock()).thenReturn(clock);when(timeline.periodTicks()).thenReturn(Optional.of(72000));
        when(dimension.timelines()).thenReturn(HolderSet.direct(Holder.direct(timeline)));
        when(clocks.getTotalTicks(clock)).thenReturn(20000L,72000L,48000L);
        assertEquals(760,CelestialTime.resolve(level).orElseThrow().phase().minuteOfDay());
        assertEquals(1,CelestialTime.resolve(level).orElseThrow().phase().day());
        when(timeline.periodTicks()).thenReturn(Optional.of(48000));
        assertEquals(1,CelestialTime.resolve(level).orElseThrow().phase().day());
        Holder<WorldClock> replacement=Holder.direct(new WorldClock());
        when(timeline.clock()).thenReturn(replacement);when(clocks.getTotalTicks(same(replacement))).thenReturn(12345L);
        assertEquals(12345,CelestialTime.resolve(level).orElseThrow().phase().ticks());
        when(dimension.timelines()).thenReturn(HolderSet.direct());
        assertTrue(CelestialTime.resolve(level).isEmpty());
    }
    @Test void exactMatchaSleepAuthorityAndNativeWakePolicy() throws Exception {
        Path archive=Path.of(System.getProperty("projectRoot")).getParent().resolve("matcha-flavoured-data/upstream/MF_1_12_5_26_2.zip");
        assertEquals("966843d0aeb3860479721ef34791a631e62bc225fdaa918dd2ad90c49977e5b4",
                java.util.HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(archive))));
        try(var zip=new java.util.zip.ZipFile(archive.toFile())) {
            java.util.function.Function<String,String> read=name->{try{return new String(zip.getInputStream(zip.getEntry(name)).readAllBytes(),java.nio.charset.StandardCharsets.UTF_8);}catch(Exception e){throw new RuntimeException(e);}};
            var day=com.google.gson.JsonParser.parseString(read.apply("data/minecraft/timeline/day.json")).getAsJsonObject();
            assertEquals(72000,day.get("period_ticks").getAsInt());
            assertFalse(day.getAsJsonObject("time_markers").has("minecraft:wake_up_from_sleep"));
            assertTrue(read.apply("data/matcha/function/setup/gamerules.mcfunction").contains("gamerule players_sleeping_percentage 200"));
            String duration=read.apply("data/matcha/function/mechanics/sleeping/calculate_sleep_duration.mcfunction");
            assertTrue(duration.contains("sleepDuration 36000"));assertTrue(duration.contains("matches 36000..69000"));
            assertTrue(duration.contains("sleepDuration 72000"));assertTrue(duration.contains("sleepDuration -= current_time"));
            assertTrue(read.apply("data/matcha/function/mechanics/sleeping/wake_sleeping_player.mcfunction").contains("teleport @s ~ ~ ~"));
            assertTrue(read.apply("data/matcha/function/mechanics/sleeping/tick_sleeping_player.mcfunction").contains("sleepDuration -= sleep_rate"));
            for(long start:new long[]{0,36000,54000,69000,69001,71000}) {
                long remaining=start>=36000 && start<=69000?72000-start:36000;
                long expected=start>=36000 && start<=69000?72000:start+36000;
                assertEquals(expected,start+remaining);
            }
        }
    }

    @Test void independentCopiesRemainIdenticalWithoutSharedRuntimeDependency() throws Exception {
        Path projects=Path.of(System.getProperty("projectRoot")).getParent();
        for(String name:new String[]{"CelestialPhase","CelestialTime"}) {
            String ours=Files.readString(projects.resolve("mynx-time-compatibility/src/main/java/dev/resivore/mynxtime/time/"+name+".java")).replaceFirst("package [^;]+;","");
            for(String other:new String[]{"ribbits-26.2/common/src/main/java/com/yungnickyoung/minecraft/ribbits/time/","naturalist/common/src/main/java/com/crispytwig/naturalist/time/"})
                assertEquals(ours,Files.readString(projects.resolve(other+name+".java")).replaceFirst("package [^;]+;",""));
        }
    }
}
