# Running the game benchmark

[Read in Russian](README.md)

The measurements used Cyberpunk 2077 version 2.5 (Steam build 26161058), Proton Experimental (build 26920586) and NVIDIA driver 595.99.02. The test rig used a local override for one shader so that this version of the game would start reliably. The SPIR-V SHA-256 was `b89cdcc4731b572b51c9e66b14c4ad39e0a13799c552bd2db768597609e53818`. Whether other combinations of Proton and the driver require this workaround was not tested.

1. Launch the game once to create `UserSettings.json`. In the Proton prefix, it lives under `pfx/drive_c/users/steamuser/AppData/Local/CD Projekt Red/Cyberpunk 2077/`. The experiments used a separate copy of the prefix.
2. In the starting profile, select borderless windowed mode, turn VSync off and enable NVIDIA Reflex. Apply the same settings to a copy of the profile for all configurations being compared. The example below prepares the main 4K test. The script creates a new file. Copy it to the test prefix under the name `UserSettings.json`. For rendering without frame generation and for LSFG inside Proton, use `--cap 0`.
3. Set the X11 desktop and game window to match the requested resolution. For a 4K input, the test checked `renderWidth/renderHeight` in the CDPR report, game window geometry and the original 33,177,600-byte NvFBC BGRA buffer. The rig’s physical HDMI output ran at 2560×1440.
4. Start external capture in the desired mode and wait for `READY`. Launch the game with `-benchmark` to run the built-in scene. The first card rendered the game in all scored runs. Perform a warm-up, then two runs per configuration in A–B–B–A order. After each run, save `summary.json` and `frames.csv` from `Documents/CD Projekt Red/Cyberpunk 2077/benchmarkResults/benchmark_*` in the test prefix.
5. On the same monotonic clock, record when the completed `summary.json` appears and when each packet becomes ready. The stream comparison used the 50 seconds starting 56 seconds and ending six seconds before the report completed. Check reference frames to confirm that this window falls entirely within the scene. Verify the resolution, upscaling and RT flags, and FPS cap against the game report.

```sh
python3 game/prepare_settings.py UserSettings.json UserSettings.test.json --resolution 3840x2160 --cap 30
```

The graphics settings were exported from the test rig. Native 1440p corresponds to `2560x1440`. The render queue test varied `VKD3D_SWAPCHAIN_LATENCY_FRAMES` from 1 to 5, with the FPS cap and capture disabled. [Game settings](../data/settings-1440p.json) · [Capture build and commands](../capture/README.en.md)
