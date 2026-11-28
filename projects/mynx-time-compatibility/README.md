# Mynx Time Compatibility

Minecraft Java 26.2 Fabric compatibility for the optional Xaero Minimap and Better Days providers. Install this JAR on clients for the Xaero clock and on the server for Better Days rate selection. Either provider may be absent; the two independent Ribbits and Naturalist successors do not depend on this mod. No upstream provider code, Matcha data, or nested provider JAR is packaged.

## Celestial authority and integration

`CelestialTime` resolves the effective Overworld dimension's active timeline containing the `SUN_ANGLE` track, its positive period, its own clock holder, synchronized total ticks, normalized phase, day index and registered phase markers. Server Overworld instances use their actual dimension type; clients in other dimensions resolve the synchronized Overworld dimension registry. The resolver stores no registry/clock cache or offset, so datapack replacement, clock packets, reconnects and clock changes are observed on the next read. Multiple sun timelines or a nonperiodic timeline are unsupported/ambiguous and leave the provider interpretation unchanged; no speculative period is imposed. Positive periodic replacements with one celestial track can use any period and clock identity. The established phase-zero convention is 06:00; moon and villager timelines are independent.

The small arithmetic/resolver implementation is copied into each project's own namespace, with a regression check for source parity. This avoids duplicate runtime class identities and mandatory cross-project dependencies.

Xaero's `BuiltInInfoDisplays.lambda$static$14` retains its exact strings, localization and 12/24-hour/optional-day settings. Only its game-time input and computed day local are intercepted. Day is the celestial cycle index plus one; it advances at phase zero, including under vanilla, instead of Xaero's old display-midnight offset. Exact celestial minutes are encoded into Xaero's nominal tick units so truncation cannot turn 12:40 into 12:39. The separate real-world clock is untouched. Client-only mixin registration prevents server linkage to client classes.

Better Days' `TimeService.internalGetTimeSpeed` uses the effective period to normalize its time argument into the provider's documented 0..24000 configuration coordinate. Noninterpolated selection uses half-open recurring intervals, including the configured day boundary every cycle. It reads the current configuration instead of the provider's startup-only boundary constants. Interpolation receives normalized phase and retains the provider's curve and rate semantics. Existing `daySpeed`/`nightSpeed` methods continue to implement RATIO, MINUTES, REALTIME and SEASON; these modes are not replaced or silently reinterpreted. The existing clock read and `setRate` target are directed to the selected celestial clock. No new writer, elapsed-time mutation, clock-offset accumulator, or global Minecraft getter mixin is introduced.

Provider detection is by Fabric mod ID, without version ceilings. Required Mixin injections validate the inspected method/descriptor seams; an incompatible future implementation fails that contract rather than silently claiming a working correction. Test/staging hash pins identify reference inputs only; they are not runtime dependency pins.

## Recommended Better Days configuration

In the server's existing Better Days common configuration, set these existing values (merge into their existing sections; this project never edits the file):

```toml
[time]
speedMethod = "RATIO"
dayStart = 23500.0
nightStart = 12500.0
daySpeed = 0.8125
nightSpeed = 1.375
enableInterpolatedTime = false

[sleep]
enableSleepFeature = false
```

These are an exact **60-minute unslept Matcha cycle at 20 TPS: 40 minutes daytime, 20 minutes nighttime**, using Better Days' normal configured daylight boundaries. The active Matcha boundaries are 70,500 (inclusive daytime start, wrapping through zero) and 37,500 (exclusive daytime end). Daylight occupies 39,000 clock ticks and night 33,000, so `39000 / 0.8125 = 48000` elapsed ticks and `33000 / 1.375 = 24000`. Both recommended rates are exactly representable floats. Discrete tick crossing can move a boundary by at most a clock step; server lag lengthens wall-clock durations.

For a desired unslept total of **T minutes**, retain the boundaries and use `daySpeed = 48.75 / T`, `nightSpeed = 82.5 / T` for Matcha 1.12.5. More generally, for period P and configured daylight phase fraction D, use `daySpeed = P*D/(1200*T*2/3)` and `nightSpeed = P*(1-D)/(1200*T/3)`. Scaling both rates together changes overall duration while preserving 2:1. A plain 0.5/1 pair with the default boundaries gives 26:11, not 2:1. Horizon-to-horizon light is a different interval from Better Days' default twilight-inclusive definition; to use equal half-cycle boundaries instead, set `dayStart=24000`, `nightStart=12000`, then use `daySpeed=0.75`, `nightSpeed=1.5` for the same Matcha 40/20-minute cycle.

MINUTES retains upstream's conversion `10 / configuredMinutes`; those fields are not direct realized durations for a nonvanilla period/unequal boundaries. RATIO above is the unambiguous recommended duration policy. Interpolation or SEASON can intentionally change the ratio and should not be enabled when requiring the fixed 2:1 policy.

## Sleep ownership

