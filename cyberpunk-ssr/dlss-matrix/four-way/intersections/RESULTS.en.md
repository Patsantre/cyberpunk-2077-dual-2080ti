# Testing ray intersections for reflections on two RTX 2080 Ti cards

[Read in Russian](RESULTS.md)

We ran Cyberpunk 2077 2.5's built-in benchmark on Ledokol at 3840 × 2160 with DLSS Quality and RT reflections. Each card had a 250 W limit. The GPU on PCI 03 rendered the game. The GPU on PCI 04 received the exact rays from the first trace against the main scene acceleration structure in the 1280 × 1440 reflection pass. When it confirmed a geometric miss, GPU0 could set the instance mask to 0 and run the original miss shader. GPU0 handled potential hits, transparency, and subsequent shading.

| Work sent to GPU1 | One card, FPS | Two cards, FPS | Change | Replacements / rays checked |
|---|---:|---:|---:|---:|
| Every fourth column of every fourth row on five frames | 28.745 | 24.265 | −15.58% | 96,313 / 505,702 |
| Full 1280 × 1440 grid on three frames | 28.786 | 25.594 | −11.09% | 650,488 / 5,291,349 |

Each FPS figure represents one full benchmark run. Each control used the same patched build and ran the original trace on PCI 03. A fresh stock control with the same graphics settings gave 28.968 FPS. The graphics profiles matched byte for byte. PCI 04 processed 5 of 1,889 game frames in the first mode and 3 of 1,858 in the second. The game used its normal renderer between those events. Event frequency, packet size, and the way GPU1's worker read the file differed between modes. Each FPS change describes the full configuration tested. [1/16 control](evidence/sparse-control/qualification.json) · [GPU1, 1/16](evidence/sparse/qualification.json) · [Full-grid control](evidence/full-control/qualification.json) · [GPU1, full grid](evidence/full-grid/qualification.json) · [Stock control r1606](../evidence/rtssrrton.json)

## Verifying the returned results

In a separate in-game run, r1620, GPU1 checked 226,197 rays from two different frames. For all 35,303 confirmed geometric misses, the original trace on PCI 03 returned the game's normal miss value. Before applying the mask, GPU0 checked for bitwise equality of the three origin coordinates, the three direction coordinates, and both ray bounds. The in-game comparisons recorded no input mismatches. The validation directory contains the raw GPU1 answers and checksums of their binary representation. [Validation run](evidence/proof/qualification.json) · [Raw answers for the first frame](evidence/proof/answers-160.csv.gz)

In r1625 we compared a 1280 × 1440 region of the actual reflection image in each of two frames. The game applied 13,472 and 18,589 answers from PCI 04. After applying the confirmed misses, all 14,745,600 RGBA16F components matched the corresponding stock frame byte for byte. This diagnostic rendered the reflections twice, which can increment priority counters twice for some rays that hit geometry. In performance runs each such hit shader executes along the original path. [Image comparison and checksums](evidence/pixels/qualification.json) · [Shader write checks](evidence/shader-effects.json)

In r1629 we repeated the comparison for the full grid. GPU1 checked 1,837,575 and 1,832,834 rays on the two frames. GPU0 applied 74,151 and 281,521 miss answers. All 3,686,400 pixels and 14,745,600 RGBA16F components checked matched byte for byte. The original and modified image hashes also matched on each frame, with values of `d17c9b6d98b64adb` and `21136df221598775`. The comparison covers the output texture of this reflection pass. [In-game validation](evidence/full-pixels/qualification.json) · [Per-ray GPU1 answers](evidence/full-pixels/) · [Recalculation and checksums](evidence/full-pixels/verified-returns.json)

## Where the time went within a frame

At every event, the implementation serializes the live top-level acceleration structure (TLAS) and all its bottom-level acceleration structures (BLAS), transfers them through system memory, and creates a new Vulkan context with local acceleration structures on PCI 04. Over the three full-grid events, scene archives totaled 559.21 MB, ray packets 211.65 MB, and returned miss flags 21.17 MB. The five events in 1/16 mode transferred 986.70 MB of geometry, 20.23 MB of rays, and 2.02 MB of answers.

| Full-grid timings, ms | Call 80 | Call 240 | Call 400 |
|---|---:|---:|---:|
| Original command prefix submitted to snapshot ready on PCI 03 | 804 | 1,105 | 1,434 |
| Ray-generation shader prefix, ray readback, and host packet write | 210 | 189 | 152 |
| Worker startup, geometry import, RT queries, and answer write | 1,081 | 1,148 | 1,161 |
| Worker exit and installation of result | 170 | 194 | 168 |
| Resume on PCI 03 and confirm application | 43 | 72 | 67 |
| Total | 2,308 | 2,708 | 2,982 |

We reconstructed these intervals from the timestamps at which the game and worker made their files available. Standalone GPU kernel time was outside the scope of these measurements. The data include all 505,702 and 5,291,349 binary answers from the two performance modes. We checked packet lengths and counts of returned ones against both cards' logs. [Timestamps](evidence/full-grid/timing.json) · [Full-grid answer verification](evidence/full-grid/verified-returns.json) · [1/16 answer verification](evidence/sparse/verified-returns.json)

Keeping a persistent copy of the BLAS on GPU1 and using explicit peer-to-peer transfers could reduce traffic. Across four snapshots of the same game process, taken 100 heavy RT dispatches apart, 64–74% of the BLAS bytes could have been reused. In-game performance for this variant remains unmeasured. [BLAS snapshot comparison](evidence/delta/r1621-blas-delta.json)

[How to decode the per-ray answer files](evidence/README.en.md)
