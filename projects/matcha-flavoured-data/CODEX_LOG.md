# Codex Log

## 2026-09-06T05:50:30Z — Package and retain Matcha Flavoured server data Canary 1
- Revision: 1
- Source checkpoint: `3722b4bbc1c2e671576a959126c6f87ee451550a`
- Changes: Created UUID `a0a522b0-bc02-48dc-81de-efc8757171c5` from main `4882a90b`. Copied only the exact `pack.mcmeta` and all 2,433 regular files under `data/` from immutable `originals/datapacks/Matcha_Flavoured_1_12.zip` into the Fabric built-in pack `matcha_flavoured_data:matcha_flavoured_1_12`; all 13 original namespaces, including 897 `minecraft:` overrides, remain unchanged. The 12,248,989-byte source archive SHA-256 is `6209783021c358044abedabacee471faff5bd4080437d4e3b5e51963f1804248`. The data subtree has an explicit binary Git attribute so source line endings and all other bytes survive future checkouts. The mod registers exactly this pack with `ResourceLoader.registerBuiltinPack(..., PackActivationType.ALWAYS_ENABLED)` and fails closed if registration is rejected. It does not reorder arbitrary packs, preserving Matcha Vanilla Village Restoration's established explicit final-priority village override. No client `assets/` tree was imported; Matcha's original zip remains the separate client resource pack.
- Build/static: Java 25 / Gradle 9.5.1 / Fabric Loom 1.17.19 / Minecraft 26.2 / Fabric Loader 0.19.3 / Fabric API 0.157.0+26.2: clean `test` passed five focused checks. They fingerprint the source archive; compare every source data file and pack metadata byte-for-byte with the embedded tree and built JAR; enforce the complete original namespace set and high-risk Frost Protection/Ribbits/village resources; reject client assets; verify ALWAYS_ENABLED fail-closed registration without global reordering; and prove exact legacy-zip plus embedded-pack singleton identity plus tag membership idempotence in either layer order, including `replace` semantics. The built artifact contains all source bytes exactly.
- Runtime: RUNTIME_UNTESTED. Both canonical experimental slots were occupied, so no Test Instance Manager operation, dedicated Workbench profile access, world creation, existing-world load, or protected 26.1.2 gameplay-instance access occurred. No runtime PASS is claimed.
- Artifact: First release `0.1.0-canary1`; `matcha-flavoured-data-0.1.0-canary1.jar`, 1,586,662 bytes, SHA-256 `5a845a9f0027c25fb3b350eb7bf4c3f943a65cdc427581199dd5dfa05d8e9998`, source `3722b4bbc1c2e671576a959126c6f87ee451550a`. The ignored artifact is ready for canonical local retention at the same project path. No accepted or rollback release exists.
- Result: ACTIVE / STATIC_PASS / NOT_DEPLOYED / RUNTIME_UNTESTED. Revision 1 is ready for main-only publication after integration. Existing worlds are never mutated; the documented preferred migration is backup, verify embedded data, then user-disable the old world datapack so one Matcha server-data source remains.
- Next state: Integrate and publish revision 1 from authoritative main. When a dedicated Test Slot is explicitly allocated, run the three-case TESTING.md matrix: fresh world with Frost Protection, fresh world without it, and backed-up legacy-world coexistence before any runtime classification or acceptance.

## 2026-09-07T04:02:01Z — Build and deploy Matcha Flavoured Data Canary 2
- Revision: 2
- Source checkpoint: `d55a044f750e06e082c39f1aa08d6f62f7070908`
- Changes: Prepared metadata-only release `0.1.0-canary2`: its root Fabric metadata changes the runtime Fabric API predicate from `>=0.157.0+26.2` to `>=0.157.0`; the Gradle resolution baseline remains `0.157.0+26.2`. No Java behavior, pack registration, or embedded Matcha data changed.
- Build/static: Clean Java 25 / Gradle 9.5.1 / Fabric Loom 1.17.19 build and all five focused contract tests passed. The packaged root metadata has `fabric-api >=0.157.0`, the runtime dependency-policy attestation is `CAPABILITY_OR_PROVIDER` with no exceptions, all 2,433 server-data files plus `pack.mcmeta` are byte-identical to `Matcha_Flavoured_1_12.zip`, no client assets are packaged, and the built-in `matcha_flavoured_data:matcha_flavoured_1_12` registration remains `ALWAYS_ENABLED`. Compared with Canary 1, the only changed JAR entry is root `fabric.mod.json`.
- Runtime: The serialized Test Instance Manager `DEPLOY_PROFILE` transaction assigned the exact artifact to Slot A at runtime-state revision 110, installed `mods/matcha-flavoured-data-0.1.0-canary2.jar`, re-verified its SHA-256 and the enabled Fabric graph, and marked it `READY_TO_TEST_VERIFIED`. Slot B remained the exact Quick Stack Nearby Compatibility Canary 9 cohort and retained its prior INCONCLUSIVE result. No Minecraft runtime classification is claimed: the authorized Modrinth launcher control request timed out before launch, so the fresh-world, Frost Protection, no-Frost-Protection, and legacy-pack coexistence checks were not observed.
- Artifact: `matcha-flavoured-data-0.1.0-canary2.jar`, 1,586,660 bytes, SHA-256 `0850c7ff0680cf42436cd2b72055af77970075cf438ff429bdb55723af444639`; the canonical artifact-retention workflow copied and byte-verified it at the primary checkout path.
- Result: TESTING / STATIC_PASS / READY_TO_TEST_VERIFIED / RUNTIME_UNTESTED. This is an infrastructure/app-control blocker, not a mod failure.
- Next state: Resume the current ready Slot A candidate after app control is available, run the documented matrix against this exact artifact, record only observed evidence, and promote only on PASS.