The exact attached Better Days 4.1.1.7 bytecode gates sleep acceleration, time effects, morning handoff and gamerule writes behind `enableSleepFeature`. With it false, its substituted SleepStatus permits ordinary vanilla quorum checks. Matcha's actual setup sets `players_sleeping_percentage` to **200**, preventing that quorum path; its sleeping advancement/functions add time and wake players by teleporting them when their per-player sleep-duration counter expires. They do not need the missing `minecraft:wake_up_from_sleep` marker. Keep Matcha's existing 200% rule; no new sleep-controller patch is necessary for this canonical configuration.

Owner verification must confirm the effective rule is still 200. With a lower rule, vanilla can wake players immediately after deep sleep even though moving to the absent marker fails. This is why the sleep toggle alone does not compensate for an independently overridden Matcha gamerule. This mod does not modify the rule or native functions. Matcha explicitly permits sleeping at any time. Its duration function targets the next cycle start only for starting phases 36000 through 69000 inclusive; outside that interval it requests 36000 added ticks (a half-cycle nap), including very late-night starts. These are native Matcha semantics, not a universal dawn-wake promise. Native sleep counters count Matcha's added ticks, while the ordinary configured clock rate also advances, so native wake can occur slightly after dawn; that existing Matcha behavior is preserved, not represented as an exact-zero-phase guarantee. On waking, Better Days has already been using ordinary selected rates throughout. Without Matcha, leave `enableSleepFeature=true` to retain ordinary Better Days sleep behavior.

## Coordinated consumer audit

Ribbits C29 replaces all five daily merchant reads: four profession/Chef initialization, menu/stock and pending-trade boundary paths, plus Wandering Ribbit ordinary-provider restocking. It persists the clock/period coordinate identity. Existing saved stock days and menu labels are rebased once to the current celestial day without rebuilding offers, rotating menus, clearing uses, resetting cooldowns, XP or gates. Permanent Chef specialties and selected specials survive; the next actual celestial rollover resumes normal policy. Reloading a different clock/period also rebases conservatively. Elapsed `getGameTime` restock spacing and Wandering spawn/lease/expiry timers remain elapsed timers. Backward commands keep the existing no-repeat policy. No owner save-edit/migration command is required.

Naturalist C9 corrects exactly the five clock consumers confirmed in both C8 compiled classes and current source: Bear, Capybara, Lion, Snake and Tiger. Bear retains `(6000,12000)` and `(18000,23000)`; Capybara/Lion/Tiger retain `(6000,13000)`; Snake retains `(12000,28000)` with its `(18000,23000)` exclusion, interpreting the 28000 endpoint as 4000 in the following dawn. Predicates recur each celestial day; water, anger, tame, target, ground, love, injury and wake-cooldown gates remain at their original call sites. Bird, Alligator, Firefly, Komodo Dragon, Rat and NocturnalHostile already use environmental brightness predicates and remain unchanged. Growth ages, egg timers, tail regeneration, digestion, snail drops, AI tick counters and cooldowns stay elapsed timers. The accepted asset/data corpus is unchanged.

The coordinated Java source scan found no additional confirmed fixed celestial period consumers or world-clock writers outside these named projects. Matcha's preserved function-level `time add` sleep writer is intentional. Its 576000-tick moon cycle, 72000-tick villager schedule, early-game patrol timeline, gameplay skylight and daylight-sensor environment remain untouched. This is a current Workbench source/retained-binary audit, not a claim about every unprovided external mod or live server setting.

## Verified reference inputs and reproducibility

- Minecraft Java 26.2 compiled implementation and active-timeline API from local Loom caches.
- Xaero Minimap 26.4.2: SHA-256 `69284892d2eb853c9aefa85a4c9b74232c322da00207994c67ab8aeed8a64048`; nested XaeroLib 1.7.1.
- User-attached Better Days 4.1.1.7: SHA-256 `58441a6be44ebce67c8054f0fe9017a381ed6dc36ae199ab0acbf20615de275f`; nested WhiteNoise 2.2.1. Only the specifically attached JAR was read; installed configuration was not supplied or inspected.
- [Better Days source checkpoint](https://github.com/wendall911/BetterDays/tree/f518d29fb9436481b81728df3f5a84b8716cd50c), confirmed against attached compiled `TimeService`, `Time`, `SleepStatus` and wrapper implementations.
- Official Matcha 1.12.5 input SHA-256 `966843d0aeb3860479721ef34791a631e62bc225fdaa918dd2ad90c49977e5b4`, read-only timeline, gamerule and sleeping-function inspection.

Use Java 25 and Gradle 9.6.1. Stage the two approved JARs with `python tools/prepare_references.py --betterdays <path> --xaero <path>`, then `gradle clean build`. References stay under ignored `test-builds/private/reference`. `check` runs exhaustive phase/formatting, duration and reload tests; independent-copy parity; actual provider Mixin transformation/linkage with both providers, neither provider and Xaero-only client; injected Better Days method execution against controlled world clocks; and artifact isolation checks. These are static tests and do not launch a Minecraft world or constitute owner runtime evidence.
