package dev.resivore.matchaflavoureddata;

import java.util.List;
import net.fabricmc.fabric.api.gametest.v1.GameTest;
import net.minecraft.core.BlockPos;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.Registries;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Difficulty;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityTypes;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.ai.behavior.HarvestFarmland;
import net.minecraft.world.entity.boss.wither.WitherBoss;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.monster.zombie.Husk;
import net.minecraft.world.entity.npc.villager.Villager;
import net.minecraft.world.entity.npc.villager.VillagerProfession;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ItemStackTemplate;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.component.UseRemainder;
import net.minecraft.world.item.crafting.display.SlotDisplayContext;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.CropBlock;
import net.minecraft.world.level.block.WitherSkullBlock;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.level.storage.loot.LootParams;
import net.minecraft.world.level.storage.loot.parameters.LootContextParams;
import net.minecraft.world.level.storage.loot.parameters.LootContextParamSets;

public class BackportGameTests {
    private static List<ItemEntity> drops(ServerLevel level, BlockPos pos, Item item) {
        return level.getEntitiesOfClass(ItemEntity.class, new AABB(pos).inflate(0.5),
                entity -> entity.getItem().is(item));
    }

    @GameTest
    public void twoInvalidSummonsRefundEachPatternOnce(GameTestHelper helper) {
        var level = helper.getLevel();
        level.getServer().setDifficulty(Difficulty.NORMAL, true);
        var first = helper.absolutePos(new BlockPos(1, 1, 1));
        var second = first.offset(4, 0, 0);
        var valid = new BlockPos(first.getX() + 8, Math.max(100, first.getY() + 10), first.getZ());
        for (var pos : List.of(first, valid, second)) {
            if (!pos.equals(valid)) level.setBlockAndUpdate(pos.above(4), Blocks.STONE.defaultBlockState());
            level.setBlockAndUpdate(pos, Blocks.SOUL_SAND.defaultBlockState());
            for (int x = -1; x <= 1; x++) {
                level.setBlockAndUpdate(pos.offset(x, 1, 0), Blocks.SOUL_SAND.defaultBlockState());
                level.setBlockAndUpdate(pos.offset(x, 2, 0), Blocks.WITHER_SKELETON_SKULL.defaultBlockState());
            }
            WitherSkullBlock.checkSpawn(level, pos.above(2));
            WitherSkullBlock.checkSpawn(level, pos.above(2));
        }
        for (var pos : List.of(first, second)) {
            var refund = drops(level, pos, Items.WITHER_SKELETON_SKULL);
            helper.assertTrue(refund.size() == 1 && refund.getFirst().getItem().getCount() == 3,
                    "Each pattern must refund one three-skull stack at its own base");
            helper.assertTrue(drops(level, pos, Items.NETHER_STAR).isEmpty(), "Invalid pattern produced a star");
        }
        helper.assertTrue(level.getEntitiesOfClass(WitherBoss.class, AABB.encapsulatingFullBlocks(first, second).inflate(3)).isEmpty(),
                "Invalid boss entered the world");
        var bosses = level.getEntitiesOfClass(WitherBoss.class, new AABB(valid).inflate(3));
        helper.assertTrue(bosses.size() == 1 && drops(level, valid, Items.WITHER_SKELETON_SKULL).isEmpty(),
                "A valid simultaneous summon must survive without a refund");
        bosses.getFirst().discard();
        helper.succeed();
    }

    @GameTest
    public void twoMarkersCannotOverwriteOrDuplicateRefunds(GameTestHelper helper) {
        var level = helper.getLevel();
        var relative = new BlockPos(1, 2, 1);
        var pos = helper.absolutePos(relative);
        level.setBlockAndUpdate(pos, Blocks.STONE.defaultBlockState());
        var first = helper.spawn(EntityTypes.ARMOR_STAND, relative);
        var second = helper.spawn(EntityTypes.ARMOR_STAND, relative);
        for (var marker : List.of(first, second)) {
            marker.addTag("WardingStone");
            runFunction(level, marker, "mechanics/warding_stone/tick");
        }
        helper.assertTrue(first.isRemoved() && second.isRemoved(), "A refunded marker survived");
        helper.assertTrue(level.getBlockState(pos).is(Blocks.STONE), "Occupied block was overwritten");
        var refunds = drops(level, pos, Items.CHICKEN_SPAWN_EGG);
        helper.assertTrue(refunds.stream().mapToInt(e -> e.getItem().getCount()).sum() == 2, "Invalid refund count");
        helper.assertTrue(drops(level, pos, Items.BLAZE_POWDER).isEmpty(), "Invalid marker generated a break refund");
        level.setBlockAndUpdate(pos, Blocks.AIR.defaultBlockState());
        var valid = helper.spawn(EntityTypes.ARMOR_STAND, relative);
        valid.addTag("WardingStone");
        runFunction(level, valid, "mechanics/warding_stone/tick");
        runFunction(level, valid, "mechanics/warding_stone/tick");
        helper.assertTrue(level.getBlockState(pos).is(Blocks.LODESTONE) && valid.entityTags().contains("WardingStoneSetup"),
                "Valid placement or repeated tick failed");
        helper.succeed();
    }

