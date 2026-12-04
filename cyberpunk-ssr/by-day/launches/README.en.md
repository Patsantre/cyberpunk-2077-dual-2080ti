# Cyberpunk 2077 launch log, December 3–4, 2026

[Русская версия](README.md)

By 22:12 Moscow time (UTC+3) on December 4, we had found **548 Proton launches that invoked `Cyberpunk2077.exe`**. We have original CD PROJEKT RED (CDPR) frame data for 538. The log records the available evidence for the other ten attempts and leaves FPS empty. Five of those attempts began on each day.

| Date, Moscow time | Game processes started | Complete CDPR reports written |
|---|---:|---:|
| December 2, finished December 3 | 1 | — |
| December 3 | 251 | 246 |
| December 4, through the cutoff | 296 | 292 |
| **Total** | **548** | **538** |

A process can start on one day and write its last frame the next. The 4K full-frame replacement run started at 23:58 on December 2 and wrote its last frame at 00:03 on December 3. The `qfullface02/split-shared50-r62` run started at 23:57 on December 3 and wrote its last frame at 00:01 on December 4.

| Series | Complete CDPR reports |
|---|---:|
| Early experiments, including the separate DLSS test capture at 10:46 | 41 |
| DLSS render-pass placement tests | 349 |
| Optimization checks | 70 |
| Hardware ray tracing before the four-experiment series | 33 |
| Four offload experiments, including the combined reflection-splitting test | 45 |
| **Total** | **538** |

## Evidence for each launch

- The [launch ledger](launches.csv) preserves the original series and attempt names. For each of the 538 completed benchmarks, it also gives the exact `benchmark_…` directory, the original `frames.csv` write time, frame count, duration, average FPS and SHA-256 hashes of the two CDPR files. An empty end time means the `ended` marker was missing. If the `started` file was empty, we used its modification time and recorded that choice in `start_source`.
- The [ten attempts without FPS](attempts-without-fps.csv) list the observed outcome and the names of the source files. The [diagnostic evidence](unscored-evidence.json) includes file hashes, sizes and observations extracted from the original logs. For `split-ngxlive-r1`, observer events and an end marker survived. The reason the game produced no report is unknown.
- The [user systemd journal](user-journal.csv) records timestamps, service or timer names, event types and error codes where available. Of 710 start records, 471 refer to services and 239 to timers. Services include compilers, observers and cleanup jobs. One service can start several game processes. The [service arguments](explicit-service-cases.csv) link 458 explicit assignments to their original attempt names. A service was scheduled with arguments for `qpilot/single-r1` and `qpilot/split-compactio-k1280-r1`. We found neither a game launch log nor a game report for either assignment. The other 456 assignments have a matching game launch. Scripts that chose their cases internally did not list them in the service arguments.
- [Six other candidates](non-game-candidates.csv) matched the search for a `started` marker or the Steam app ID. They were three standalone NGX tests, one RenderDoc capture analysis and two Wine tests that launched a different executable. The `splash-rdc.txt` pointer linked the temporary RenderDoc splash-screen capture to `ultra-4k-raster-one`.

## How we counted

We checked timestamps in the project and capture directories, the test rig’s home directory, both experiment drives, temporary filesystems and the retained user journal. A Proton header with a `Command` line naming the game executable established that the game started. All 548 directories matched launcher-log directories. Some early captures lived on a different drive or in temporary memory. Each was counted once through its corresponding game process.

An independent scan of the `benchmarkResults` directories in 13 Proton prefixes checked the original frame file’s modification time. For all 538 completed runs, **both SHA-256 hashes matched** between the launch directory and the original CDPR output. Byte-identical copies in different prefixes have a single entry. The `cdpr_average_fps` field copies `Data.averageFps` from the game report. Where available, `matrix_status` preserves the test controller’s verdict. The game can still report FPS with incorrect settings, an inactive offload or a failed validation. Use the purpose and verdict of each run when comparing performance.

The retained user journal starts at system boot on December 3 at 10:04:24 Moscow time. The export contains experiment service and timer events from 10:32 on December 3 through 21:52 on December 4. We reconstructed earlier launches from files. Searches of the Quake II RTX directories and its Steam app ID found no records for these dates. The ledger covers the evidence that survived to the cutoff. A deleted run with no surviving log or export cannot be recovered from it.

Run `python3 verify.py` from this directory to check the time boundaries, uniqueness of launches and hashes, diagnostics and links to the service journal.
