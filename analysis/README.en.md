# Verifying the results

[Read in Russian](README.md)

Run the verification script from the repository root on a machine with Python.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 analysis/verify.py
```

The script recalculates the engine frame rate and frame-time distribution for 37 CDPR benchmark runs. For the 17 recorded streams, it reprocesses 84,519 encoder log entries, compares packet sizes against the manifest and checks the summary columns in `data/series.csv`, including GPU telemetry. The complete HEVC recordings total 8,674,524,337 bytes. The repository includes per-frame timings, checksums and the results from decoding the originals. To recalculate image changes from pixels, you need the corresponding full recordings. The video in `media/` is a short illustration.

To recalculate a single run or rebuild the complete summary, use one of these commands.

```sh
python3 analysis/game_metrics.py data/runs/uhd-fg-b1
python3 analysis/series.py data/runs --gpu-csv data/gpu.csv > /tmp/cyberpunk-series.csv
```

`game_metrics.py` checks the frame count in `frames.csv` against `summary.json`. Average engine FPS is the number of frames divided by the full run duration reported by CDPR. The script also sums the published, rounded frame intervals and reports how far that sum differs from the run duration. The difference was about 0.012 seconds for the two `fg-loc*` runs.

## Analyzing your own recording

You need FFmpeg and FFprobe on your PATH, a full HEVC stream without B-frames and the eight timing columns from the same run. The `--events` option selects a 50-second window ending six seconds before `summary_json_complete`. All timestamps are in seconds on the capture machine’s monotonic clock.

```sh
python3 analysis/stream_metrics.py my-run/frames.rows my-run/stream.hevc \
  --layout x2 --events my-run/events.json > my-run/stream.json
```

Here, `my-run/` is the directory containing your inputs. To select the window manually, replace `--events my-run/events.json` with `--start T0 --end T1`. Use `x2` for the external generator, where intermediate and original frames alternate. Use `native` when capturing the finished image, including output from LSFG running inside Proton.

The decoder first compares HEVC packet sizes with the log, checks frame order and calculates the SHA-256 of the recording. It then measures three quantities within the selected window.

- The rate at which NVENC packets become ready, using the encoder timestamps.
- The rate of distinct image updates after decoding and downscaling to 320×180. An update counts when the mean absolute difference in luma exceeds the threshold in at least one of four 64×16 patches. The main threshold is 1 level out of 255. Results are also reported for 0.25 and 2.
- For external LSFG, the position of moving features in original–intermediate–original triplets. A fraction near 0.5 corresponds to a feature halfway between its positions in the originals.

Each rate is the number of intervals between the selected events divided by the elapsed time from the first event to the last. The p95 is the 95th percentile of intervals between consecutive events of the same type. The 1% low is the reciprocal of the mean of the slowest 1% of intervals, expressed in seconds. Capture-to-packet latency ends when the packet becomes available on the encoding machine.