## 2026-09-07T15:42:09Z — Accept Matcha Flavoured Data Canary 2
- Revision: 3
- Source checkpoint: `4672129049bffd14e0fe3a14ec4ea83cf8d5409c`
- Changes: Manager revision 112 recorded the user's aggregate PASS only for exact Slot A deployment `d2753f9b-6258-48d9-be21-29e8b03f8a66`; manager revision 113 promoted that same C2 as this project's first accepted release and removed the completed Slot A deployment. No rollback was invented.
- Build/static: Existing C2 Java 25 / Gradle 9.5.1 / Fabric Loom 1.17.19 controlled validation remains authoritative: the root Fabric API predicate, dependency-policy attestation, 2,433 embedded server-data files, pack metadata, and ALWAYS_ENABLED registration were already verified. No source or JAR bytes changed.
- Runtime: User-reported aggregate `PASS` for exact C2 only. No individual checklist-row observations were supplied or inferred.
- Artifact: Accepted C2 is `matcha-flavoured-data-0.1.0-canary2.jar`, SHA-256 `0850c7ff0680cf42436cd2b72055af77970075cf438ff429bdb55723af444639`, source checkpoint `d55a044f750e06e082c39f1aa08d6f62f7070908`; it is the project's first accepted release and has no rollback predecessor.
- Result: `ACCEPTED / STATIC_PASS / READY_TO_TEST_VERIFIED / RUNTIME_PASS`. The exact accepted artifact remains in the baseline; Slot A was cleared before its reassignment.
- Next state: Preserve the exact accepted C2 identity and aggregate-only evidence. Any successor requires its own identity, validation, deployment, runtime evidence, and promotion decision.

## 2026-11-24T16:34:20Z — Migrate to Matcha 1.12.5, Canary 3
- Revision: 4
- Source checkpoint: `1ce48a4c2b288c0a18d71e625531e56b618b7ae7`
- Changes: Retains 6,050 byte-identical publisher members and overlays 14 advancement definitions with verified recipe and reward targets.
- Build/static: Both Java tests passed and the official distribution matched every embedded publisher member. The coordinated packaged-stack fixture passed.
- Runtime: RUNTIME_UNTESTED. No Minecraft profile or server deployment was used.
- Artifact: C3 `matcha-flavoured-data-0.2.1-canary3.jar`, 3,727,730 bytes, SHA-256 `a659433747497cb7ddb44267d489edd22949aadae92a9bea701d99785d83fa65`, built_at `2026-11-24T16:26:41.629621Z`, artifact source `1ce48a4c2b288c0a18d71e625531e56b618b7ae7`.
- Result: ACTIVE, STATIC_PASS.
- Next state: Follow TESTING.md and record owner-directed runtime observations against this release.

## 2026-12-06T18:16:37Z — Selective Matcha backports, Canary 4

- Revision: 5
- Source checkpoint: `38c6490f2599e8d66f661f61d2c424a07270e29a`
- Changes: Adds 30 selected gameplay backports to the required Matcha 1.12.5 overlay on Fabric 26.2.
- Build/static: All 6,053 publisher members matched. Three JUnit tests, seven required Fabric GameTests, the packaged downstream comparison and the exact ten-string Abbey diff passed. The 21 existing JEI tests also passed.
- Runtime: RUNTIME_UNTESTED. Owner-directed gameplay verification is pending.
- Artifact: C4 `matcha-flavoured-data-0.3.0-canary4.jar`, 3,883,439 bytes, SHA-256 `91f13b3f0a2d965b12ee7136d05c7800842398701ed7605784cc6fea528256b2`, built_at `2026-12-06T18:14:08.148532Z`.
- Result: ACTIVE / STATIC_PASS. Primary-checkout retention verified the exact filename and SHA-256. The previous current release is the rollback.
- Next state: Follow TESTING.md and bind observations to this exact release.
