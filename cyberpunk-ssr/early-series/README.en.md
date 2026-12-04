# Early Cyberpunk 2077 experiments on two RTX 2080 Ti cards

[Русская версия](README.md)

These 47 per-frame CDPR reports come from early tests of frame tracing, screen-space reflections, output validation and offloading work to the second GPU. They contain 63,810 frames. By completion time in Moscow, 41 runs finished on December 3, 2026 (49,362 frames), and six finished the previous evening (14,448 frames). Later tests are in the [DLSS experiment series](../dlss-matrix/previous/README.en.md).

| File | Contents |
|---|---|
| [runs.json](runs.json) | All 47 runs, with series, date, frame count, duration, FPS, 95th-percentile frame time and SHA-256 hashes of the original game files |
| [runs/](runs/) | Original `frames.csv` and `summary.json` for 20 previously unpublished runs (29,985 frames) |
| [attempts.json](attempts.json) | 51 start markers from the test harness, including single-frame replays, and one separate RenderDoc capture |
| [native-prefix.json](native-prefix.json) | All 137 directories in the first Proton prefix. Of these, 133 contain game exports and four are empty. This series covers 47 of the complete exports. The other 86 match named runs in the next series. |
| [observations.zip](observations.zip) · [observations.json](observations.json) | Original `frames.csv` and `summary.json` for the other 27 runs, additional logs from both GPUs, per-command profiling, pixel checks and auxiliary measurements. Copies with identical numeric data have one index entry that preserves the original names. |
| [verify.py](verify.py) | Verifies the SHA-256 hashes of the 47 original file pairs, frame order, duration, CDPR FPS, 95th-percentile frame times and previously published per-frame tables |

The [first SSR series](../data/frame-times.csv) includes frame times for five runs, and the [rendering pipeline series](../pipeline/frames.csv) includes another 22. Every frame index and duration in these 27 series matches the source export. The archive contains the original files, and the run index identifies the corresponding published tables.

Settings varied between runs. For example, the RenderDoc capture at 10:46 on December 3 used no upscaling, and the harness flagged the mismatch with the requested DLSS Quality setting. Incomplete attempts have no frame times or FPS. The harness recorded NVIDIA Xid 13 errors for two failures. Some auxiliary measurements came from a saved-frame replay or from the llvmpipe software driver. The archive records these separately from FPS over the game’s benchmark route.

In the three `normals-worker-*.tsv` logs, `GPU-A` and `GPU-B` consistently identify the boards in place of their persistent hardware identifiers. The `worker_complete` records refer to `GPU-B`. The SHA-256 hashes in `observations.json` cover the public files.

To verify the data, run `python3 verify.py` from this directory in a clone of the repository with Python 3.8 or later.
