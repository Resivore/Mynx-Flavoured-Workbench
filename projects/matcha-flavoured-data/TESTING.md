# Matcha 1.12.5 selective backports on Fabric 26.2

Matcha Flavoured Data C4 implements all 30 approved decisions in the required repair pack and the skull-pattern summon hook. Mynx Ribbits C30 recognizes the revised ice cream sold by Chefs. Use these two artifacts together. The publisher pack contains 6,050 original data files and three root files. Every member matches the verified 1.12.5 ZIP byte for byte.

| Release | Finalized file | SHA-256 |
|---|---|---|
| Data C4 | `matcha-flavoured-data-0.3.0-canary4.jar` | `91f13b3f0a2d965b12ee7136d05c7800842398701ed7605784cc6fea528256b2` |
| Mynx Ribbits C30, private | `ribbits-private-reconstruction-4.1.6+26.2-matcha-backports-canary30.jar` | `8a62733e82c4e5453cd5072c83ae0d4c888deb3358d877241ea79b27bfe3814d` |

Implementation checkpoint `38c6490f2599e8d66f661f61d2c424a07270e29a`. Both projects are ACTIVE. Owner-directed gameplay, two-client presentation, and existing-world upgrade verification are pending.

## Acceptance matrix

Every row is implemented. “Pass” records packaged checks, inspection of 26.2 behavior, or the named automated fixture. The expected result in each row also serves as a manual test.

