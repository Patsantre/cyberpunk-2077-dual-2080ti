# Splitting work within a Cyberpunk 2077 frame on two RTX 2080 Ti cards

[Read in Russian](README.md)

We ran Cyberpunk 2077 v2.5's built-in benchmark on Ledokol on December 4, 2026, at 3840 × 2160 with DLSS Quality, frame generation off, and a 250 W power limit per card. GPU0 rendered the game in the single-card controls. Each experiment used the same graphics settings as its control. Pooled FPS is the total frame count from the game exports divided by the total benchmark duration. For p95 frame time, we pooled individual frame times across successful repeats.

## Combining the changes that improved performance

The faster screen-space reflections (SSR) implementation reads selected inputs, packs transfers between cards, processes different tiles on both GPUs concurrently, and returns the result to the game before the next pass. On this same path, switching from a fixed split to an adaptive split based on tile count saved a further 0.229 ms per full frame across eight independent pairs. The 95% confidence interval for this additional saving was 0.080–0.378 ms. The adaptive variant's reported FPS already includes this gain. [Earlier measurements](evidence/previous-ssr.json)

For the new comparison we combined two estimates in one shader. On each frame, one estimate chooses a split by tile count and the other uses depth and roughness samples. The shader takes the midpoint. If the two splits are 64 tiles apart, the midpoint moves the split by 32. On 36 of 72 validation frames this produced a boundary that neither original policy could choose. Color and mask matched the single-card result for all 3,686,400 pixels in each of the 72 frames. [Validation and split distribution](evidence/rtblendproof.json)

We ran each mode twice over the full benchmark with RT off and DLSS Quality. The second block ran the modes in the reverse order of the first.

| Mode | FPS in the two runs | Pooled FPS | Change vs. one card | p95 frame time, ms |
|---|---:|---:|---:|---:|
| One card | 31.06 / 31.25 | 31.15 | baseline | 35.92 |
| Two cards, tile count | 33.04 / 32.87 | **32.96** | **+5.78%** | **33.34** |
| Two cards, estimated cost | 32.76 / 32.82 | 32.79 | +5.25% | 33.50 |
| Two cards, midpoint of the two splits | 32.75 / 32.79 | 32.77 | +5.17% | 33.66 |

The midpoint trailed the tile-count split by 0.30 and 0.08 FPS in the individual blocks, or 0.19 FPS (0.57%) overall. Only 0.02 FPS separated the midpoint and estimated-cost policies. The two repeats on this route favor keeping the simpler tile-count split. [First block](evidence/rtblendfirst.json) · [Reverse order](evidence/rtblendsecond.json) · [Recalculation from frame times](evidence/ssr-combination.json)

## Screen-space reflections

We tested three modes using the raster profile with SSR quality set to Insane.

| Mode | Runs | FPS | Change vs. one card | p95 frame time, ms |
|---|---:|---:|---:|---:|
| One card | 2 | 31.30 | baseline | 35.84 |
| Two cards, tile count | 1 | 33.05 | +5.61% | 33.36 |
| Two cards, estimated cost | 2 | 32.91 | +5.15% | 33.35 |

The controls ran at 31.28 and 31.31 FPS. The estimated-cost split ran at 32.87 and 32.95 FPS. GPU0 estimates tile costs from the current depth and roughness, chooses the split, and keeps the first part of the tile list. GPU1 runs the same shader on the rest. GPU0 combines both results before the next pass. Between the first and last observations inside each measured window, GPU1's accepted-job counter increased by 2,080 and 2,100 in the two performance runs.

In a separate validation run we compared color and mask for 3,686,400 pixels on each of 72 frames. All values matched. Both cards received work on 70 frames. The other two used the standard GPU0 fallback. The cost estimate changed the boundary relative to the tile-count split in 38 cases. Summed across both boards, energy per rendered frame was about 8.90 J with one card rendering and 10.19 J with the estimated-cost split. [Per-frame checks and telemetry](evidence/rtssrweighted.json) · [Pooled results](evidence/ssr-raster.json)

With RT reflections enabled, the game still calls the SSR shader. Splitting its tiles yielded **29.47 FPS versus 28.97 FPS (+1.74%)**. The two-card runs delivered 29.62 and 29.33 FPS, and both single-card controls delivered 28.97. The p95 frame times were 42.62 and 42.64 ms, respectively. The replacement ran during the benchmark, with the counter increasing by 1,200 in each performance run. The separate validation matched color and mask on 72 frames. In 30 cases the split differed from the simple tile-count boundary. GPU0 performed hardware ray intersections throughout these runs. [Two paired comparisons](evidence/ssr-rt.json) · [Validation with RT enabled](evidence/rtssrrton.json)

## Local-light lists

With RT reflections enabled, GPU1 ran the game's original compute shader for building a 16 × 16 × 16 world-space light grid. GPU0 sent 8 KiB of light data and 32 bytes of parameters. Before the ray tracer consumed the lists, the worker returned 1 MiB to the original buffer via system memory. Across two performance runs, all 1,177 target commands went to GPU1 (PCI 04:00.0). Of these, 1,175 completed on the worker inside the measured windows. Readback confirmed that the data reached the original buffer in all 16 checks.

| Mode | FPS in individual runs | Pooled FPS | p95 frame time, ms | 1% low, FPS |
|---|---|---:|---:|---:|
| One card | 28.97 / 28.97 | 28.97 | 42.64 | 11.40 |
| GPU1 builds the grid | 27.93 / 27.85 | 27.89 | 46.60 | 9.05 |

