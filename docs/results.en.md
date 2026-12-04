# Benchmark method and results

[Read in Russian](results.md)

The test rig used a Xeon E5-2697 v3 and two RTX 2080 Ti cards with 22 GiB each, limited to 125 W per card. Each GPU had a 32 GiB ReBAR aperture in every run. Both NVLink links were active. The software versions were NVIDIA driver 595.99.02, Cyberpunk 2077 Steam build 26161058 and Proton Experimental build 26920586. The game used the shader compiler workaround already configured on the rig. [Game setup](../game/README.en.md)

Each run used Cyberpunk’s built-in `-benchmark` scene, lasting about 64 seconds. The first GPU rendered the entire 3D scene. CDPR reported the graphics preset as Custom, with low quality and low crowd density. Ray tracing, dynamic resolution, in-game upscaling and built-in frame generation were disabled. The game ran in SDR. Runs with external LSFG used an in-game 30 FPS cap. The uncapped rendering comparison had frame generation disabled. A separate Proton prefix allowed changes to test settings without affecting the user’s saves.

External LSFG ran in ×2 Performance mode with Flow Scale set to 0.5. In the four main runs, the order was first card → second card → second card → first card. Capture ran on GPU0. Depending on the configuration, either GPU0 or GPU1 computed the intermediate frame. GPU0 encoded both configurations. In the host-RAM control, both transfers used a pinned host buffer. A separate series with frame generation disabled moved 1440p-to-4K upscaling and NVENC to the second card. Encoding there removed the need to return the finished uncompressed frame to the first card. The output was 3840×2160 NV12 HEVC with a low-latency profile, a target bitrate of 60 Mbit/s and no B-frames.

For native 4K, the CDPR report, X11 game window and NvFBC capture buffer all measured 3840×2160. With resizing disabled, the BGRA buffer was 33,177,600 bytes. The driver downscaled the desktop to 2560×1440 for physical display. The measured endpoint was the time the HEVC packet became ready on the test rig. Mouse-to-TV latency was not measured in the automated scene.

## Reading the tables

Engine FPS uses the frame count and duration of the full CDPR run. Stream metrics use the same 50 seconds of camera movement in each run. The host’s monotonic clock recorded when each packet became ready. The checks covered 17 full HEVC recordings with 84,519 frames and 8,674,524,337 bytes. Frame order and packet sizes were checked against the encoder logs. Three reference images from each run confirmed the same camera sequence. [Recording manifest](../data/recordings-manifest.json)

A distinct image update is counted when the mean absolute luma change exceeds one level out of 255 in at least one of four patches of the decoded frame after downscaling to 320×180. The raw results also include thresholds of 0.25 and 2. This measure depends on motion and contrast in the scene. A separate measurement tracks moving features across original–intermediate–original frame triplets.

The p95 interval is the time within which 95% of consecutive events occurred. Lower values indicate more even delivery. The 1% low is the reciprocal of the mean interval for the slowest 1% of frames. Ranges give the minimum and maximum across independent runs. Power is the sum for both GPUs, including the second card when idle.

## Native 2560×1440, 3840×2160 stream

| Mode | Runs | Engine FPS | Packets/s | Distinct image updates/s | p95 packet interval (ms) | p95 image update interval (ms) | Both GPUs (W) |
|:--|--:|--:|--:|--:|--:|--:|--:|
| One GPU, plain rendering without capture | 2 | 72.38–73.82 | — | — | — | — | 156–157 |
| One GPU, 30 FPS cap, no capture | 1 | 29.93 | — | — | — | — | 106 |
| External LSFG ×2 on GPU0 | 2 | 29.88–29.91 | 59.68–59.78 | 54.99–55.26 | 24.38–25.09 | 32.65–33.42 | 148–149 |
| External LSFG ×2 on GPU1, NVLink | 2 | 29.93 | 59.79–59.85 | 56.79–57.69 | 17.88–18.42 | 20.22–29.17 | 184–185 |
| External LSFG ×2 on GPU1, host RAM | 2 | 29.94 | 59.86–59.87 | 57.58–58.15 | 19.83–19.84 | 20.83–22.12 | 187 |
| LSFG inside Proton on GPU0, uncapped | 2 | 29.97–29.98 | 59.95 | 59.85 | 19.02–19.06 | 19.03–19.08 | 153 |

