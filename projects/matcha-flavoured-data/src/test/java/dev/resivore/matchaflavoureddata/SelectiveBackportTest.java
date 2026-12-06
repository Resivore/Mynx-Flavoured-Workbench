package dev.resivore.matchaflavoureddata;

import com.google.gson.JsonParser;
import com.mojang.serialization.Codec;
import com.mojang.serialization.JsonOps;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.event.registry.DynamicRegistries;
import net.minecraft.SharedConstants;
import net.minecraft.advancements.Advancement;
import net.minecraft.commands.Commands;
import net.minecraft.commands.functions.CommandFunction;
import net.minecraft.core.Registry;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.RegistryDataLoader;
import net.minecraft.server.Bootstrap;
import net.minecraft.server.packs.*;
import net.minecraft.server.packs.repository.PackSource;
import net.minecraft.server.packs.resources.MultiPackResourceManager;
import net.minecraft.server.permissions.PermissionSet;
import net.minecraft.tags.TagLoader;
import net.minecraft.world.item.crafting.Recipe;
import net.minecraft.world.item.enchantment.Enchantment;
import net.minecraft.world.level.storage.loot.LootTable;
import net.minecraft.world.level.storage.loot.functions.LootItemFunctions;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SelectiveBackportTest {
    private static PackLocationInfo info(String id) {
        return new PackLocationInfo(id, Component.literal(id), PackSource.DEFAULT, Optional.empty());
    }

    @Test
    void packagedOverlayResolvesAndDecodesOn26_2() throws Exception {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        BuiltInRegistries.REGISTRY.freeze();
        for (var registry : BuiltInRegistries.REGISTRY) {
            ((MappedRegistry<?>) registry).bindAllTagsToEmpty();
            registry.freeze();
        }
        // Resolve the two actual packaged layers. The presentation/catalog scanner and
        // recipes use these same ResourceManager lookups after pack filters are applied.
        try (var fs = FileSystems.newFileSystem(Path.of(System.getProperty("packagedJar")))) {
            var packs = fs.getPath("/resourcepacks");
            var overlay = packs.resolve("advancement_repairs");
            try (var resources = new MultiPackResourceManager(PackType.SERVER_DATA, List.of(
                    new VanillaPackResourcesBuilder().pushJarResources().exposeNamespace("minecraft").build(info("vanilla")),
                    new PathPackResources(info(MatchaFlavouredData.BUILTIN_PACK_ID.toString()), packs.resolve("matcha_flavoured_1_12_5")),
                    new PathPackResources(info(MatchaFlavouredData.ADVANCEMENT_REPAIRS.toString()), overlay)))) {
                var legacy = Identifier.parse("matcha:recipe/crafting/ramen.json");
                assertTrue(resources.getResource(legacy).isEmpty());
                assertFalse(resources.listResources("recipe", legacy::equals).containsKey(legacy));
                for (String id : List.of("matcha:recipe/food/crafting/uncooked_ramen.json",
                        "matcha:recipe/food/oven/ramen.json", "matcha:recipe/crafting/bucket_from_iron.json",
                        "matcha:recipe/crafting/bucket_from_steel.json")) {
                    assertTrue(resources.getResource(Identifier.parse(id)).isPresent(), id);
                }
                var statics = RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY);
                TagLoader.loadTagsForExistingRegistries(resources, statics).forEach(Registry.PendingTags::apply);
                var dynamic = RegistryDataLoader.load(resources, statics.listRegistries().toList(),
                        DynamicRegistries.getWorldRegistries(), Runnable::run).join();
                var registries = new RegistryAccess.ImmutableRegistryAccess(
                        Stream.concat(statics.registries(), dynamic.registries())).freeze();
                var ops = registries.createSerializationContext(JsonOps.INSTANCE);
                var commands = new Commands(Commands.CommandSelection.ALL, Commands.createValidationContext(registries));
                var source = Commands.createCompilationContext(PermissionSet.ALL_PERMISSIONS);
                Map<String, Codec<?>> codecs = Map.of("recipe", Recipe.CODEC, "advancement", Advancement.CODEC,
                        "loot_table", LootTable.DIRECT_CODEC, "item_modifier", LootItemFunctions.ROOT_CODEC,
                        "enchantment", Enchantment.DIRECT_CODEC);
                var data = overlay.resolve("data");
                try (var files = Files.walk(data)) {
                    for (var file : files.filter(Files::isRegularFile).toList()) {
                        var path = data.relativize(file);
                        String kind = path.getName(1).toString();
                        var id = Identifier.fromNamespaceAndPath(path.getName(0).toString(),
                                path.subpath(1, path.getNameCount()).toString());
                        var resource = resources.getResource(id).orElseThrow();
                        assertEquals(MatchaFlavouredData.ADVANCEMENT_REPAIRS.toString(), resource.sourcePackId(), id.toString());
                        if (codecs.containsKey(kind)) {
                            try (var reader = resource.openAsReader()) {
                                codecs.get(kind).parse(ops, JsonParser.parseReader(reader)).getOrThrow(
                                        error -> new IllegalArgumentException(id + " " + error));
                            }
                        } else if (kind.equals("function")) {
                            CommandFunction.fromLines(id, commands.getDispatcher(), source, Files.readAllLines(file));
                        }
                    }
                }
                // Bootstrapping the target class also verifies the cancellable mixin's local capture.
                assertNotNull(net.minecraft.world.level.block.Blocks.WITHER_SKELETON_SKULL);
            }
        }
    }
}
