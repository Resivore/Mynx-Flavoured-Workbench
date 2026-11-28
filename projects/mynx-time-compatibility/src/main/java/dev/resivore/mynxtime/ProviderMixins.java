package dev.resivore.mynxtime;
import java.util.List;
import java.util.Set;
import net.fabricmc.loader.api.FabricLoader;
import org.objectweb.asm.tree.ClassNode;
import org.spongepowered.asm.mixin.extensibility.IMixinConfigPlugin;
import org.spongepowered.asm.mixin.extensibility.IMixinInfo;
/** Optional integrations are never linked unless their provider is present. Required injections
 * then validate the actual implementation seam instead of imposing a speculative version ceiling. */
public final class ProviderMixins implements IMixinConfigPlugin {
    public boolean shouldApplyMixin(String target, String mixin) {
        return FabricLoader.getInstance().isModLoaded(mixin.endsWith("XaeroClockMixin") ? "xaerominimap" : "betterdays");
    }
    public void onLoad(String pkg) {}
    public String getRefMapperConfig() { return null; }
    public void acceptTargets(Set<String> own, Set<String> other) {}
    public List<String> getMixins() { return null; }
    public void preApply(String n, ClassNode c, String m, IMixinInfo i) {}
    public void postApply(String n, ClassNode c, String m, IMixinInfo i) {}
}
