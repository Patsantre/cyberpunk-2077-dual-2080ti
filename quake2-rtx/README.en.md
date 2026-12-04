# Quake II RTX on two RTX 2080 Ti cards

[Русская версия](README.md)

Two GPUs shared the ray tracing for a single game frame. In Quake II RTX 1.8.1 at **3840×2160 with a 250 W limit per card**, one RTX 2080 Ti delivered **23.69 FPS** and two delivered **29.03 FPS (+22.5%)** after startup. The two-card configuration was faster in all three paired runs. This directory contains the patch, the frame intervals and two images read back from GPU memory.

| Render resolution | Limit per card | Runs per mode | One card, FPS | Two cards, FPS | Change |
|---|---:|---:|---:|---:|---:|
| 1280×720 | 125 W | 2 | 141.29 | 135.10 | −4.4% |
| 3840×2160 | 125 W | 2 | 15.88 | 17.15 | +8.0% |
| 3840×2160 | 250 W | 3 | 23.69 | 29.03 | +22.5% |

At 4K and 250 W per card, p95 frame time fell from **45.79 to 36.49 ms**. Combined board power over the same interval rose from **279 to 473 W**, including the idle second card in the single-card measurement. Peak temperatures with both cards rendering reached 73 and 65 °C.

The game's timer covers the entire short demo. On the first frame, the main process waits for the second renderer to start. Including that wait, 631 frames at 4K and 250 W took **26.76 s on one card and 27.89 s on two** (23.59 and 22.63 FPS). [Summary](data/summary.csv) · [Individual runs](data/runs.csv)

![Frame 320 from the two-card Quake II RTX run at 1280×720](frame-320.png)

## How two cards render one frame

The driver on this system reports two Vulkan device groups, each containing one GPU, so the stock `sli 1` setting selected a single card. In the experimental build, the main process runs the game and sends the camera, objects, lights and particles for each frame to a second renderer. GPU0 traces the left half and GPU1 traces the right. Each side has a 32-pixel margin at the seam for spatial filters.

GPU1 sends its finished region back using Vulkan external memory and a CUDA peer copy. GPU0 assembles the frame, draws the interface and presents it. The right half occupies 16,588,800 bytes at 4K. The driver reports two NVLink connections between the cards (`NV2`). Per-link traffic counters report `N/A` on this rig. [Renderer patch](quake2-rtx-split.patch)

## Verify the result

From the `quake2-rtx` directory, the first command regenerates the summary using the Python 3.9+ standard library and should exit with code 0. The second command requires Pillow.

```sh
python3 data/summarize.py | diff -u data/summary.csv -
python3 pixel-check/check.py
```

For the first two-card 4K run at 250 W, we saved [the right half of frame 120 from GPU1 memory](pixel-check/gpu1-right.png) and [the same frame from GPU0 after assembly](pixel-check/presented.png). In a 1440×1080 rectangle outside the HUD, **all 1,555,200 RGB pixels matched**. The PNGs preserve the original channel values losslessly. The log for each of the three runs gives the region coordinates and checksums from both cards. [Results for all three checks](pixel-checks-4k.json)

In an interactive session on the `demo1` map, input in the main window moved the player about 218 game units along the X axis and turned the camera through 72°. The camera position and angles, frame number and object count matched between the renderers on all 718 frames of the session.

## Benchmark conditions

Two 22 GiB RTX 2080 Ti cards, Xeon E5-2697 v3, Ubuntu 24.04 and NVIDIA driver 595.99.02. The same binary ran in `single` and `split` modes. The built-in `q2demo1` demo runs on the `demo2` map. VSync and dynamic resolution were disabled, render scale was 100%, and exposure was fixed. Both renderers reported an internal resolution of 3840×2160 in every 4K run. The display output scaled the frame to 2560×1440.

For each 631-frame demo, FPS after warm-up used the same 566 intervals between frames 60 and 630. We excluded the intervals ending at frames 120, 121, 320 and 321, when diagnostic images were saved. Both GPUs were sampled approximately every 250 ms. [Frame intervals](data/frame-times.csv) · [GPU telemetry](data/gpu-telemetry.csv) · [Field definitions](data/README.md)

## Reproduce the experiment

The build targets Linux/X11 and two NVIDIA GPUs with Vulkan ray tracing and CUDA peer access. It requires a compiler, CMake, Ninja, SDL2 and zlib development headers, Vulkan, `glslangValidator`, the CUDA headers and the `libcuda` driver library. Use the game assets from an installed Linux copy of Quake II RTX. The interactive map also requires `baseq2/gamex86_64.so`.

```sh
git clone --branch v1.8.1 --recurse-submodules https://github.com/NVIDIA/Q2RTX.git source
git -C source apply ../quake2-rtx-split.patch
Q2RTX_GAME=/path/to/installed/quake2rtx ./prepare.sh
```

The main client uses the current `DISPLAY`. For GPU1, specify an X screen where its driver supports Vulkan presentation. The test rig used `:1.1`. The patch selects Vulkan devices 0 and 1. Use a separate output directory for each recorded run.

```sh
export Q2RTX_WORKER_DISPLAY=:1.1
./run.py --mode single --output out-single
./run.py --mode split --output out-split
./run.py --mode split --map demo1
```

The default window size is 1280×720. To reproduce the 4K runs, set the desktop to 3840×2160, apply the same power limit to both cards and run both modes with `Q2RTX_MASTER_FULLSCREEN=1` and the argument `--size 3840x2160`. The actual size is recorded in `master-frames.csv`. Restart the client before changing maps or resolution. Testing covered one demo and one interactive map.

The patch was prepared on December 2, 2026, against a specific revision of NVIDIA/Q2RTX v1.8.1. It changes device selection, ray tracing, scene transfer and frame assembly. Q2RTX is licensed under GPLv2. [Upstream revision](https://github.com/NVIDIA/Q2RTX/tree/2ab526ae3840a42f0e92a888d0384c8603d0d6ff) · [License and copyright](UPSTREAM-LICENSE.txt) · [Notices](UPSTREAM-NOTICE.txt)
