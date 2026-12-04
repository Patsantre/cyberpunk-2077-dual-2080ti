# Ray-traced sun shadows in Cyberpunk 2077

[Read in Russian](README.md)

This profile enables RT reflections and RT sun shadows. A single setting, `RayTracedSunShadows`, differs from the original graphics profile. Both 2080 Ti cards have a 250 W power limit. Control run r1651 delivered 28.629 FPS with a p95 frame time of 44.17 ms over 64.830 s and 1,856 frames. The validator checked the settings against both the profile files and the game's own report.

In diagnostic run r1650, 589 of the 1,833 observed presents inside the CDPR window, trimmed by one second at each end, contained both types of sun-shadow RT calls. We used GPU timestamps to measure each pass.

| Original pass | Calls | GPU timing samples | Median per call, ms | Estimated total per benchmark present, ms |
|---|---:|---:|---:|---:|
| Screen-space sun-shadow mask | 589 | 84 | 1.261 | 0.415 |
| Four shadow cascades | 2,356 | 336 | 0.047 | 0.070 |
| Heavy RT reflection call | 589 | 84 | 9.611 | 3.049 |
| Light RT reflection call | 589 | 84 | 0.185 | 0.064 |

The estimate uses the mean duration of a call and its observed frequency. GPU execution can overlap other frame stages.

## How the offload works

The primary GPU runs the original coordinate calculations and selects up to one pixel per 8 × 8 grid cell. It saves the actual ray origin, direction, Tmin, Tmax, mask and flags. The second card, at PCI 0000:04:00.0, receives the frame's geometry and runs a hardware ray query. If a ray intersects any potentially visible geometry, the primary GPU handles that pixel with the game's original shaders. For a confirmed miss, the game's ray-generation shader receives the original miss payload of 10,000 and writes to `shadowCascadeImage` or `shadowMaskImage` as usual.

In `proof` mode the primary GPU also traces all original rays and checks the original float payload for each miss the second GPU confirms. In `prod` mode it defers the selected rays and calls the original trace only for unconfirmed answers. For each accepted value, the original ray-generation shader records it in the `applied` counter. In repeat mode the application records the SHA-256 of the serialized TLAS and each BLAS, together with its size and original buffer device address (BDA).

## Verification data

The [GPU timings](r1650-timing.json), [three paired comparisons](RESULTS.json) and [per-ray GPU1 answers](events/README.en.md) let readers distinguish transfer overhead from total frame time. For validation run r1706 the answer files contain the 32-bit GPU1 word, the original 32-bit GPU0 word, and a flag indicating whether the game shader accepted the answer.

## First in-game test on both physical GPUs

In r1677 the game layer paused the command buffer six times immediately after building the current scene. Each time it selected one sun-shadow cascade and every eighth pixel on both axes. All six transfers occurred inside the CDPR benchmark interval. Of the 1,673 rays the game launched, 23 returned a miss on the original path. GPU1 confirmed all 23, and GPU0 verified the payloads and applied all 23 answers. The six samples had 1, 0, 8, 14, 0 and 0 accepted pixels, respectively. Each pixel retained the game's normal shadow processing after the trace.

Validation run r1677 delivered 22.478 FPS over 81.278 s and 1,827 frames. The p95 frame time was 44.50 ms, p99.9 reached 1,587.18 ms, and one frame took 1,699.69 ms. From completion of the ray-array write to publication of the PCI 04 result took 1.24–1.52 s per sample. From command recording to confirmation of the repeated GPU pass took 2.43–3.06 s. This run includes the reference trace on GPU0.

| Consecutive samples | Unchanged BLAS at the same address | All BLAS in the second sample | Share of bytes unchanged |
|---|---:|---:|---:|
| 120 → 360 | 4,949 | 5,591 | 84.3% |
| 360 → 600 | 4,998 | 5,587 | 82.8% |
| 600 → 840 | 4,970 | 5,617 | 82.7% |
| 840 → 1080 | 4,845 | 5,967 | 67.2% |
| 1080 → 1320 | 4,887 | 6,208 | 65.8% |

The TLAS hash changed in all five comparisons. To identify unchanged BLAS, we compared address, size and SHA-256 of the entire serialized structure. The [verification script](../verify-pass-measurements.py) checks the saved GPU1 answers, the original GPU0 words and the acceptance flag for each r1706 ray. It also reproduces the sample counts and median sun-shadow pass timings.

## Exact distances and the screen-space mask

In r1706 the second card computed the distance to the nearest opaque triangle. An additional pass ruled out any potentially closer geometry, axis-aligned bounding boxes (AABBs), and candidates at nearly the same distance. The game's closest-hit shader sometimes increments a BLAS priority counter. We offloaded only the cases in which a check on `instanceCustomIndex` ruled out this side effect.

Of 2,095 sampled rays, GPU1 computed 1,925 distances and confirmed 23 misses. The game accepted 1,948 answers (92.98%). There were 1,759 distinct original floating-point distance values, ranging from 0.008994 to 315.522 with a median of 25.463, in game ray units. We checked all 2,095 pairs of raw values and their acceptance bits on the Mac. Every accepted answer matched bit for bit.

In the r1700 screen-space mask, the original trace returned 39,510 misses from 173,727 sampled rays. The second card confirmed 33,965 of these. All matched the reference and the game accepted them. The first card handled the remaining rays. All recorded rays had mask 36 and flags 16. None of the six samples invoked the hard-shadow branch with flags 28.

With the same Proton settings, `debug_utils,one_time_submit`, the performance run that transferred only confirmed cascade misses gave 22.762 FPS (r1678) versus 28.591 FPS on one card (r1679), a change of −20.39%. The first card consumed 24 answers from 1,633 sampled rays. The p99.9 frame times were 1,453.96 and 170.74 ms, respectively, and the longest frames took 1,686.63 and 377.56 ms.

## Three paired in-game measurements

Each GPU1 run was followed by its own single-card control using identical game settings, Proton settings and power limits. In each test the second card processed six samples within the benchmark. The ray counts in the table refer to those samples.

| Work performed on the second card | Two cards, FPS | One card, FPS | Change | Rays accepted / sampled | Frames ≥1 s, two / one card |
|---|---:|---:|---:|---:|---:|
| Misses in the sun-shadow cascades | 22.762 | 28.591 | −20.39% | 24 / 1,633 | 10 / 0 |
| Misses in the screen-space sun mask | 22.243 | 28.546 | −22.08% | 34,273 / 165,721 | 11 / 0 |
| Distances to opaque triangles and misses in the cascades | 22.623 | 28.641 | −21.01% | 1,600 / 1,758 | 11 / 0 |

In the exact-distance performance run, GPU0 accepted 1,581 distances and 19 misses. The TLAS changed in every one of the 30 pairs of consecutive snapshots. Across all six two-card game runs, 74.34% of the total BLAS bytes at the same BDAs were byte-for-byte identical. For individual pairs of samples, the share ranged from 61.97% to 86.84%. In this prototype, both cards processed a full snapshot through system memory every time.
