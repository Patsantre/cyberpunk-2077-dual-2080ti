# Earlier Cyberpunk 2077 runs with DLSS Quality

[Русская версия](README.md)

The game wrote 452 benchmark reports on December 3–4, 2026, Moscow time. Each report is assigned to the day when the game wrote the CDPR per-frame file. It saved 205 reports on December 3 and 247 on December 4, covering **717,497 frames** in total. For each entry, the dataset includes the original frame times, the original CDPR report and the available telemetry from both RTX 2080 Ti cards. Eight additional attempts started the game and ended without a frame-time export. All comparisons used the same benchmark route, with settings that varied by experiment. To measure an effect, compare paired runs using the same profile.

| Series | December 3 | December 4 | Data |
|---|---:|---:|---|
| Placement of rendering passes and DLSS | 205 | 144 | [349 reports](dlss-placements.zip) |
| Reflection transfers and synchronization | 0 | 70 | [70 reports](optimization-checks.zip) |
| RT reflections, ray intersections, materials and lighting | 0 | 33 | [33 reports](hardware-rt.zip) |

One run crossed midnight. `qfullface02/split-shared50-r62` started on December 3 at 23:57:32. The game wrote its 972 frames on December 4 at 00:01:02 Moscow time. The [daily ledger](../../by-day/completed.csv) counts it on December 4.

The [run ledger](runs.csv) includes start and end times, the purpose and notes from the original log, source-file hashes, frame count, duration, average FPS and p95 frame time. Each entry can be found at `series/case/` in its archive. The ledger calculates FPS as frame count divided by the route duration reported by the game. `frames.csv` retains every original column, including per-frame time. `gpu.csv` contains the original nvidia-smi samples. Where available, the game export timestamp can be used to restrict telemetry to the timed section. The GPU samples also cover setup and shutdown.

For all 349 reports in the first series, the SHA-256 hashes of the per-frame CSV, the CDPR summary and the telemetry matched the files on the original gaming PC. These include the diagnostic HDR run `qhdrlate/single-hdrlate-r34` and seven telemetry logs stored separately from the earlier working copy. The source files for the other 103 runs came directly from the completed game test directories. The full dataset contains 452 distinct SHA-256 hashes for `frames.csv`.

The `recorded_status` column preserves the original run classification. For the later RT profiles, the original validator compared the settings against a raster profile. Consult each series' own checks when selecting a valid A/B pair. The ledger retains original statuses for diagnostic FPS runs, image checks and runs that fell back to GPU0. [Profiles, pass placements and validation summaries](analysis-and-replays.zip) · [Settings for the later series](case-flags.json)

The analysis archive contains five JSONL datasets under `optimization-checks/hardware-rt/split50/replay/results/`. These cover separate measurements on in-game and synthetic rays, timings for repeated runs, equality checks and comparisons of methods for transferring results back. The files `summary.json`, `rows-summary.json` and `records-summary.json` correspond to those repetitions. Their millisecond values measure individual stages during replay, outside the game benchmark. The archive also contains NGX replay results, SSR analysis, workload shares, the pass-placement model and the earlier attempt log.

The [in-game observer logs](observer-measurements.zip) include the TSV files retained in the `observer` directories of complete runs. They contain GPU timestamps, transfer and compute events, result checks and counters for active passes. Local paths and persistent GPU identifiers were replaced by neutral labels. The game's CSVs and official CDPR summaries are preserved in their original form.

The [list of eight unfinished runs](started-without-frames.json) and the [original start and end markers, configuration hashes and telemetry](started-without-frames.zip) document attempts without FPS. The [observer TSVs for these eight runs](failed-observer-measurements.zip) are also available. A [separate list](configured-without-start.json) records 56 planned configurations for which the two directory trees contain no evidence of a game launch.

To verify the data, run `python3 verify.py` from this directory or pass the path to that script to Python. It reads every frame and CDPR report again and checks FPS, p95, telemetry, the list of eight unfinished attempts and the SHA-256 hashes of all archives.
