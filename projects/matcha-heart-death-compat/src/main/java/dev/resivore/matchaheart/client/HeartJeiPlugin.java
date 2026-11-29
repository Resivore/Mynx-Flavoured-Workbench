package dev.resivore.matchaheart.client;

import dev.resivore.matchaheart.HeartDataContract;
import dev.resivore.matchaheart.CrystalHeartDismantlingRecipe;
import dev.resivore.matchaheart.MatchaHeartDeathCompat;
import java.util.LinkedHashSet;
import java.util.Set;
import mezz.jei.api.IModPlugin;
import mezz.jei.api.JeiPlugin;
import mezz.jei.api.constants.RecipeTypes;
import mezz.jei.api.constants.VanillaTypes;
import mezz.jei.api.ingredients.ITypedIngredient;
import mezz.jei.api.recipe.RecipeIngredientRole;
import mezz.jei.api.runtime.IJeiRuntime;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.ItemStack;

/** Exposes the exact owned component recipes to JEI search. */
@JeiPlugin
public final class HeartJeiPlugin implements IModPlugin {
    private static final Identifier UID = Identifier.fromNamespaceAndPath(MatchaHeartDeathCompat.MOD_ID, "jei");
    private static final Set<Identifier> RECIPE_IDS = Set.of(
            Identifier.parse(HeartDataContract.REINFORCED_RECIPE_ID),
            Identifier.parse(CrystalHeartDismantlingRecipe.ID));

    @Override
    public void registerItemSubtypes(mezz.jei.api.registration.ISubtypeRegistration registration) {
        if (!net.fabricmc.loader.api.FabricLoader.getInstance().isModLoaded("matcha_jei_integration")) {
            registration.registerFromDataComponentTypes(net.minecraft.world.item.Items.POISONOUS_POTATO,
                    net.minecraft.core.component.DataComponents.ITEM_MODEL);
        }
    }

    @Override
    public Identifier getPluginUid() {
        return UID;
    }

    @Override
    public void onRuntimeAvailable(IJeiRuntime runtime) {
        var category = runtime.getRecipeManager().getRecipeCategory(RecipeTypes.CRAFTING);
        var output = new LinkedHashSet<ItemStack>();
        runtime.getRecipeManager().createRecipeLookup(RecipeTypes.CRAFTING).includeHidden().get()
                .filter(holder -> RECIPE_IDS.contains(holder.id().identifier()))
                .forEach(holder -> java.util.stream.Stream.of(RecipeIngredientRole.INPUT, RecipeIngredientRole.OUTPUT)
                        .flatMap(role -> runtime.getRecipeManager().getRecipeIngredients(category, holder)
                                .getIngredients(role).stream())
                        .map(ITypedIngredient::getItemStack)
                        .flatMap(java.util.Optional::stream)
                        .map(ItemStack::copy)
                        .forEach(output::add));
        runtime.getIngredientManager().addIngredientsAtRuntime(VanillaTypes.ITEM_STACK, output);
    }
}