## 4K encoding on either GPU with frame generation disabled

| Mode | Runs | Engine FPS | Packets/s | Distinct image updates/s | median capture-to-packet latency (ms) | Both GPUs (W) |
|:--|--:|--:|--:|--:|--:|--:|
| Upscaling and NVENC on GPU0 | 2 | 69.42–69.50 | 59.92 | 59.74–59.80 | 15.56–15.62 | 156–157 |
| Upscaling and NVENC on GPU1 over NVLink | 2 | 69.64–69.86 | 59.95 | 59.75–59.77 | 11.52–11.54 | 208–209 |

## Native 3840×2160, 3840×2160 stream

| Mode | Runs | Engine FPS | Packets/s | Distinct image updates/s | p95 packet interval (ms) | p95 image update interval (ms) | Both GPUs (W) |
|:--|--:|--:|--:|--:|--:|--:|--:|
| Plain rendering, no capture | 1 | 47.61 | — | — | — | — | 156 |
| Plain rendering and capture on GPU0 | 1 | 41.66 | 41.82 | 41.76 | 34.04 | 34.07 | 156 |
| External LSFG ×2 on GPU0 | 2 | 29.91–29.92 | 59.59–59.73 | 53.47–53.59 | 24.04–25.11 | 40.49–42.33 | 154 |
| External LSFG ×2 on GPU1, NVLink | 2 | 29.93–29.94 | 59.84–59.85 | 58.73–59.15 | 19.23–20.00 | 19.51–20.40 | 195–196 |

## Render queue depth and resolution

| Queue depth | Runs | FPS | 1% low (FPS) | p95 frame time (ms) |
|:--|--:|--:|--:|--:|
| 1 | 2 | 61.74–61.82 | 36.86–38.26 | 19.08–19.12 |
| 2 | 1 | 73.26 | 46.02 | 16.21 |
| 3 | 1 | 72.08 | 42.19 | 16.33 |
| 4 | 1 | 72.23 | 43.07 | 16.56 |
| 5 | 1 | 72.27 | 45.04 | 16.43 |

| Resolution | Runs | FPS | 1% low (FPS) | p95 frame time (ms) |
|:--|--:|--:|--:|--:|
| 2560×1440 | 2 | 72.38–73.82 | 43.50–45.65 | 16.36–16.51 |
| 2304×1296 | 1 | 76.47 | 43.51 | 16.47 |
| 2048×1152 | 1 | 78.57 | 44.98 | 16.36 |
| 1920×1080 | 1 | 79.83 | 45.01 | 16.28 |
| 1600×900 | 1 | 79.94 | 46.82 | 16.19 |
| 1280×720 | 1 | 79.72 | 46.08 | 16.22 |
| 960×540 | 1 | 79.86 | 47.47 | 16.17 |

## Verifying the hardware transfer path

A separate diagnostic run used Nsight Systems to sample TU10x hardware counters. Each transfer path was checked during a three-second window of camera movement. With external LSFG using the bridge, GPU0’s NVLink user-data counters peaked at 53% receive and 32% transmit. With transfers routed through host RAM, all NVLink user-data counters on both GPUs stayed at zero. When upscaling and NVENC moved to GPU1, GPU0’s NVLink user-data transmit counter reached 28%. The profiler was disabled for the benchmark series. [Hardware counters and measurement windows](../data/hardware-counters.json)

Reducing the VKD3D queue to one frame lowered engine FPS to 61.74–61.82. Queue depths of two to five gave 72.08–73.26 FPS. The verified 1920×1080, 1600×900, 1280×720 and 960×540 configurations all fell in a narrow band around 80 FPS. A run that requested 960×540 but actually used 1024×768 was retained as a diagnostic. In the scored repeat, the Xorg desktop, game window and CDPR report all agreed on the resolution.
