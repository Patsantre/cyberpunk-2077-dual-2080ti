# Faster screen-space reflections in Cyberpunk on two RTX 2080 Ti cards

[Русская версия](README.md)

On the Ledokol test rig, a modified Proton build lets two cards compute reflections for the same frame in Cyberpunk 2077. We reduced the data transferred between GPUs from **163.53 to 89.78 MB per frame**. We measured the result in the built-in benchmark at native 3840×2160, with the Ultra preset and Psycho screen-space reflections. Ray tracing, upscaling and frame generation were off. Both cards were 22 GiB RTX 2080 Ti boards, connected by an NVLink bridge and limited to 250 W each. [vkd3d-proton patch and first experiment](../README.en.md)

## Performance runs

We alternated modes. The optimized two-card configuration delivered 20.50–20.67 FPS across four runs with diagnostics disabled. It was **7.45% faster** than one card on stock Proton, **6.83% faster** than the earlier two-card configuration with full-texture transfers and **11.05% faster** than one card on the same modified Proton build.

| Mode | Complete runs | Average FPS | p95 frame time, ms | 1% low, FPS | Both boards, J/frame |
|---|---:|---:|---:|---:|---:|
| One card, stock Proton | 3 | 19.15 | 61.31 | 12.87 | 14.47 |
| One card, same modified Proton | 2 | 18.53 | 63.90 | 11.05 | 14.96 |
| Two cards, earlier full-texture transfers | 2 | 19.26 | 58.80 | 11.04 | 17.63 |
| Two cards, packed inputs and output | 4 | 20.57 | 55.76 | 12.58 | 16.44 |

The stock control used the original Proton Experimental DLL. All modes shared one local compilation fix for an unrelated shader. Diagnostic GPU timestamps and per-frame image comparisons were disabled for these runs.

For each mode, we divided total frames by total duration. For p95, we pooled the individual frame times from the selected runs. The 1% low is 1,000 divided by the mean time in milliseconds of the slowest 1% of frames. The optimized mode reduced p95 from 61.31 to 55.76 ms. Its slowest 1% yielded 12.58 FPS, compared with 12.87 on stock Proton. To estimate energy per frame, we sampled both boards' power roughly once per second, integrated power over time and divided by the frame count. This metric measures the two boards only. [All runs and hashes](runs.csv) · [Individual frame times](frames.csv)

![Rendered frame time along the built-in benchmark route](route.en.png)

Each point represents the median frame time over two seconds of the route. The line shows the median across runs in each mode. The band spans their range. The raw data and the 1% low capture occasional long frames.

## Where the time went

The game already divides screen-space reflections into two lists of 32×32 tiles. The vkd3d-proton patch isolates those Direct3D 12 calls. A Vulkan layer leaves the first list on GPU0 and dispatches the original game shader for the second list on GPU1. The first version sent the full input textures and returned two full-size planes for color and mask. GPU0 now packs the depth and surface data for just the tiles GPU1 needs. GPU1 reconstructs those pixels, computes reflections and sends the output back in tile order. CUDA peer-copy commands transfer the data through an intermediate buffer in video memory. The byte counts below come from the copy commands. The hardware NVLink traffic counters on this system report N/A.

| Direction | Full-texture transfer | Packed transfer |
|---|---:|---:|
| GPU0 → GPU1, inputs | 122.06 MB | 76.67 MB |
| GPU1 → GPU0, color and mask | 41.47 MB | 13.11 MB |

The buffer holds 2,560 tiles. GPU0 checks the list for the current frame. If it exceeds capacity, GPU0 executes the original second pass locally. We checked both branches on a captured frame. In a separate in-game run, we deliberately reduced the capacity to 32 tiles. The overhead of preparing the second GPU's work brought performance to 18.02 FPS.

