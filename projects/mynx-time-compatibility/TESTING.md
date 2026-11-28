# Owner-directed runtime verification

Use the exact current filename/hash from WORKBENCH_STATUS.json. Static fixtures, production Mixin linkage and builds are not Minecraft runtime observations. Do not access or manipulate protected gameplay instances, Minecraft testing profiles or live server configuration as part of automated work.

1. In an owner-selected disposable test environment, install Mynx Time Compatibility on the server with Better Days and on clients with Xaero. Also check a client without Better Days, a dedicated server without Xaero, and operation with either optional provider absent. Ribbits and Naturalist replacements belong on both client and server.
2. Confirm effective Matcha 1.12.5 timeline priority, selected clock and the recommended common configuration in README.md. Confirm Matcha's players_sleeping_percentage remains 200. Record actual settings; the attached JAR did not include those settings.
3. Record clock time, celestial day query and elapsed gametime separately. Check these Matcha phase/display pairs in both 12-hour and 24-hour modes, with and without the day label:

| Phase | Display |
|---:|---|
| 0 | 06:00 |
| 18000 | 12:00 |
| 20000 | 12:40 |
| 24000 | 14:00 |
| 36000 | 18:00 |
| 48000 | 22:00 |
| 54000 | 00:00 |
| 72000 | 06:00, next celestial day |

4. Verify recurring rate transitions immediately before/at/after phases 37500 and 70500 over at least three cycles. Confirm no extra day/menu rollover at raw 24000/48000. Measure an unslept cycle at stable 20 TPS: 40 configured daytime minutes and 20 nighttime minutes using the 60-minute recommendation. Test one alternate total duration by scaling both rates.
5. Reload a disposable alternative-period timeline and reconnect during each rate. Confirm displayed phase/day and server rate immediately use the effective registry/clock; no accumulated offset after restart. Repeat under vanilla and a synthetic 48000-tick timeline. Do not edit Matcha's official input files.
6. With Matcha, test one sleeper, partial/all sleepers, leaving bed, and late-night sleep. Require only native Matcha acceleration/wake, no premature vanilla wake, and ordinary day/night rates afterward. Record native wake phase, including its existing small overshoot. Without Matcha, enable Better Days sleep and confirm the usual speed curve, wake handoff and ordinary rate restoration.
7. Check unaffected Matcha villager WORK/REST timing, light-sensitive hostile behavior, normal/inverted daylight sensors, moon mechanics and early patrol timing. Confirm Xaero's real-world clock and display options remain normal.
8. Complete the Ribbits C29 and Naturalist C9 procedures in their own TESTING.md files. Record exact release identity and only observations actually performed. Acceptance remains an explicit owner decision.
