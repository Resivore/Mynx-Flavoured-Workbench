# Foundation v14 asset compatibility evidence

Foundation v14 (Canary 10) restores 319 previously failing item-model identities while preserving every v13 asset payload. This is static resolution evidence, not a successful Minecraft runtime observation. The complete corrected-identity list, per-file repair provenance, input hashes, model reuse decisions, remaining references and exact archive diff are in [v14-assets.json](v14-assets.json).

## Newly reported failures

The owner clarified on 2026-11-28 that Copper Shears were **crafted after updating to Matcha 1.12.5**, and Beacon Kindling was **seen with a missing texture in JEI, not acquired**. They must not be classified as historical saved-stack failures. No exact item components, enabled resource-pack list or client load errors were supplied. These observations therefore establish the symptoms and contexts, not the failing resource identity or an exact Foundation release binding.

The current effective crafting recipe and equipment loot table emit `matcha:copper_shears`. Both item-updater routes also assign that identity. The current Beacon Kindling crafting recipe and both updater routes use `matcha:beacon_kindling`; its tutorial display uses the same identity. Effective recipes, trades, loot, functions, structure NBT and compatibility overlays contain no current reference to `minecraft:copper_shears` or `minecraft:beacon_kindling`. No direct current trade output with either legacy identity was found. The current data provider's embedded publisher files equal the official 1.12.5 distribution byte for byte.

JEI's `MatchaDataScanner.collectEffectiveRecipeOutputs` reads effective recipes and resolved recipe displays; `MatchaExactCatalog.normalize` copies a stack with count one without changing its components. Catalog transport uses `ItemStack.STREAM_CODEC`. JEI's visible slots receive those stacks, and its exact ingredient renderer delegates to the vanilla item renderer. Enderscape's `MatchaVoidCampfireRecipe.matchaKindlingDisplayStack` loads the packaged `enderscape_integration/beacon_kindling.json` fixture, whose model is also `matcha:beacon_kindling`. Beacon Compat consumes that marker identity rather than manufacturing a replacement item model. No mod-side namespace defect was established in these paths.

Both canonical resource chains already resolve under native 26.2 assets, retained mod assets, `MF_RP_1_12_3_26_2.zip`, then Foundation v13. v14 preserves their current definition/model/texture payloads. All four Copper Shears textures are present; selectors choose the original, exposed, weathered and oxidized models at damage 0–60, 61–120, 121–180 and 181–999, with the original model as final fallback. Both Beacon Kindling namespaces now share the same canonical model. The reported crafted-shears and JEI failures remain an **unresolved runtime discrepancy**, not an established consequence of the missing legacy definitions. A resource-pack-only bridge cannot honestly be claimed to fix those observations without further owner evidence.

## Coverage

| Scope | Failed with v13 | Failed with v14 |
| --- | ---: | ---: |
| Audited 1.12 stack identities | 268 | 0 |
| Additional audited 1.12.1 stack identities | 16 | 0 |
| Historical advancement icons | 5 | 0 |
| Dormant current client definitions | 14 | 6 |
| Additional dormant historical definitions found by enumerating the archives | 31 | 9 |
| Old orphan fishing references | 2 | 2 |
| Predicate-only Crystal Heart names | 2 | 2 |
| **All failed roots** | **338** | **19** |

The original audited scope remains directly comparable: 846 roots, 307 failures before and 10 after. Including every actual item definition from both historical resource distributions expands coverage to 879 roots, 338 failures before and 19 after. The data-derived catalog still contains 816 roots; all 395 official client item definitions and every Foundation item definition are included. Existing passing roots have no regression. The 22 additional corrected dormant historical identities are explicitly listed in the JSON report.

Historical selector trees, damage bounds, equipment-state conditions, animation selectors, tints and other non-reference fields are preserved structurally. Equivalent geometry, display and texture payloads reuse current canonical models. Current and historical armor icons share Foundation's existing v13 helmet treatments. Bronze Sword and Brachio Chicken Nugget retain distinct original artwork. Other dormant historical artwork is restored from actual source bytes. Three historical music-disc definitions with missing old-namespace sprites route to the official same-name current models. Dandelion Classic and Char reuse existing `matcha:unused/` PNGs through two explicit atlas entries; no artwork is invented.

