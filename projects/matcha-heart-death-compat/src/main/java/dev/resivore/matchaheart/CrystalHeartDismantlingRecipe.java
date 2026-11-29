package dev.resivore.matchaheart;

import com.mojang.serialization.MapCodec;
import java.util.List;
import net.fabricmc.fabric.api.recipe.v1.sync.RecipeSynchronization;
import net.minecraft.core.Registry;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ItemStackTemplate;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.CraftingBookCategory;
import net.minecraft.world.item.crafting.CraftingInput;
import net.minecraft.world.item.crafting.CustomRecipe;
import net.minecraft.world.item.crafting.RecipeSerializer;
import net.minecraft.world.item.crafting.display.RecipeDisplay;
import net.minecraft.world.item.crafting.display.ShapelessCraftingRecipeDisplay;
import net.minecraft.world.item.crafting.display.SlotDisplay;
import net.minecraft.world.level.Level;

/** One semantic heart in any slot; vanilla result-slot handling consumes one per craft. */
public final class CrystalHeartDismantlingRecipe extends CustomRecipe {
    public static final String ID = "matcha_heart_death_compat:crystal_heart_dismantling";
    public static final CrystalHeartDismantlingRecipe INSTANCE = new CrystalHeartDismantlingRecipe();
    public static final MapCodec<CrystalHeartDismantlingRecipe> CODEC = MapCodec.unit(INSTANCE);
    public static final StreamCodec<RegistryFriendlyByteBuf, CrystalHeartDismantlingRecipe> STREAM_CODEC =
            StreamCodec.unit(INSTANCE);
    public static final RecipeSerializer<CrystalHeartDismantlingRecipe> SERIALIZER =
            new RecipeSerializer<>(CODEC, STREAM_CODEC);

    public static void register() {
        Registry.register(BuiltInRegistries.RECIPE_SERIALIZER, Identifier.parse(ID), SERIALIZER);
        RecipeSynchronization.synchronizeRecipeSerializer(SERIALIZER);
    }

    @Override
    public boolean matches(CraftingInput input, Level level) {
        return input.ingredientCount() == 1
                && input.items().stream().filter(stack -> !stack.isEmpty())
                        .allMatch(MatchaHeartDeathCompat::isCrystalHeart);
    }

    @Override
    public ItemStack assemble(CraftingInput input) {
        return Stacks.FRAGMENTS.copy();
    }

    @Override public boolean isSpecial() { return false; }
    @Override public boolean showNotification() { return true; }
    @Override public String group() { return ID; }
    @Override public CraftingBookCategory category() { return CraftingBookCategory.MISC; }
    @Override public RecipeSerializer<CrystalHeartDismantlingRecipe> getSerializer() { return SERIALIZER; }

    @Override
    public List<RecipeDisplay> display() {
        ItemStack legacy = Stacks.HEART.copy();
        legacy.set(net.minecraft.core.component.DataComponents.ITEM_MODEL,
                Identifier.withDefaultNamespace("heart_container"));
        legacy.remove(net.minecraft.core.component.DataComponents.CUSTOM_DATA);
        return List.of(new ShapelessCraftingRecipeDisplay(
                List.of(new SlotDisplay.Composite(List.of(slot(Stacks.HEART), slot(legacy)))),
                slot(Stacks.FRAGMENTS), new SlotDisplay.ItemSlotDisplay(Items.CRAFTING_TABLE)));
    }

    private static SlotDisplay slot(ItemStack stack) {
        return new SlotDisplay.ItemStackSlotDisplay(ItemStackTemplate.fromNonEmptyStack(stack));
    }

    private static final class Stacks {
        private static final ItemStack HEART = read("data/matcha/recipe/crafting/crystal_heart.json", true);
        private static final ItemStack FRAGMENTS = read("matcha_heart_death_compat/divine_fragments.json", false);

        private static ItemStack read(String path, boolean recipe) {
            var json = AuthoritativeData.readJson(path);
            if (recipe) json = json.getAsJsonObject().get("result");
            var registries = RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY);
            return ItemStack.CODEC.parse(registries.createSerializationContext(
                    com.mojang.serialization.JsonOps.INSTANCE), json).getOrThrow();
        }
    }
}