FPS fell by **3.73%** over the full route. From 40 to 64 s, when the game used the grid, it fell from 25.69 to 23.23 FPS (**9.56%**). From 2 to 35 s, the single-card run was 0.30% faster. Median time waiting for the transfer and execution was 4.85 ms in the first performance run. [Run and segment comparisons](clusters/evidence/comparison.json)

All 339,968 grid cells contained the same lights in the validation run. The insertion order also varied when the shader ran twice on GPU0. On one frame with 108 lights, we rendered reflections three times from the same input image. Two renders used lists from GPU0 and the third used the lists from GPU1. All 3,686,400 RGBA16F pixels matched bit for bit, including the 1,778,470 pixels that the game pass changed. [Light-list checks](clusters/evidence/r1634-checked.json) · [Image check](clusters/evidence/r1638-color.json)

## Ray intersections for RT reflections

For a selected frame, GPU1 receives the current acceleration structures and the game's original rays. It can confirm when a ray misses all the geometry. For each confirmed miss, GPU0 sets an empty instance mask on the original trace call and runs the game's miss shader. GPU0 handles the remaining rays, materials and subsequent lighting. In this prototype the geometry, input rays and answers travel through system memory.

Sampling 1/16 of the ray grid yielded **24.27 FPS versus 28.74 FPS** on one card with the same instrumentation and Proton settings, a change of **−15.58%**. Performance fell 16.23% relative to the stock 28.97 FPS control. On five distinct benchmark frames GPU1 checked 505,702 rays and resolved 96,313 misses. For those five scenes, the serialized acceleration structures accounted for 986.7 MB of traffic, rays for 20.23 MB, and answers for 2.02 MB. The counters measure the sizes of files and buffers transferred through system memory. [Two-card performance run](intersections/evidence/sparse/qualification.json) · [Comparison with the stock game](evidence/intersections-sparse-to-native.json)

Each transfer took 0.87–1.27 s to prepare the snapshot and another 1.44–1.63 s from publishing the rays to receiving the worker's answer. A separate validation applied 32,061 replacements across two live frames. All 3,686,400 reflection pixels matched in all four RGBA16F components. [Pixel comparison](intersections/evidence/pixels/qualification.json)

We also tested the full grid of 1,843,200 potential rays on three selected frames. The same layer build delivered **28.79 FPS on one card and 25.59 FPS on two (−11.09%)**. GPU1 checked 5,291,349 launched rays, and GPU0 applied 650,488 answers (12.29%). Transfers and computation for the three frames took 2.31, 2.71 and 2.98 s, respectively. The full-grid and 1/16 tests transferred different numbers of scenes. In the full-grid validation, the game applied 355,672 replacements across two frames. All 14,745,600 color components matched the original. [Both modes and their controls](intersections/RESULTS.en.md) · [Full-grid pixel checks](intersections/evidence/full-pixels/qualification.json)

## Ray-traced sun shadows

These runs also enabled RT sun shadows. The stock single-card control delivered 28.63 FPS. The game uses four cascade calls and a separate screen-space mask pass. The selected cascade call took a median of 0.047 ms on GPU0 and the screen-space pass took 1.261 ms. The game uses these shadows on only part of the benchmark route. [GPU timestamps for the original pass](shadows/r1650-timing.json)

In the first performance pair, GPU1 checked 1,633 sun rays across six frames of the cascade pass. It returned 24 confirmed misses that the game used in place of its own traversal. Performance was **22.76 FPS versus 28.59 FPS on one card (−20.39%)** with identical Proton settings. The 99.9th-percentile frame time rose from 171 to 1,454 ms, and the longest frame from 378 to 1,687 ms. In a separate validation run all 23 accepted misses matched the original result. [Second GPU](shadows/r1678-evidence.json) · [Single-card control](shadows/r1679-evidence.json)

For the screen-space sun mask, GPU1 handled 34,273 of 165,721 sampled rays (20.68%). The game ran at **22.24 versus 28.55 FPS (−22.08%)**. On two cards, 11 frames took at least one second each and 16.51 s in total. Every single-card frame took less than one second. In six separate validation samples the game shader accepted 33,965 confirmed misses, all matching the reference. [Screen-space mask on GPU1](shadows/r1701-evidence.json) · [Single-card control](shadows/r1702-evidence.json)

In the last pair, GPU1 returned either the exact distance to an opaque occluder or a confirmed miss. In the performance run the game accepted 1,581 distances and 19 misses from 1,758 sampled rays. It ran at **22.62 versus 28.64 FPS (−21.01%)**. In a separate validation of the raw results, all 1,925 distances and 23 misses matched the game's answers bit for bit. All three sun-shadow pairs serialized the scene, staged it in system memory, and imported it on the second GPU. [Three paired comparisons](shadows/RESULTS.json) · [Frames and accepted values](shadows/r1704-evidence.json)

## Source data

The [run directories](runs/) contain original game reports, CDPR frame times, graphics settings before and after each run, telemetry from both cards, and the time the game wrote the frame data. The [45-run index](runs.json) maps each run to one of 29 experimental blocks and lists the SHA-256 of each file. The [observer logs](observers/) contain 650 event files, including work assignments and timestamps. Scene-loading paths retain their filenames, and the log uses a card label for the device identifier.

From the root of a clean clone, run `python3 cyberpunk-ssr/dlss-matrix/four-way/verify.py` to recalculate all FPS and p95 results. Then run `python3 cyberpunk-ssr/dlss-matrix/four-way/verify-pass-measurements.py` to verify the individual game passes. Both scripts use the Python standard library. [Split-selection shader](ssr/weighted.comp) · [Reflections and geometry](intersections/RESULTS.en.md) · [Light lists](clusters/REPORT.en.md) · [Sun shadows](shadows/README.en.md)

[Guide to the in-game SSR event logs](ssr/events/README.en.md)