    private static void runFunction(ServerLevel level, Entity entity, String function) {
        var server = level.getServer();
        var source = server.createCommandSourceStack().withLevel(level).withEntity(entity).withPosition(entity.position());
        server.getCommands().performPrefixedCommand(source, "function matcha:" + function);
    }

    @GameTest
    public void farmerCanUseSeedsFromTomatoHarvest(GameTestHelper helper) throws ReflectiveOperationException {
        var level = helper.getLevel();
        var relative = new BlockPos(1, 2, 1);
        var pos = helper.absolutePos(relative);
        var farmer = helper.spawn(EntityTypes.VILLAGER, relative);
        farmer.setVillagerData(farmer.getVillagerData().withProfession(level.registryAccess(), VillagerProfession.FARMER));
        level.setBlockAndUpdate(pos.below(), Blocks.FARMLAND.defaultBlockState());
        level.setBlockAndUpdate(pos, Blocks.AIR.defaultBlockState());
        var mature = ((CropBlock) Blocks.BEETROOTS).getStateForAge(3);
        boolean tomato = false;
        boolean seeds = false;
        for (int i = 0; i < 128 && !(tomato && seeds); i++) {
            for (var stack : Block.getDrops(mature, level, pos, null, farmer, ItemStack.EMPTY)) {
                helper.assertTrue(stack.getCount() == 2, "Unexpected villager crop quantity");
                if (stack.is(Items.BEETROOT)) tomato = true;
                if (stack.is(Items.BEETROOT_SEEDS) && !seeds) {
                    helper.assertTrue(farmer.wantsToPickUp(level, stack), "Farmer refuses crop seeds");
                    var drop = new ItemEntity(level, farmer.getX(), farmer.getY(), farmer.getZ(), stack);
                    level.addFreshEntity(drop);
                    var pickup = Villager.class.getDeclaredMethod("pickUpItem", ServerLevel.class, ItemEntity.class);
                    pickup.setAccessible(true);
                    pickup.invoke(farmer, level, drop);
                    helper.assertTrue(drop.isRemoved() && farmer.getInventory().countItem(Items.BEETROOT_SEEDS) == 2,
                            "Farmer failed to retain the two harvested seeds");
                    seeds = true;
                }
            }
        }
        helper.assertTrue(tomato && seeds, "Both mature villager outcomes must be reachable");
        var work = new HarvestFarmland();
        // Supply the secondary job-site memory normally populated by the villager sensor.
        farmer.getBrain().setMemory(net.minecraft.world.entity.ai.memory.MemoryModuleType.SECONDARY_JOB_SITE,
                List.of(net.minecraft.core.GlobalPos.of(level.dimension(), pos.below())));
        long now = level.getGameTime() + 100;
        helper.assertTrue(work.tryStart(level, farmer, now), "Vanilla farmer did not start planting");
        work.tickOrStop(level, farmer, now + 1);
        helper.assertTrue(level.getBlockState(pos).is(Blocks.BEETROOTS)
                && farmer.getInventory().countItem(Items.BEETROOT_SEEDS) == 1, "Farmer did not plant one seed");
        helper.succeed();
    }

    @GameTest
    public void bothSpawnModesRespectTheBanAndExistingHusks(GameTestHelper helper) {
        var level = helper.getLevel();
        var relative = new BlockPos(2, 2, 2);
        var pos = helper.absolutePos(relative);
        for (var block : BlockPos.betweenClosed(pos.offset(-2, 3, -2), pos.offset(2, 3, 2))) {
            level.setBlockAndUpdate(block, Blocks.STONE.defaultBlockState());
        }
        helper.runAfterDelay(15, () -> checkSpawnModes(helper, relative, pos));
    }

