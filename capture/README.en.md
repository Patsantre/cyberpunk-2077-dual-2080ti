# 4K HEVC capture and frame generation

[Read in Russian](README.md)

Both source resolutions (1440p and 4K) and both processing paths (with and without frame generation) were built on the Linux/CUDA test rig. The checksums of all four compiled PTX modules matched those used for the measurements.

The game displays its output through Xorg on the first GPU. NvFBC captures the full desktop. For each source frame it receives, the external LSFG ×2 generator computes an intermediate frame. NVENC produces 3840×2160 NV12 HEVC at 60 Mbit/s with the P2 Ultra Low Latency preset. In all three external LSFG modes, the encoder runs on the first GPU.

| Program and mode | Processing | Transfer between GPUs |
|---|---|---|
| `stream single` | LSFG, scaling and NVENC on the first card | Local copies |
| `stream link` | LSFG and scaling on the second card, NVENC on the first | CUDA P2P in both directions |
| `stream ram` | Same division of work | Both directions through a pinned host buffer |
| `capture-native single` | Conversion and NVENC on the first card, frame generation off | Local copy |
| `capture-native dual` | Conversion and NVENC on the second card, frame generation off | A CUDA kernel on the first card writes into the second card’s memory |

Both programs upscale 2560×1440 input to 4K. The `uhd/` variant takes native 3840×2160 input, disables NvFBC resizing and checks that each BGRA capture is 33,177,600 bytes. The physical route in `link` mode depends on the hardware. Check for an NVLink bridge with `nvidia-smi topo -m` when reproducing the experiment.

## Building on Linux x86-64

The rig used Turing GPUs, an NVIDIA driver with CUDA, NVENC and working NvFBC, Xorg, nested Weston and a private LSFG entry point in lsfg-vk 1.0.0. The prototype’s library loader uses C++ symbols specific to that version. The build requires the CUDA Toolkit with `nvcc` and `compute_75` support, GCC/G++, Vulkan and Wayland headers, `wayland-protocols`, `wayland-scanner`, `pkg-config`, `dpkg-deb`, `patch`, `curl`, GNU coreutils and `tar`. The generator requires your own installation of Lossless Scaling. Set `LSFG_DLL_PATH` to point to its DLL if needed.

From the repository root, run the following commands.

```bash
cd capture
./stream/prepare-deps
./stream/rebuild
./native/build
./uhd/build
```

`prepare-deps` downloads public headers and verifies the SHA-256 of the lsfg-vk package. The 1440p builds go into `stream/` and `native/`. The 4K builds go into `uhd/compiled/stream/` and `uhd/compiled/native/`. The tested PCI addresses were `0000:03:00.0` and `0000:04:00.0`. Check yours with `lspci -D` and adjust the values if necessary, keeping all four hexadecimal digits of the domain.

```bash
export CAPTURE_RENDER_PCI=0000:03:00.0
export CAPTURE_SECOND_PCI=0000:04:00.0
# Example for a separate Steam library
# export LSFG_DLL_PATH="/absolute/path/to/Lossless Scaling/Lossless.dll"
```

## One run with external LSFG

Use the same user X11 session as the game. `DISPLAY` and the Xorg permissions must grant access to the first card’s screen. Start a nested Weston instance in a separate terminal. Its Wayland surface is used to initialize Vulkan.

```bash
DISPLAY=:0 weston --no-config --backend=x11 --shell=kiosk-shell.so --idle-time=0 \
  --socket=wayland-lsfg-bench --width=2560 --height=1440
```

Minimize the Weston window so Cyberpunk is visible during recording. Set the source resolution on both the desktop and the game. For the paired comparison, set the in-game cap to 30 FPS, disable in-game frame generation and run the same built-in scene. The example below runs from `capture/`.

```bash
out="$PWD/recordings/fg-gpu1"
mkdir -p "$out"
DISPLAY=:0 WAYLAND_DISPLAY=wayland-lsfg-bench ./stream/run-stream link 180 "$out/stream.hevc" \
  >"$out/frames.rows" 2>"$out/stream.log" &
capture_pid=$!
```

Wait for `READY` in the log, start the benchmark and let it reach the results screen. Capture stops 180 seconds after initialization. To stop early from the same terminal, run `kill -USR1 "$capture_pid"` followed by `wait "$capture_pid"`. The log will show `FINISHED`. Use a fresh output directory for each run because the program overwrites the output video. For the paired run, replace `link` with `single`. For the host-RAM control, use `ram`. With native 4K input, use `./uhd/compiled/stream/run-stream`. The separate Weston instance can keep its previous window size. NvFBC checks the actual source on Xorg.

## Recording without external LSFG

From `capture/`, choose an unused output directory. The binary loads `scale.ptx` from its working directory.

```bash
out="$PWD/recordings/native-gpu1"
mkdir -p "$out"
(cd native && DISPLAY=:0 ./capture-native dual 180 "$out/stream.hevc") \
  >"$out/frames.rows" 2>"$out/stream.log"
```

In `single` mode, the first card handles conversion and encoding. With native 4K input, launch `capture-native` from `uhd/compiled/native/`. Keep the same in-game FPS cap for both frame-generation-off runs. The published experiment used an uncapped frame rate.

For the separate configuration with frame generation **inside Proton**, run `source stream/game-layer-env` from `capture/` in the Bash shell that launches the game. The layer must be present in the game process’s environment. Run `capture-native single` in a separate terminal. The CDPR report gives the original render rate. The NVENC log and decoded HEVC stream measure the output after frame generation.

## Output files

`frames.rows` contains eight numbers per packet. With external LSFG, these are the packet number, original-frame capture time, output thread wake-up time, encoder entry time, packet-ready time, source frame number, phase (0 for intermediate, 1 for original) and packet size in bytes. In native mode, the index is followed by timestamps before capture, after capture, before submission to the encoder and when the packet is ready, then the NvFBC values `dwCurrentFrame` and `bIsNewFrame` and the packet size. Timestamps are in seconds on the game machine’s `CLOCK_MONOTONIC` clock. Save `stream.hevc`, `frames.rows` and `stream.log` with the corresponding `summary.json` and `frames.csv` from the in-game benchmark.

## Dependency sources

- The frame-generation interface and Vulkan layer implementation come from [PancakeTAS/lsfg-vk v1.0.0](https://github.com/PancakeTAS/lsfg-vk/tree/v1.0.0).
- The NVIDIA NvFBC header is taken from a pinned Sunshine revision. FFmpeg’s nv-codec-headers project provides the NVENC header. [Sunshine NvFBC header](https://github.com/LizardByte/Sunshine/blob/8c2d8cb3f60773c75269ed88f2f9ae1c21813f43/third-party/nvfbc/NvFBC.h) · [FFmpeg/nv-codec-headers](https://github.com/FFmpeg/nv-codec-headers/tree/n13.0.19.0)
- Install the DLL containing the frame-generation algorithm through Steam. The driver, game, DLL and external libraries are supplied by their respective authors. [Lossless Scaling on Steam](https://store.steampowered.com/app/993090/Lossless_Scaling/)
