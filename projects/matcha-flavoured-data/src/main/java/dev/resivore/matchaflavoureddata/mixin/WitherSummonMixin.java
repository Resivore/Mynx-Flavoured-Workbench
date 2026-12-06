package dev.resivore.matchaflavoureddata.mixin;

import com.llamalad7.mixinextras.sugar.Local;
import java.util.Optional;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.DustColorTransitionOptions;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.entity.boss.wither.WitherBoss;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.CarvedPumpkinBlock;
import net.minecraft.world.level.block.WitherSkullBlock;
import net.minecraft.world.level.block.entity.SkullBlockEntity;
import net.minecraft.world.level.block.state.pattern.BlockPattern;
import net.minecraft.world.level.storage.loot.LootContext;
import net.minecraft.world.level.storage.loot.LootParams;
import net.minecraft.world.level.storage.loot.parameters.LootContextParamSets;
import net.minecraft.world.level.storage.loot.parameters.LootContextParams;
import net.minecraft.world.level.storage.loot.predicates.LootItemCondition;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(WitherSkullBlock.class)
abstract class WitherSummonMixin {
    @Unique
    private static final ResourceKey<LootItemCondition> INVALID_SPAWN =
            ResourceKey.create(Registries.PREDICATE, Identifier.parse("matcha:wither/invalid_wither_spawn"));

    // Vanilla has consumed this pattern and positioned this boss. Neither the summon
    // advancement nor entity insertion has happened yet, even for dispenser summons.
    @Inject(method = "checkSpawn(Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/block/entity/SkullBlockEntity;)V",
            at = @At(value = "INVOKE", target = "Lnet/minecraft/world/entity/boss/wither/WitherBoss;makeInvulnerable()V"),
            cancellable = true)
    private static void matchaData$validateSummon(Level level, BlockPos skullPos, SkullBlockEntity skull,
            CallbackInfo callback, @Local WitherBoss boss, @Local BlockPattern.BlockPatternMatch pattern) {
        ServerLevel server = (ServerLevel) level;
        var condition = server.getServer().reloadableRegistries().lookup().getOrThrow(INVALID_SPAWN).value();
        var params = new LootParams.Builder(server)
                .withParameter(LootContextParams.ORIGIN, boss.position())
                .withParameter(LootContextParams.THIS_ENTITY, boss)
                .create(LootContextParamSets.COMMAND);
        if (!condition.test(new LootContext.Builder(params).create(Optional.empty()))) return;

        server.addFreshEntity(new ItemEntity(server, boss.getX(), boss.getY(), boss.getZ(),
                new ItemStack(Items.WITHER_SKELETON_SKULL, 3)));
        server.sendParticles(new DustColorTransitionOptions(0xff0000, 0, 2.0f),
                boss.getX(), boss.getY(), boss.getZ(), 50, 1, 1, 1, 1);
        server.playSound(null, boss.getX(), boss.getY(), boss.getZ(), SoundEvents.WITHER_HURT, SoundSource.HOSTILE, 2, 1);
        var message = Component.translatable("error.kleispack.wither_spawn_invalid").withStyle(ChatFormatting.RED);
        for (var player : server.players()) {
            if (player.distanceToSqr(boss) <= 100 * 100) player.sendSystemMessage(message);
        }
        CarvedPumpkinBlock.updatePatternBlocks(level, pattern);
        callback.cancel();
    }
}