The archive adds **344 files: 330 JSON and 14 PNG**. The 14 PNGs are exact historical source bytes, unique among themselves, and absent by hash from the native/client/v13 inputs. **8,130 v13 file payloads are unchanged**, no files are deleted, and the only modified member is `pack.mcmeta` (description becomes Foundation v14). The builder additionally checks the complete ZIP member set, including directory entries. The JSON report lists both hashes for the changed member and every added member's exact SHA-256. A second build produced identical archive bytes.

## Unresolved references and separate data issue

Six dormant current definitions lack recoverable intended artwork: `matcha:buttered_apple`, `matcha:deep_dark`, `matcha:raw_curry`, `matcha:raw_green_curry`, `matcha:raw_paneer_makhani`, and `matcha:raw_ramen`. The five corresponding historical `minecraft:` definitions (all except Deep Dark) also lack artwork. Four further dormant historical definitions remain unsupported: `minecraft:lyre`, `minecraft:titanium_dolabra`, `minecraft:titanium_mattock`, and `minecraft:titanium_reinforced_bow`. The two titanium tool models are absent; Lyre and the reinforced bow's intended sprites are absent. These resources were sought in the pinned 1.12, 1.12.1, 1.12.2 pre-release and 1.12.3 client distributions. No arbitrary substitute was supplied.

`minecraft:blind_cave_fish` and `minecraft:blind_minnow` remain old orphan fishing references without authoritative artwork. `minecraft:crystal_heart` and `matcha:crystal_heart` are predicate values, not produced item models; actual Crystal Heart stacks use `matcha:heart_container` and resolve. The separate upstream fishing-advancement predicate mismatch should be corrected, if separately authorized, by comparing with the actual `matcha:heart_container` component while preserving the advancement's other conditions. It does not justify a mod rebuild or a fake Crystal Heart resource alias. No gameplay components or server data were changed here.

## Validator and limits

`tools/verify_foundation_v14.py` is the reusable static gate. It derives data occurrences, checks all conditional branches, inherited texture variables, model parents and cycles, merged atlas sources, generated trim palette inputs, winning resource providers, legitimate native fallbacks and explicit empty models. It verifies 732 reachable physical PNGs by signature, chunk CRC, decompressed scanline size and filter bytes, and parses reachable metadata. Thirteen negative/positive fixtures cover failure modes the former four-file existence check missed. Historical selectors are checked independently against original definitions; both shears namespaces are evaluated at damage boundaries 0, 60, 61, 120, 121, 180, 181, 299, 300, 999 and 1000. Both Kindling namespaces are explicitly checked.

The known zero-byte unused 1.12 loot file is recorded as a **legacy** parse exception; current data has no JSON parse error. The official client lingering-potion PNG contains one trailing byte after IEND; its actual PNG stream passes integrity checks and is left unchanged. Neither finding explains the two reported symptoms.

Inputs and resource order are explicit. Native generated/entity models are code-backed terminals; this Python validator does not run Minecraft's native codecs, client bake, dynamic special renderers or gameplay. Optional client built-ins and unprovided packs are not assumed enabled. Two baseline canonical artifacts are unavailable locally: Noxious Redstone and Radial Slot Cycler (exact expected hashes are recorded). The original audit had the same limitation. New missing artifacts or unsupported explicit pack overlays fail closed. No profile was inspected to infer the owner's actual resource stack. Logs/components/pack-order evidence supplied by the owner remains necessary to isolate the newly reported runtime failure.

The full regenerated catalog with all source occurrences, selector branches, trace paths, hashes and providers is retained locally at `.tmp/foundation-v14/catalog.json`; the durable JSON report avoids copying original artwork or complete publisher data into Git. Reproduction commands and remaining owner-directed checks are in [TESTING.md](../TESTING.md).