    private static void checkSpawnModes(GameTestHelper helper, BlockPos relative, BlockPos pos) {
        var level = helper.getLevel();
        helper.assertTrue(!level.canSeeSky(pos), "Roof must be visible to the light engine before checking spawns");
        for (String mode : List.of("check_mob_spawn", "safe_surface")) {
            String function = "mechanics/spawn_mechanic/" + mode;
            var source = helper.spawn(EntityTypes.ZOMBIE, relative);
            runFunction(level, source, function);
            var nearby = level.getEntitiesOfClass(Husk.class, new AABB(pos).inflate(4));
            helper.assertTrue(source.isAlive() && source.entityTags().contains("SpawnChecked") && nearby.size() == 1,
                    "Zombie in " + mode + " at " + source.blockPosition() + " tags " + source.entityTags()
                            + " alive " + source.isAlive() + " nearby husks " + nearby.size());
            var second = helper.spawn(EntityTypes.ZOMBIE, relative);
            runFunction(level, second, function);
            helper.assertTrue(level.getEntitiesOfClass(Husk.class, new AABB(pos).inflate(4)).size() == 1,
                    "A nearby husk must suppress a second summon");
            nearby.getFirst().discard();
            runFunction(level, source, function);
            helper.assertTrue(level.getEntitiesOfClass(Husk.class, new AABB(pos).inflate(4)).isEmpty(),
                    "A checked zombie must not resummon");
            source.discard();
            second.discard();
        }
        var exposed = helper.spawn(EntityTypes.ZOMBIE, relative);
        exposed.snapTo(exposed.getX(), 100, exposed.getZ());
        runFunction(level, exposed, "mechanics/spawn_mechanic/safe_surface");
        helper.assertTrue(!exposed.isAlive() && level.getEntitiesOfClass(Husk.class, new AABB(pos).inflate(4)).isEmpty(),
                "Safe surface must ban an exposed zombie before it can summon");
        helper.succeed();
    }

    @GameTest
    public void foodRecipesLootAndHandUpdatesAgree(GameTestHelper helper) {
        var level = helper.getLevel();
        var holder = helper.spawn(EntityTypes.ARMOR_STAND, 1, 2, 1);
        var source = level.getServer().createCommandSourceStack().withLevel(level).withEntity(holder)
                .withPosition(holder.position());
        var params = new LootParams.Builder(level).withParameter(LootContextParams.ORIGIN, holder.position())
                .create(LootContextParamSets.CHEST);
        for (var name : List.of("ice_cream", "milk_bottle", "pickled_potatoes")) {
            var key = ResourceKey.create(Registries.RECIPE, Identifier.parse("matcha:food/crafting/" + name));
            var recipe = level.recipeAccess().byKey(key).orElseThrow().value();
            var crafted = recipe.display().getFirst().result().resolveForFirstStack(SlotDisplayContext.fromLevel(level));
            var lootKey = ResourceKey.create(Registries.LOOT_TABLE, Identifier.parse("matcha:food/matcha/" + name));
            var loot = level.getServer().reloadableRegistries().getLootTable(lootKey).getRandomItems(params);
            helper.assertTrue(loot.size() == 1 && ItemStack.isSameItemSameComponents(crafted, loot.getFirst()),
                    name + " loot differs from crafting");
            var old = new ItemStack(crafted.getItem(), 2);
            if (name.equals("ice_cream")) old.set(DataComponents.USE_REMAINDER, new UseRemainder(new ItemStackTemplate(Items.BOWL)));
            holder.setItemSlot(EquipmentSlot.MAINHAND, old);
            level.getServer().getCommands().performPrefixedCommand(source,
                    "item modify entity @s weapon.mainhand matcha_item:modify/" + name);
            var updated = holder.getMainHandItem();
            helper.assertTrue(updated.getCount() == 2 && ItemStack.isSameItemSameComponents(crafted, updated),
                    name + " hand update differs from crafting");
        }
        helper.succeed();
    }

    @GameTest
    public void wolfAcceptsCarriersAndHealsOnFeeding(GameTestHelper helper) {
        var wolf = helper.spawn(EntityTypes.WOLF, 1, 2, 1);
        var player = helper.makeMockPlayer(GameType.SURVIVAL);
        wolf.setTame(true, true);
        for (var food : List.of(Items.APPLE, Items.FERMENTED_SPIDER_EYE, Items.BAKED_POTATO, Items.MAGMA_CREAM,
                Items.BREEZE_ROD, Items.GOLDEN_CARROT, Items.CARROT, Items.SWEET_BERRIES, Items.BEEF)) {
            var stack = new ItemStack(food, 2);
            helper.assertTrue(wolf.isFood(stack), "Missing wolf food " + food);
            wolf.setHealth(5);
            player.setItemInHand(InteractionHand.MAIN_HAND, stack);
            wolf.mobInteract(player, InteractionHand.MAIN_HAND);
            helper.assertTrue(stack.getCount() == 1 && wolf.getHealth() > 5, "Feeding failed for " + food);
        }
        helper.succeed();
    }
}
