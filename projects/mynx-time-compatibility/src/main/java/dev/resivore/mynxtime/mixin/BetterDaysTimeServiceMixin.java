package dev.resivore.mynxtime.mixin;
import betterdays.config.ConfigHandler;
import betterdays.time.Time;
import betterdays.wrappers.ServerLevelWrapper;
import dev.resivore.mynxtime.time.CelestialPhase;
import dev.resivore.mynxtime.time.CelestialTime;
import net.minecraft.world.level.dimension.DimensionType;
import net.minecraft.core.Holder;
import net.minecraft.world.clock.WorldClock;
import java.util.Optional;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.ModifyVariable;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
@Pseudo
@Mixin(targets = "betterdays.time.TimeService", remap = false)
public abstract class BetterDaysTimeServiceMixin {
    @Shadow @Final public ServerLevelWrapper level;
    @ModifyVariable(method = "internalGetTimeSpeed", at = @At("HEAD"), argsOnly = true)
    private Time mynxtime$phase(Time time) {
        if (!ConfigHandler.Common.enableInterpolatedTime()) return time;
        return CelestialTime.resolve(level.get()).map(s -> {
            // Prediction arguments remain meaningful; only the consumer's unit changes.
            double phase = new CelestialPhase(time.longValue(), s.phase().period()).nominalTicks();
            return new Time(phase + time.fractionalValue() * 24000.0 / s.phase().period());
        }).orElse(time);
    }
    @Inject(method = "internalGetTimeSpeed", at = @At("HEAD"), cancellable = true)
    private void mynxtime$recurringBoundary(Time time, CallbackInfoReturnable<Double> cir) {
        if (!ConfigHandler.Common.enableInterpolatedTime()) {
            // Read current configuration, including reloads. Half-open boundaries recur every cycle.
            double phase = CelestialTime.resolve(level.get()).map(s ->
                    new CelestialPhase(time.longValue(), s.phase().period()).nominalTicks()
                    + time.fractionalValue() * 24000.0 / s.phase().period())
                    .orElse(((time.doubleValue() % 24000) + 24000) % 24000);
            cir.setReturnValue(CelestialPhase.inWindow(phase, ConfigHandler.Common.dayStart(), ConfigHandler.Common.nightStart())
                    ? ConfigHandler.Common.daySpeed(level.get()) : ConfigHandler.Common.nightSpeed(level.get()));
        }
    }
    @Redirect(method = "getDayTime", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;getDefaultClockTime()J"))
    private long mynxtime$clock(net.minecraft.server.level.ServerLevel world) {
        return CelestialTime.resolve(world).map(s -> s.phase().ticks()).orElseGet(world::getDefaultClockTime);
    }
    @Redirect(method = "tick", at = @At(value = "INVOKE", target = "Lnet/minecraft/world/level/dimension/DimensionType;defaultClock()Ljava/util/Optional;"))
    private Optional<Holder<WorldClock>> mynxtime$rateClock(DimensionType dimension) {
        return CelestialTime.resolve(level.get()).map(s -> Optional.of(s.clock())).orElseGet(dimension::defaultClock);
    }
}