| Decision | Automated or static status | Expected result |
|---|---|---|
| DYE-BROWN | Pass, recipe and advancement | Orange plus black yields two brown. Either ingredient reveals it. Cocoa still works. |
| DYE-GREEN | Pass, recipe and advancement | Yellow plus blue yields two green. Either ingredient reveals it. Cactus processing still works. |
| SCAFFOLD-STICK | Pass, recipe and advancement | Six sticks in the outside columns, string at top center, yield four scaffolding. String reveals it. |
| SCAFFOLD-BAMBOO | Pass, recipe | The same bamboo grid yields eight scaffolding. |
| BUCKET-COPPER | Pass, three recipes and rewards | Three copper ingots in a V yield one ordinary bucket. Copper reveals it. Iron still yields one and steel yields four. |
| SADDLE-COPPER | Pass, recipe and vanilla leather unlock | The original saddle grid accepts three Sturdy Leather and one copper ingot. |
| PODZOL | Pass, recipe and advancement | A checkerboard of two dirt and two leaf litter yields two podzol. Leaf litter reveals it. Rooted Dirt QoL keeps its hanging-root route. |
| KILN-DEEPSLATE | Pass, smoker codec and advancement | One deepslate yields one polished deepslate in 200 ticks with 0.1 XP. Cobbled deepslate reveals it. Crafting and stonecutting remain available. |
| DEEPSLATE-GATE | Pass, recipe and advancement | Four flint corners, four clay-ball edges and one cobbled-deepslate center yield four. The original flint unlock and recipe ID work. |
| SMITH-SILVER | Pass, complete result comparison | Nazar, Iron Sword and Silver Bullion in template, base and addition slots produce the original Silver Sword. The template-free Warding Sword still works. |
| SMITH-SHIELD | Pass, complete result comparison | Nazar, Shield and Silver Bullion produce the original Warding Shield. Check a banner-bearing base in the smithing UI. |
| RAMEN-LEGACY | Pass, resource lookup, listing and JEI suite | The exact legacy crafting ID is filtered. Uncooked ramen and oven ramen are discoverable. Check a saved rabbit-stew-carrier ramen with the existing client pack. |
| STRAW-BOOK | Pass, merged reward and returning-player function | The repaired short grass, tall grass or straw advancement also reveals wheat from tall dry grass. |
| RED-MUSHROOM-BOOK | Pass, reward and model predicate | Ordinary red mushroom reveals both pickled red mushrooms and stroganoff. The cooked-item alternative recognizes the namespaced model. |
| BLESS-ADV | Pass, 23 original IDs and saved-criterion mapping | Any one of 23 blessing recipes earns first blessing. The Hell-bound Book grants the same 23. All-blessings retains its individual criteria and book requirement. |
| WARD-PLACE | Pass, placement fixture and complete refund patch | Air, water, snow, leaf litter, short/tall grass, short/tall dry grass and sculk vein accept placement. An occupied cell survives. Each invalid marker refunds one crafted-equivalent stone and disappears. Dungeon restrictions take precedence. |
| GHAST-WARD | Pass, both additive entity tags | Gear and placed stones affect a ghast. Existing targets still qualify. |
| TRAIL-WEAR | Pass, whole enchantment comparison and 26.2 bytecode | Path movement keeps its speed effects and consumes zero durability. The movement damage amount of 0.25 truncates to integer zero. |
| SOUL-WEAR | Pass, whole enchantment comparison and 26.2 bytecode | Soul Speed keeps its bonus and eligible surfaces. Its movement damage also truncates to zero. Ordinary equipment damage still applies. |
| WOLF-FOOD | Pass, acceptance and healing fixture | All eight additions pass the tag check. Feeding an injured tame wolf consumes one and heals it. Beef remains eligible. |
| ICE-REMAINDER | Pass, recipe, loot, hand update, manual updater and Chef contract | Consuming newly crafted, looted or newly offered ice cream yields no bowl. |
| MILK-DRINK | Pass, recipe, loot and hand update | Drinking a milk bottle takes 0.8 seconds, clears effects and returns one glass bottle. |
| PICKLED-HEAL | Pass, recipe, loot, hand update and manual updater | Pickled potatoes show four heart glyphs and apply Regeneration III for 96 ticks. |
| GHAST-LOOT | Pass, complete pool comparison | Ordinary tears and gunpowder require a player kill and retain their original counts and Looting functions. Tears disc still has its separate player/fireball conditions. |
| HUSK-DAMAGE | Pass, difficulty functions and command compilation | Newly processed normal husks have base attack damage 6, hard husks 10. Compare their other attributes and Hunger against the baseline. |
| HUSK-SPAWN | Pass, both spawn-mode fixtures and rider function | An eligible Overworld zombie survives and summons one additional husk only when none is within 70 blocks. Another zombie sees the first husk. A checked zombie cannot summon again. Safe-surface bans run first. |
| WITHER-REFUND | Pass, simultaneous skull-pattern fixture | Two invalid patterns each refund exactly three skulls at their own base. A valid summon between them survives. Invalid bosses never enter the world or trigger summon/death rewards. Only players within 100 blocks in that dimension receive the message. |
| SLEEP-TEXT | Pass, command compilation and score comparison | A sleeping player sees the localized vanilla counter with the current sleeping and Overworld player scores. |
| TOMATO | Pass, crop loot, farmer pickup and replant fixture | A mature farmer harvest can roll two Matcha tomatoes or two usable beetroot seeds. The farmer can pick up both seeds, plant one and retain one. An immature villager harvest has the seed entry. Player drops follow the original branch. |
| ABBEY-JIGSAWS | Pass, decoded NBT and exact decompressed comparison | Ten pool fields across six derived templates point to existing pools. Every other decompressed byte matches the corresponding 1.12.5 template. |

## Existing worlds and compatibility decisions

