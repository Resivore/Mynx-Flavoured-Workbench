package dev.resivore.matchaheart.client;

import dev.resivore.matchaheart.MatchaHeartDeathCompat;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.item.v1.ItemTooltipCallback;
import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;

/** Display-only guidance keeps saved components and exact trade identities intact. */
public final class HeartTooltips implements ClientModInitializer {
    @Override
    public void onInitializeClient() {
        ItemTooltipCallback.EVENT.register((stack, context, type, lines) -> {
            if (MatchaHeartDeathCompat.isCrystalHeart(stack)) {
                lines.add(Component.translatable("tooltip.matcha_heart_death_compat.crystal_resource")
                        .withStyle(ChatFormatting.GRAY));
            } else if (MatchaHeartDeathCompat.isReinforcedHeart(stack)) {
                lines.add(Component.translatable("tooltip.matcha_heart_death_compat.reinforced_progression")
                        .withStyle(ChatFormatting.GRAY));
            }
        });
    }
}
