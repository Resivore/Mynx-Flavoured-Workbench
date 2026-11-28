package dev.resivore.mynxtime;
import betterdays.config.ConfigHandler;
import betterdays.time.Time;
import betterdays.time.TimeService;
import betterdays.wrappers.ServerLevelWrapper;
import net.minecraft.core.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.attribute.EnvironmentAttributes;
import net.minecraft.world.clock.*;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.dimension.DimensionType;
import net.minecraft.world.timeline.Timeline;
import java.util.*;
import static org.mockito.Mockito.*;
/** Executes transformed provider methods with controlled world/clock collaborators, never a game loop. */
public final class InjectedBetterDaysProbe {
    private static void setting(String name,Object value) throws Exception {
        var common=ConfigHandler.class.getDeclaredField("COMMON");common.setAccessible(true);
        var field=common.get(null).getClass().getDeclaredField(name);field.setAccessible(true);
        Object configValue=field.get(common.get(null));
        configValue.getClass().getMethod("set",Object.class).invoke(configValue,value);
    }
    public static void run() throws Exception {
        net.minecraft.SharedConstants.tryDetectVersion();net.minecraft.server.Bootstrap.bootStrap();
        Class<?> configClass=Class.forName("com.electronwill.nightconfig.core.CommentedConfig");
        Object config=configClass.getMethod("inMemory").invoke(null);
        Object spec=ConfigHandler.COMMON_SPEC;
        spec.getClass().getMethod("setConfigData",configClass,boolean.class).invoke(spec,config,false);
        setting("daySpeed",0.8125);setting("nightSpeed",1.375);setting("enableSleepFeature",false);
        ServerLevel world=mock(ServerLevel.class); DimensionType dimension=mock(DimensionType.class);
        when(world.registryAccess()).thenReturn(mock(RegistryAccess.class,RETURNS_DEEP_STUBS));
        when(world.dimension()).thenReturn(Level.OVERWORLD);when(world.dimensionType()).thenReturn(dimension);
        ServerClockManager clocks=mock(ServerClockManager.class);when(world.clockManager()).thenReturn(clocks);
        Holder<WorldClock> clock=Holder.direct(new WorldClock());
        Holder<WorldClock> other=Holder.direct(new WorldClock());when(dimension.defaultClock()).thenReturn(Optional.of(other));
        Timeline timeline=mock(Timeline.class);when(timeline.attributes()).thenReturn(Set.of(EnvironmentAttributes.SUN_ANGLE));
        when(timeline.clock()).thenReturn(clock);when(dimension.timelines()).thenReturn(HolderSet.direct(Holder.direct(timeline)));
        ServerLevelWrapper wrapper=mock(ServerLevelWrapper.class);when(wrapper.get()).thenReturn(world);when(wrapper.daylightRuleEnabled()).thenReturn(true);
        TimeService service=new org.objenesis.ObjenesisStd().newInstance(TimeService.class);
        var field=TimeService.class.getDeclaredField("level");field.setAccessible(true);field.set(service,wrapper);
        for(int period:new int[]{24000,72000,48000,100003}) {
            when(timeline.periodTicks()).thenReturn(Optional.of(period));
            for(long tick:new long[]{0,period/2,period,2L*period,3L*period+period/4,period*23500L/24000-1,period*23500L/24000,period*23500L/24000+1,period*12500L/24000-1,period*12500L/24000,period*12500L/24000+1}) {
                when(clocks.getTotalTicks(clock)).thenReturn(tick);
                double phase=Math.floorMod(tick,period)*24000.0/period;
                double expected=phase<12500 || phase>=23500 ? 0.8125 : 1.375;
                if(Math.abs(service.getTimeSpeed(new Time(tick))-expected)>1e-12)throw new AssertionError("Injected rate "+period+"/"+tick);
                if(service.getDayTime().longValue()!=tick)throw new AssertionError("Wrong synchronized clock");
                service.tick();verify(clocks,atLeastOnce()).setRate(clock,(float)expected);
            }
        }
        verify(clocks,never()).setRate(same(other),anyFloat());
        // Disabling Better Days sleep leaves the ordinary selected rate even with no SleepStatus object.
        // No morning handoff or gamerule mutation may occur in this configuration.
        verify(world,never()).getGameRules();
        when(timeline.periodTicks()).thenReturn(Optional.of(24000));
        var sleepers=mock(betterdays.time.SleepStatus.class);
        var sleepField=TimeService.class.getDeclaredField("sleepStatus");sleepField.setAccessible(true);sleepField.set(service,sleepers);
        when(sleepers.allAwake()).thenReturn(false);when(sleepers.ratio()).thenReturn(1.0);when(sleepers.allAsleep()).thenReturn(true);
        setting("enableSleepFeature",true);setting("sleepSpeedAll",100.0);
        if(service.getTimeSpeed(new Time(18000L))!=100.0)throw new AssertionError("Vanilla sleep acceleration changed");
        when(sleepers.allAwake()).thenReturn(true);
        if(service.getTimeSpeed(new Time(18000L))!=1.375)throw new AssertionError("Ordinary rate not restored");
        System.out.println("Transformed Better Days rate, recurring boundary, clock selection and disabled-sleep checks passed");
    }
}