- One hidden, one-time player advancement grants only the newly added rewards for previously completed copper, cobbled-deepslate, dry-grass/straw and red-mushroom advancements. It also uses saved all-blessings criterion evidence to grant first blessing where needed. Existing first-blessing completion prevents a second payout. New material advancements use ordinary inventory discovery.
- The six added baseline alternatives are `density_knockback_punch`, `lunge_breach`, `lure_luck_of_the_sea`, `piercing_impaling`, `power_multishot` and `swift_sneak_soul_speed`. Their existing result models correspond to upstream Talos, Ares, Glaucus, Apollo, Artemis and Cronus respectively.
- All three foods retain baseline item version 1. Existing version-1 stacks keep their saved components on login and when held. A matching older stack in either hand can update on inventory change. The modifier now writes the canonical version. A player who deliberately invokes the existing held-item trigger can also refresh supported ice cream or pickled potatoes. That trigger has no milk-bottle producer. Counts and ordinary storage persist. Old and new patches can form separate stacks. Already serialized Chef offers retain their saved output until the normal merchant lifecycle creates another offer.
- The wolf tag works by carrier. A baked apple uses fermented spider eye, sweet berry mash uses magma cream, and baked pumpkin uses breeze rod. Ordinary or externally supplied variants of these three carriers also qualify. Apple, baked potato, golden carrot, carrot and sweet berries use their own IDs.
- Upstream uses 70 blocks in the ordinary zombie check and 45 in safe-surface mode. Both 26.2 paths use the approved 70. The upstream non-desert rider command moves the forbidden **rider** with the nearest camel as its position source. Existing rider replacement and the surface ban remain in force. Difficulty changes apply when a mob is processed. Previously processed husks can keep their saved attributes.
- Validation of a skull-pattern summon runs after pattern consumption and positioning, before any summon criterion or entity insertion. The predicate comes from the active 1.12.5 data. This removes the race between simultaneous summons and avoids the old global star-cleanup selector. Persisted old cleanup callbacks safely finish without removing other entities or items.
- Warding and wear changes apply to existing enchantments and stones. Existing Abbey blocks keep their saved layout. The Abbey edits affect future template placement. Village Restoration retains its own higher-priority village definitions. Flora Trades owns offers and Work Routines leaves farming to vanilla. Neither requires a new artifact.
- The complete JEI integration suite passed. Its scanner reads the filtered effective recipe list. The legacy ramen presentation assets, food producers for the supported ramen route, and saved-item readers remain available. Mynx Time Compatibility retains its celestial timing logic.

## Focused manual verification

Use an owner-directed disposable world and a copy of an existing world with the exact two releases above and the normal Workbench mods. Record the hashes, pack order, two client languages and observed results.

1. Reload twice and reconnect. Compare a fresh player with a returning player who completed the material advancements and one of the six blessing criteria. Verify book entries, first-blessing payout and existing progress across the second login.
2. Craft the rows above with recipe-book discovery enabled. Compare the three bucket recipes, two scaffolding outputs, both swords and a banner-bearing shield. In JEI check uses for uncooked ramen and recipes for oven ramen. Inspect an old ramen stack, both saved and fresh food stacks, and a fresh Chef ice-cream offer.
3. Use two players on the same Warding Stone cell, an occupied slab, each permitted block and a dungeon. Count refunds and markers. Test a ghast against gear and stone. Record boot damage before and after extended path/soul travel and an ordinary hit.
4. With an injured tame wolf, check acceptance and health gain separately for all eight foods. Compare food effects, consume time, containers and displayed hearts across crafting, loot and both hands. Use a farmer with inventory space and mob griefing enabled. Observe mature crop drops, seed pickup and a subsequent replant. Recheck an existing villager's offers and prices.
5. Compare player, non-player and reflected-fireball ghast kills. Inspect fresh normal and hard husks. Exercise desert and non-desert camel riders, both surface modes, two nearby zombies and the 70-block boundary. Summon one valid and two invalid Withers in the same tick. Count skulls at each site, check the nearby and distant clients' messages and confirm existing stars and Heart/Death progression.
6. Put one of two players to bed with different client languages. Check the counter, wake threshold and elapsed celestial time. Generate a fresh Abbey, inspect the six affected room types and revisit an already generated Abbey and a restored vanilla village.

## Reproducing the automated evidence

Run the Data Gradle `build` on Java 25. It runs the packaged resource tests and isolated Fabric GameTests. Run `python -B projects/matcha-flavoured-data/verify_backports.py` at the repository root to inspect the retained JAR, seven downstream resource layers, and the decoded Abbey change at each block coordinate. The verifier accepts `--minecraft-jar` for an alternate path to the 26.2 registry data. The [Ribbits procedure](../ribbits-26.2/TESTING.md) covers its private build and archive checks. The [previous Data checklist](https://github.com/Resivore/Mynx-Flavoured-Workbench/blob/b85e651150caecc10a82a3e7c3924c19ee0c5c12/projects/matcha-flavoured-data/TESTING.md) covers broader coordinated-mod regressions.

Klei's six publisher datapacks were verified against their Modrinth SHA-512 digests. The audited release series runs from the [1.12.5 baseline](https://modrinth.com/datapack/matcha-flavoured/version/cwZ158UI) to the [1.12.10 reference](https://modrinth.com/datapack/matcha-flavoured/version/hOTmOyW0).
