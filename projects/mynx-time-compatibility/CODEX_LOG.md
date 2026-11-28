# Codex Log

## 2026-11-28T21:44:23.854912Z — Finalize celestial compatibility Canary 1

- Revision: 1
- Source checkpoint: `9f3b25e4a46e44f1ba73c8b38a538efea4928826`
- Changes: Active-timeline and synchronized-clock resolution; optional isolated Xaero client display and Better Days rate-selection/clock seams; configurable exact 2:1 duration policy and verified native Matcha sleep ownership.
- Build/static: Java 25 / Gradle 9.6.1 / Loom 1.17.19 final build passed. Six regression tests include exhaustive multi-period clock formatting, all requested phase examples, duration arithmetic, timeline/clock replacement and independent-source parity. Four provider-presence/side Mixin harnesses and injected real Better Days methods passed; artifact isolation passed.
- Runtime: RUNTIME_UNTESTED. No Minecraft world or gameplay/testing profile was launched, inspected or modified; only the specifically attached Better Days JAR was read. No live configuration or deployment record changed. Prior accepted releases retain their exact identities and evidence.
- Artifact: C1 `mynx-time-compatibility-0.1.0-canary1.jar`, 12,949 bytes, SHA-256 `1d7e2f5d8ddc978118c9a4590fabe50976f8b467b9b9fd6777caeb9974edf5a8`, finalized built_at `2026-11-28T21:44:23.854912Z`, source `9f3b25e4a46e44f1ba73c8b38a538efea4928826`.
- Result: ACTIVE / STATIC_PASS; canonical local artifact retention passed with exact filename and SHA-256 in the primary checkout.
- Next state: Follow TESTING.md for owner-directed runtime evidence against this exact release.
