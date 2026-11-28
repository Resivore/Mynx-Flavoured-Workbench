package dev.resivore.mynxtime.mixin;
import dev.resivore.mynxtime.time.CelestialTime;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.ModifyVariable;
@Pseudo
@Mixin(targets = "xaero.hud.minimap.info.BuiltInInfoDisplays", remap = false)
public abstract class XaeroClockMixin {
    @Redirect(method = "lambda$static$14", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/multiplayer/ClientLevel;getOverworldClockTime()J"))
    private static long mynxtime$displayPhase(ClientLevel level) {
        return CelestialTime.resolve(level).map(s -> s.phase().displayTicks()).orElseGet(level::getOverworldClockTime);
    }
    // Keep Xaero's exact formatting/options, but count celestial cycles rather than shifted display midnights.
    @ModifyVariable(method = "lambda$static$14", at = @At("STORE"), index = 9)
    private static int mynxtime$day(int original) {
        return CelestialTime.resolve(Minecraft.getInstance().level)
                .map(s -> (int) (s.phase().day() + 1)).orElse(original);
    }
}