| Diagnostic configuration | GPU0 preparation | GPU1 texture preparation | GPU1 output gathering | GPU0 wait | Full SSR section | FPS |
|---|---:|---:|---:|---:|---:|---:|
| Full-texture transfers | 2.77 | 3.66 | 1.19 | 2.29 | 25.76 | 19.32 |
| Selective reads on GPU0 | 1.38 | 3.58 | 1.17 | 2.19 | 24.38 | 19.73 |
| Selective reads and packed output | 1.35 | 3.65 | 0.07 | 1.54 | 23.27 | 20.21 |
| Packed inputs and output | 1.36 | 1.83 | 0.07 | 0.30 | 21.58 | 20.53 |
| Full-texture transfers, separate copy queue | 5.46 | 3.64 | 1.18 | 4.76 | 26.04 | 18.90 |

Times are in milliseconds, averaged over 11–12 hardware samples per configuration. The FPS column covers the whole run. Work on the two GPUs overlaps. In the optimized configuration the median time GPU0 spent waiting for the result was just 0.01 ms. Issuing copies on an additional GPU0 queue allowed 5.46 ms to overlap the main shader, but nearly doubled the time taken by the copy itself. [Sampled intervals from both GPUs](gpu-stages.csv)

## GPU clock settings

With both cards still capped at 250 W, we enabled PowerMizer mode 1 (prefer maximum performance). We ran two cards, then one card with the same patch, then two cards again. Results were **20.48, 18.59 and 20.54 FPS**, respectively. The two two-card runs yielded 20.51 FPS over their combined duration, compared with 20.57 in the usual mode 2. GPU1's median clock under load remained at 1,350 MHz. During single-card rendering, the idle second board drew about 71 W in mode 1 and 35 W in mode 2. Switching modes gave no gain in this series.

## Estimated performance limits

We added GPU timestamps around the game's two unmodified reflection passes on one card running modified Proton. Across 1,193 intervals, the first pass averaged **18.20 ms** and the second **7.67 ms**. The rest of the frame accounted for **28.23 ms**. The full measured interval was 54.09 ms, compared with 54.11 ms from the game's reported time. The remainder includes other GPU commands and waits, including the effect of the CPU. Both estimates below keep this remainder at its measured single-card value. [Per-frame timings of the original passes](native.csv)

* **21.54 FPS** with the existing two lists, assuming the second card is as fast as the first and data transfers take zero time. For each frame, we subtracted the shorter pass from the original frame time. GPU1 takes only the second pass, which averages 14.2% of the frame.
* **24.30 FPS** under ideal scheduling, where work from both lists can be divided equally between the GPUs by compute cost. Individual tiles vary in cost. In one captured frame, tiles in the first list cost 27% more on average than tiles in the second. Splitting work this way would require a different scheduler.

In a separate 4K frame capture at 250 W, we timed 6,903 RenderDoc events five times after warm-up. The two reflection passes took 27.49 and 9.11 ms. The most expensive remaining compute pass took 2.47 ms and wrote a 480×272×128 RGBA16F texture. Returning this entire 133.69 MB texture alone would take about 2.84 ms at the measured 47 GB/s. Offloading that pass would require reducing its output or moving its consumers with it. Summing median event times from a single frame replay gives a different quantity from the frame time in the live game. [Captured-frame profile](replay.json)

## Accuracy and stability

In a separate diagnostic build, we saved the game textures immediately after the first pass for three frames with nonempty workloads. We ran the second pass locally for reference. It changed a total of **3,770,505 pixels and 17,515,438 bytes**. We then restored the state from before that pass, merged the actual GPU1 output and compared both full textures. **All 124,416,000 of 124,416,000 bytes** of color and mask data matched. A separate control deliberately skipped the merge, and the check detected the difference. [Three in-game comparisons](correctness.json) · [Skipped-merge control on a captured frame](saved-frame-control.txt)

One repeat of the earlier full-texture configuration stopped on GPU0 with Xid 13 and VK_ERROR_DEVICE_LOST. The last pair recorded by the sampler was number 240. The game produced no final report, so the run has no FPS result. The log does not identify the failed command or the cause. This implementation depends on the game version, the specific shader and the driver. [Interrupted run](incomplete.json) · [NVIDIA Xid documentation](https://docs.nvidia.com/deploy/xid-errors/latest/analyzing-xid-catalog.html)

You or your agent can reproduce the calculations by running this command from this directory with Python 3 and its standard library.

```sh
python3 verify.py
```
