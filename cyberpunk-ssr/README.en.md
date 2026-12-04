# Cyberpunk 2077 on two RTX 2080 Ti cards with a modified Proton build

[Русская версия](README.md)

**Follow-up experiment.** Packing the transferred data raised the two-card result to **20.57 FPS**. One card averaged 19.15 FPS across three new runs with stock Proton. [Follow-up results, limits and raw data](pipeline/README.en.md)

On the Ledokol test rig, two RTX 2080 Ti cards computed screen-space reflections for the same frame. In the built-in benchmark, **average frame rate rose from 18.64 to 19.29 FPS (+3.48%)**. Both two-card runs returned 19.29 FPS. These figures apply to the scene and configuration tested.

## Five complete runs

Cyberpunk 2077 v2.5 ran at native 3840×2160 on the Ultra raster preset with screen-space reflections set to Psycho. Ray tracing, frame generation, upscaling, dynamic resolution and VSync were off. The Linux system had a Xeon E5-2697 v3 and two 22 GiB RTX 2080 Ti cards connected by an NVLink bridge. Each card had a 250 W power limit. The monitor displayed the scaled frame at 2560×1440.

| Run order | Mode | Frames | Average FPS | p95 frame time, ms ↓ | 1% low, FPS ↑ |
|---:|---|---:|---:|---:|---:|
| 1 | One card, stock Proton Experimental | 1,203 | 18.69 | 62.55 | 12.47 |
| 2 | Two cards, reflections split | 1,245 | 19.29 | 59.23 | 11.16 |
| 3 | One card, modified Proton | 1,195 | 18.54 | 64.25 | 10.75 |
| 4 | Two cards, reflections split | 1,244 | 19.29 | 58.14 | 11.84 |
| 5 | One card, stock Proton Experimental | 1,197 | 18.59 | 63.35 | 12.07 |

For each mode, we divided the total number of frames by the total duration of its runs. Two cards were **4.02% faster** than one card using the same patch. The two-card configuration improved p95 frame time, though its slowest 1% of frames took longer than on stock Proton. Median power on the second card rose from 34–35 W to 94 W at about 30% utilization. The first card drew a median of about 244–245 W in all modes. An earlier, separate run with stock Proton returned 19.21 FPS. All compared modes used the same game settings and the same local compilation fix for an unrelated shader. [Five-run dataset](data/runs.csv) · [Per-frame times](data/frame-times.csv) · [Telemetry from both cards](data/gpu-samples.csv)

## How the cards split reflections

We modified **vkd3d-proton**, the Proton component that translates Direct3D 12 commands to Vulkan. The game builds two lists of screen tiles for reflections and dispatches the same shader twice in sequence using two `ExecuteIndirect` commands. The patch isolates those calls in separate command buffers. An experimental Vulkan layer transfers the data, dispatches the shader on the second card and merges the result. [vkd3d-proton patch](vkd3d-proton-ssr.patch) · [Upstream vkd3d-proton revision](https://github.com/HansKristian-Work/vkd3d-proton/tree/30b0eb9bc12dc9f40e1a33a2be8c87cf0846447b)

The first card handles one list. The second uses the same game shader to process the other and returns the reflection color and mask before post-processing. The transfer uses CUDA peer copies with an intermediate buffer in video memory. Adding that buffer reduced the median time to return 41.47 MB from 7.45 to 1.42 ms in a separate transfer test.

## Checking the output

In three frames of a separate diagnostic run, we compared both full textures after the merge with the result computed on the first card using the same inputs. **All 124,416,000 bytes** of reflection color and mask matched, including the regions processed only by the first card. This additional run measured correctness. The performance results come from the five runs above. [Three in-game comparisons](data/merge-checks.tsv)

To recalculate the results from the published data, run this command from the repository root with Python 3.

```sh
python3 cyberpunk-ssr/data/verify.py
```
