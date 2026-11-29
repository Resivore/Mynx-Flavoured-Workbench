# Testing

## Matcha 1.12.5, Canary 13

`matcha-heart-death-compat-0.2.1-canary13.jar`

SHA-256 `afeb150377569d2f56fcc39cf624f3fb3d6aff6531241c0f74b2ff57a07427fb`

Source `034b14a2fbeb7652792b8d63f2c8a4c00becc377`

Finalized `2026-11-29T06:17:40.298294Z`

## Behavioral contract

New players start at ten hearts. Existing valid persisted maximum health stays unchanged. Death subtracts exactly one permanent heart down to five. Reinforced Crystal Hearts are the exclusive permanent-health progression item: deliberate main-hand right-click adds one heart from five through twenty-nine, consumes exactly one item and preserves the existing beacon sound/glow-particle feedback. Thirty hearts rejects use without consumption or success feedback. Offhand and inventory movement never apply health.

Ordinary Crystal Hearts are crafting/trading resources. Both current `matcha:heart_container` and legacy `minecraft:heart_container` models on `minecraft:poisonous_potato` remain recognized. They never grant or restore permanent health and never consume on right-click, inventory movement or lethal protection. Existing upstream function/advancement suppression and held-heart sanitization remain in effect. Display-only tooltips preserve saved item components and Ofuda trade predicates.

One semantic Crystal Heart in any crafting slot yields fourteen genuine Divine Fragments. Ordinary poisonous potatoes, Reinforced Hearts, wrong base items and unrelated custom models fail. Matcha's actual `divine_favour` recipe uses nine `minecraft:turtle_scute` fragments for one `minecraft:nether_star`; its `divine_fragment` output has rare rarity, glint override and `custom_data.version=1`. The effective Workbench Crystal Heart recipe remains five fragments plus one favour (`f f / fdf /  f `), so fourteen fragments is the correct dismantling amount. Matcha's raw upstream diamond/scute heart recipe is intentionally superseded by that unchanged effective recipe. Reinforced Hearts still cost nine Echo Shards and one Divine Favour through Resonant Favour, with no direct Crystal-to-Reinforced conversion.

## Static validation

Build with Java 25 and Gradle 9.5.1 from the repository root:

```text
gradle -p projects/matcha-heart-death-compat test build --offline --no-daemon
python tools/workbench.py validate-repository --root .
python tools/workbench.py validate-transitions --root . --base-ref <pre-task-main>
python -B tools/artifact_retention.py --root . projects/matcha-heart-death-compat
```

The project suite passes 56 tests with zero failures, errors or skips. Coverage includes the matrix below; actual item transactions for stacks of 1, 3 and 64; persisted attachment codec round trips and every valid death transition; unchanged Reinforced feedback; semantic matching in every 2x2/3x3 grid position; rejection of extra/wrong inputs; fresh outputs and empty crafting remainders; a repeated 64-heart crafting consumption simulation; genuine upstream fragment components/material equivalence; serialized recipe-holder round trips; JEI 30.18's real crafting extension; reload preservation of both recipes; all five Ofuda cost-component contracts; and the existing Echo Shard, loot, recipe and upstream-suppression contracts.

Repository Python contracts also pass (76 run, one platform-dependent skip). On this Windows host, run them with a writable temporary directory and without malformed inherited indexed `GIT_CONFIG_*` values in the test process. No global Git configuration change is required.

These are static/controlled checks. The repeated-crafting simulation does not constitute a live shift-click, server, reconnect or Minecraft runtime result.

## Owner-directed runtime checks — pending

Do not access or manipulate any Minecraft testing profile. Record later owner-supplied observations against the exact filename and SHA-256 above. Use a separately owner-directed disposable world for any manual procedure.

| Starting maximum health | Reinforced Heart | Ordinary Crystal Heart |
| --- | --- | --- |
| 5 hearts | 6 hearts | Unchanged |
| 9 hearts | 10 hearts | Unchanged |
| 10 hearts | 11 hearts | Unchanged |
| 20 hearts | 21 hearts | Unchanged |
| 29 hearts | 30 hearts | Unchanged |
| 30 hearts | Rejected; no consumption | Unchanged |

1. Confirm each successful main-hand Reinforced use consumes exactly one and emits the existing sound/glow burst once. At the cap, offhand use and ordinary Crystal use consume nothing and emit no success feedback. Check the new messages/tooltips and inventory-only movement for both saved models.
2. Record existing 5-, 9-, 10-, 20-, 29- and 30-heart players' maximum health and attachment before/after login, two reloads and reconnect. Death/respawn loses one heart down to five; no ordinary-heart path restores it. Confirm a fresh player starts at ten.
3. Try current, legacy, structure/loot and newly traded Crystal Hearts in either hand during lethal damage; none protects from death or is consumed as a totem. Use an ordinary Totem of Undying as a control. Check the Wither and existing progression milestones still grant their unrelated rewards without independent permanent-health changes.
4. Dismantle current and legacy hearts in every 2x2/3x3 position. Verify exactly fourteen genuine fragments per consumed heart for normal, repeated and shift-click crafting; test partial/full output inventory, mixed stacks and multiplayer inventories. Reject ordinary potatoes, Reinforced Hearts, unrelated models, wrong base items and extra occupied slots; no duplicates, loss or unexpected remainders.
5. Recraft Crystal Hearts using the unchanged five-fragment/one-favour pattern. Confirm Resonant Favour and Reinforced recipes retain their exact layouts/material costs, and no direct conversion recipe appears. Test all five Ofuda exchanges with current and normalized legacy hearts; no trade definitions or costs changed.
6. With JEI, discover dismantling by genuine Crystal Heart input and Divine Fragment output, verify both saved-model variants and the fourteen-count output, then check recipe transfer, reload/reconnect and a remote client. Ordinary potatoes and Reinforced Hearts must not satisfy dismantling. Confirm original Crystal Heart and Reinforced recipes remain discoverable.
7. Keep the existing Echo Shard/Ancient City odds, fishing/trial reward pools, Silk Touch Sculk block drops, unrelated advancement rewards and villager-trade regression controls. No new survival permanent-health path may bypass the nine-Echo-Shard Reinforced cost.

Lifecycle remains ACTIVE; runtime results and acceptance are separate owner decisions.
