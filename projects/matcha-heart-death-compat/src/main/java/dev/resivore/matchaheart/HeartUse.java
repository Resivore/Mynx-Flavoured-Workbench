package dev.resivore.matchaheart;

import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.ItemStack;

/** Item transaction invoked only after the server-player guard. */
final class HeartUse {
    private HeartUse() {}

    static int apply(ItemStack stack, InteractionHand hand, int before) {
        if (hand != InteractionHand.MAIN_HAND || stack.isEmpty()
                || !MatchaHeartDeathCompat.isReinforcedHeart(stack)) return before;
        int after = HeartRules.afterReinforced(before);
        if (after != before) stack.shrink(1);
        return after;
    }
}
