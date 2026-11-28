package dev.resivore.mynxtime;
import net.fabricmc.api.EnvType;
import net.fabricmc.loader.impl.launch.knot.Knot;
import org.spongepowered.asm.mixin.Mixins;
import java.util.Arrays;
/** Production Fabric/Mixin linkage, without launching a Minecraft world or either game entry point. */
public final class ProviderApplicationHarness {
    public static void main(String[] args) throws Exception {
        boolean client=Boolean.parseBoolean(args[0]);
        var knot=new Knot(client?EnvType.CLIENT:EnvType.SERVER);
        var loader=knot.init(new String[]{});
        Mixins.addConfiguration("mynx_time_compatibility.mixins.json");
        if(Boolean.parseBoolean(args[1])) {
            Class<?> target=Class.forName("betterdays.time.TimeService",false,loader);
            for(String token:new String[]{"mynxtime$phase","mynxtime$recurringBoundary","mynxtime$clock","mynxtime$rateClock"})
                if(Arrays.stream(target.getDeclaredMethods()).noneMatch(m->m.getName().contains(token)))throw new AssertionError(token);
        }
        if(Boolean.parseBoolean(args[1]) && !client)
            Class.forName("dev.resivore.mynxtime.InjectedBetterDaysProbe",true,loader).getMethod("run").invoke(null);
        if(client && Boolean.parseBoolean(args[2])) {
            Class<?> target=Class.forName("xaero.hud.minimap.info.BuiltInInfoDisplays",false,loader);
            for(String token:new String[]{"mynxtime$displayPhase","mynxtime$day"})
                if(Arrays.stream(target.getDeclaredMethods()).noneMatch(m->m.getName().contains(token)))throw new AssertionError(token);
        }
        Class.forName("dev.resivore.mynxtime.time.CelestialTime",false,loader);
        System.out.println("Optional-provider production linkage passed: "+String.join(",",args));
    }
}
