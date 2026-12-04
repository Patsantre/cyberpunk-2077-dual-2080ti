# Cyberpunk 2077 benchmark runs, December 3–4, 2026

[Русская версия](README.md)

We confirmed **548 game launches** on the Ledokol test rig that overlapped the period from 00:00 on December 3 through 22:12 on December 4, Moscow time (UTC+3). The built-in benchmark wrote both original output files for 538 runs, totaling **853,612 frames**. For the other ten launches, the log records how far the game got. [All 548 launches](launches/launches.csv) · [10 attempts without an FPS result](launches/attempts-without-fps.csv)

| Date, Moscow time | Complete reports by frame export date | Frames | Attempts without FPS by start date | Original game output |
|---|---:|---:|---:|---|
| December 3 | 246 | 405,531 | 5 | [Download ZIP](2026-12-03.zip) |
| December 4, through 22:12 | 292 | 448,081 | 5 | [Download ZIP](2026-12-04.zip) |
| **Total** | **538** | **853,612** | **10** | [Report index (CSV)](completed.csv) |

Each ZIP preserves the directory names created by the game. Each directory contains the original `frames.csv` with individual frame times and `summary.json` with the reported FPS. Use the directory name to match a launch to its files. The index also records the experiment name, frame count, duration, FPS and SHA-256 hashes of both files.

We assigned completed runs to the date when the game wrote `frames.csv`. One of the 246 reports for December 3 came from a run that started at 23:58 the previous evening. Another run started at 23:57 on December 3 and wrote its frames at 00:01 on December 4. We checked 13 results directories across Proton prefixes and matched both file hashes to count duplicate copies of an export only once. [Start times, Proton and systemd records, and failed attempts](launches/README.en.md)

## Experiments

| Series | Complete reports during the two days | What the runs cover |
|---|---:|---|
| [Early experiments](../early-series/README.en.md) | 41 | Offloading rendering passes, screen-space reflections and diagnostic captures |
| [DLSS placement, optimization tests and hardware ray tracing](../dlss-matrix/previous/README.en.md) | 452 | 349 runs testing where passes execute, 70 optimization checks and 33 hardware ray-tracing runs |
| [Latest series](../dlss-matrix/four-way/README.en.md) | 45 | Screen-space reflections, the light grid, ray intersections, sun shadows and a test combining two ways to split reflections |

A complete report means the game recorded the benchmark route. The 538 include instrumented runs, image comparisons and tests in which the offload failed to activate. For one-GPU versus two-GPU FPS, each experiment report identifies the paired runs with matching settings.

## Verify the data

Run both commands from the repository root.

```sh
python3 cyberpunk-ssr/by-day/verify.py
python3 cyberpunk-ssr/by-day/launches/verify.py
```

The first command compares both files from each run with hashes collected on the test rig, checks the frame counts and FPS against the game output, and matches all 538 reports to the launch log and experiment records. The second checks start times, diagnostics for the ten attempts without FPS and their links to the service logs.
