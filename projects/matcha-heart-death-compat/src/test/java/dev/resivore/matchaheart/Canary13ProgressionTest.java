package dev.resivore.matchaheart;

import static org.junit.jupiter.api.Assertions.*;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import io.netty.buffer.Unpooled;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.zip.ZipFile;
import mezz.jei.library.plugins.vanilla.crafting.CraftingCategoryExtension;
import net.minecraft.SharedConstants;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.data.registries.VanillaRegistries;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.CraftingInput;
import net.minecraft.world.item.crafting.CraftingRecipe;
import net.minecraft.world.item.crafting.Recipe;
import net.minecraft.world.item.crafting.RecipeHolder;
import net.minecraft.world.item.crafting.RecipeMap;
import net.minecraft.world.item.crafting.display.ShapelessCraftingRecipeDisplay;
import net.minecraft.world.item.crafting.display.SlotDisplay;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

final class Canary13ProgressionTest {
    private static final Path ROOT = Path.of(System.getProperty("workbenchRoot"));
    private static HolderLookup.Provider registries;
    private static CrystalHeartDismantlingRecipe recipe;

    @BeforeAll static void bootstrap() {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        if (!BuiltInRegistries.RECIPE_SERIALIZER.containsKey(Identifier.parse(CrystalHeartDismantlingRecipe.ID))) {
            CrystalHeartDismantlingRecipe.register();
        }
        var builtIns = RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY);
        var vanilla = VanillaRegistries.createLookup();
        registries = HolderLookup.Provider.create(java.util.stream.Stream.concat(
                builtIns.listRegistries(), vanilla.listRegistries().filter(r -> builtIns.lookup(r.key()).isEmpty())));
        BuiltInRegistries.DATA_COMPONENT_INITIALIZERS.build(registries).forEach(pending -> pending.apply());
        recipe = (CrystalHeartDismantlingRecipe) AuthoritativeData.decodeRecipe(
                "data/matcha_heart_death_compat/recipe/crystal_heart_dismantling.json", registries);
    }

    @Test void actualItemTransactionCoversEveryRequestedHealthCountAndBothHands() {
        for (int hearts : new int[] {5, 9, 10, 20, 29, 30}) {
            for (int count : new int[] {1, 3, 64}) {
                ItemStack reinforced = reinforced();
                reinforced.setCount(count);
                int after = HeartUse.apply(reinforced, InteractionHand.MAIN_HAND, hearts * 2);
                assertEquals(Math.min(30, hearts + 1) * 2, after);
                assertEquals(count - (hearts < 30 ? 1 : 0), reinforced.getCount());
                assertEquals(hearts < 30, HeartUseFeedback.profileForSuccessfulUse(hearts * 2, after).isPresent());
                for (ItemStack other : List.of(heart(false), heart(true), new ItemStack(Items.POISONOUS_POTATO))) {
                    assertEquals(hearts * 2, HeartUse.apply(other, InteractionHand.MAIN_HAND, hearts * 2));
                    assertEquals(1, other.getCount());
                }
                ItemStack offhand = reinforced();
                assertEquals(hearts * 2, HeartUse.apply(offhand, InteractionHand.OFF_HAND, hearts * 2));
                assertEquals(1, offhand.getCount());
            }
        }
    }

    @Test void persistedCodecAndDeathKeepEveryExistingLegalValue() {
        var codec = MatchaHeartDeathCompat.MAX_HEALTH.persistenceCodec();
        for (int value = 10; value <= 60; value += 2) {
            var encoded = codec.encodeStart(JsonOps.INSTANCE, value).getOrThrow();
            int restored = codec.parse(JsonOps.INSTANCE, encoded).getOrThrow();
            assertEquals(value, HeartRules.sanitize(restored));
            assertEquals(Math.max(10, value - 2), HeartRules.afterDeath(restored));
        }
    }

    @Test void bothSavedModelsMatchEveryCraftingPositionWithoutMutatingInput() {
        for (boolean legacy : List.of(false, true)) {
            for (int size : new int[] {2, 3}) {
                for (int slot = 0; slot < size * size; slot++) {
                    ItemStack heart = heart(legacy);
                    heart.setCount(64);
                    var stacks = new ArrayList<ItemStack>(java.util.Collections.nCopies(size * size, ItemStack.EMPTY));
                    stacks.set(slot, heart);
                    CraftingInput input = CraftingInput.of(size, size, stacks);
                    assertTrue(recipe.matches(input, null));
                    ItemStack first = recipe.assemble(input);
                    first.shrink(1);
                    assertEquals(14, recipe.assemble(input).getCount());
                    assertEquals(64, heart.getCount());
                    assertTrue(recipe.getRemainingItems(input).stream().allMatch(ItemStack::isEmpty));
                }
            }
        }
    }

    @Test void repeatedCraftingYieldsFourteenPerConsumedHeartWithNoRemainders() {
        for (boolean legacy : List.of(false, true)) {
            ItemStack stack = heart(legacy);
            stack.setCount(64);
            int total = 0;
            while (!stack.isEmpty()) {
                CraftingInput input = CraftingInput.of(1, 1, List.of(stack));
                assertTrue(recipe.matches(input, null));
                total += recipe.assemble(input).getCount();
                assertTrue(recipe.getRemainingItems(input).getFirst().isEmpty());
                // Vanilla result-slot crafting consumes one from each occupied slot.
                stack.shrink(1);
            }
            assertEquals(896, total);
            assertFalse(recipe.matches(CraftingInput.of(1, 1, List.of(ItemStack.EMPTY)), null));
        }
    }

    @Test void incorrectIdentitiesAndExtraInputsFailClosed() {
        ItemStack unrelated = new ItemStack(Items.POISONOUS_POTATO);
        unrelated.set(DataComponents.ITEM_MODEL, Identifier.parse("other:heart_container"));
        unrelated.set(DataComponents.ITEM_NAME, heart(false).get(DataComponents.ITEM_NAME));
        ItemStack wrongBase = new ItemStack(Items.POTATO);
        wrongBase.set(DataComponents.ITEM_MODEL, Identifier.parse("matcha:heart_container"));
        for (ItemStack bad : List.of(new ItemStack(Items.POISONOUS_POTATO), reinforced(), unrelated, wrongBase)) {
            assertFalse(recipe.matches(CraftingInput.of(1, 1, List.of(bad)), null));
        }
        assertFalse(recipe.matches(CraftingInput.of(2, 1, List.of(heart(false), heart(true))), null));
        assertFalse(recipe.matches(CraftingInput.of(2, 1, List.of(heart(false), new ItemStack(Items.STICK))), null));
    }

    @Test void fragmentOutputExactlyMatchesUpstreamAndEffectiveMaterialEquivalence() throws Exception {
        JsonObject favour = upstream("data/matcha/recipe/crafting/divine_favour.json");
        assertEquals("minecraft:turtle_scute", favour.getAsJsonObject("key").get("#").getAsString());
        assertEquals(9, favour.getAsJsonArray("pattern").asList().stream()
                .mapToInt(row -> (int) row.getAsString().chars().filter(c -> c == '#').count()).sum());
        assertEquals("minecraft:nether_star", favour.getAsJsonObject("result").get("id").getAsString());
        ItemStack fragments = decodeStack(upstream("data/matcha/recipe/crafting/divine_fragment.json").getAsJsonObject("result"));
        assertEquals(9, fragments.getCount());
        ItemStack output = recipe.assemble(CraftingInput.of(1, 1, List.of(heart(false))));
        assertTrue(ItemStack.isSameItemSameComponents(fragments, output));
        assertEquals(14, output.getCount());
        JsonObject crystal = AuthoritativeData.readJson("data/matcha/recipe/crafting/crystal_heart.json").getAsJsonObject();
        assertEquals("minecraft:turtle_scute", crystal.getAsJsonObject("key").get("f").getAsString());
        assertEquals("minecraft:nether_star", crystal.getAsJsonObject("key").get("d").getAsString());
        assertEquals(5, crystal.getAsJsonArray("pattern").asList().stream()
                .mapToInt(row -> (int) row.getAsString().chars().filter(c -> c == 'f').count()).sum());
        assertEquals(1, crystal.getAsJsonArray("pattern").asList().stream()
                .mapToInt(row -> (int) row.getAsString().chars().filter(c -> c == 'd').count()).sum());
    }

    @Test void synchronizedRecipeHolderRetainsMatcherAndDisplay() {
        var buffer = new RegistryFriendlyByteBuf(Unpooled.buffer(), RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY));
        try {
            RecipeHolder.STREAM_CODEC.encode(buffer, holder());
            var decoded = RecipeHolder.STREAM_CODEC.decode(buffer);
            assertEquals(holder().id(), decoded.id());
            var synchronizedRecipe = assertInstanceOf(CrystalHeartDismantlingRecipe.class, decoded.value());
            assertTrue(synchronizedRecipe.matches(CraftingInput.of(1, 1, List.of(heart(true))), null));
            assertFalse(synchronizedRecipe.matches(CraftingInput.of(1, 1, List.of(reinforced())), null));
            assertEquals(14, synchronizedRecipe.assemble(CraftingInput.of(1, 1, List.of(heart(false)))).getCount());
            assertEquals(recipe.display(), synchronizedRecipe.display());
        } finally { buffer.release(); }
    }

    @Test void realJeiCraftingExtensionUsesBothSemanticInputsAndExactOutput() {
        var extension = new CraftingCategoryExtension();
        assertFalse(recipe.isSpecial());
        assertTrue(extension.isHandled(holder()));
        var ingredients = extension.getIngredients(holder());
        assertEquals(1, ingredients.size());
        var variants = assertInstanceOf(SlotDisplay.Composite.class, ingredients.getFirst());
        assertEquals(2, variants.contents().size());
        for (var variant : variants.contents()) {
            var stack = assertInstanceOf(SlotDisplay.ItemStackSlotDisplay.class, variant).stack().create();
            assertTrue(MatchaHeartDeathCompat.isCrystalHeart(stack));
        }
        var display = assertInstanceOf(ShapelessCraftingRecipeDisplay.class, recipe.display().getFirst());
        assertEquals(14, assertInstanceOf(SlotDisplay.ItemStackSlotDisplay.class, display.result()).stack().create().getCount());
    }

    @Test void reloadPreservesDismantlingAlongsideOriginalEffectiveCrafting() {
        var dummy = AuthoritativeData.decodeRecipe("data/matcha/recipe/crafting/sculk_sensor.json", registries);
        var resolved = RecipeMap.create(List.of(holder(),
                new RecipeHolder<>(ResourceKey.create(Registries.RECIPE, Identifier.parse(HeartDataContract.REINFORCED_RECIPE_ID)), dummy),
                new RecipeHolder<>(ResourceKey.create(Registries.RECIPE, Identifier.parse(HeartDataContract.RESONANT_FAVOUR_RECIPE_ID)), dummy)));
        for (int reload = 0; reload < 2; reload++) {
            resolved = RecipeMapEnforcer.enforce(resolved, registries);
            assertSame(recipe, resolved.byKey(holder().id()).value());
            assertNotNull(resolved.byKey(ResourceKey.create(Registries.RECIPE, Identifier.parse(HeartDataContract.RECIPE_ID))));
            assertEquals(6, resolved.values().size());
        }
    }

    @Test void allFiveOfudaTradePredicatesStillAcceptCurrentAndNormalizedLegacyHearts() throws Exception {
        for (String trade : List.of("2/avesta", "2/quran", "2/tanakh", "3/enoch", "4/solomon")) {
            String path = "data/matcha/villager_trade/librarian/" + trade + ".json";
            JsonObject cost = upstream(path).getAsJsonObject("additional_wants");
            ItemStack expected = decodeStack(cost);
            for (boolean legacy : List.of(false, true)) {
                ItemStack heart = heart(legacy);
                MatchaHeartDeathCompat.sanitizeCrystal(heart);
                assertEquals(expected.getItem(), heart.getItem());
                cost.getAsJsonObject("components").keySet().forEach(key -> {
                    var type = BuiltInRegistries.DATA_COMPONENT_TYPE.getValue(Identifier.parse(key));
                    assertEquals(expected.get(type), heart.get(type), trade + ":" + key);
                });
            }
            assertFalse(Files.exists(ROOT.resolve("projects/matcha-heart-death-compat/src/main/resources/" + path)));
            assertFalse(Files.exists(ROOT.resolve("projects/matcha-heart-death-compat/src/main/resources/resourcepacks/heart_progression/" + path)));
        }
    }

    @Test void effectiveUpstreamPlayerHealthWriterAndConsumptionFunctionsRemainNeutral() throws Exception {
        for (String function : List.of("set_max_hp", "set_max_hp.macro", "use_crystal_heart", "hpdown", "decrease_minimum_hearts")) {
            String path = "data/matcha/function/mechanics/heart_container/" + function + ".mcfunction";
            String body = Files.readString(ROOT.resolve("projects/matcha-heart-death-compat/src/main/resources/resourcepacks/heart_progression/" + path));
            assertEquals(List.of("return 0"), body.lines().filter(line -> !line.isBlank() && !line.startsWith("#")).toList());
        }
        assertTrue(HeartDataContract.blocksFunction(HeartDataContract.PROCESS_FUNCTION_ID));
        JsonObject advancement = AuthoritativeData.readJson("data/matcha/advancement/mechanics/crystal_heart_used.json").getAsJsonObject();
        assertFalse(advancement.has("rewards"));
        assertTrue(advancement.toString().contains("minecraft:impossible"));
    }

    private static RecipeHolder<CraftingRecipe> holder() {
        return new RecipeHolder<>(ResourceKey.create(Registries.RECIPE, Identifier.parse(CrystalHeartDismantlingRecipe.ID)), recipe);
    }
    private static ItemStack reinforced() {
        return decodeStack(AuthoritativeData.readJson("data/matcha_heart_death_compat/recipe/reinforced_crystal_heart.json")
                .getAsJsonObject().getAsJsonObject("result"));
    }
    private static ItemStack heart(boolean legacy) {
        ItemStack stack = decodeStack(AuthoritativeData.readJson("data/matcha/recipe/crafting/crystal_heart.json")
                .getAsJsonObject().getAsJsonObject("result"));
        if (legacy) {
            stack.set(DataComponents.ITEM_MODEL, Identifier.withDefaultNamespace("heart_container"));
            stack.remove(DataComponents.CUSTOM_DATA);
        }
        return stack;
    }
    private static ItemStack decodeStack(JsonObject json) {
        return ItemStack.CODEC.parse(registries.createSerializationContext(JsonOps.INSTANCE), json).getOrThrow();
    }
    private static JsonObject upstream(String path) throws Exception {
        try (var zip = new ZipFile(ROOT.resolve(HeartDataContract.MATCHA_ARCHIVE).toFile());
             var input = zip.getInputStream(zip.getEntry(path))) {
            return JsonParser.parseString(new String(input.readAllBytes(), java.nio.charset.StandardCharsets.UTF_8)).getAsJsonObject();
        }
    }
}
