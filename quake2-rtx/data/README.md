# Quake II RTX timedemo measurements

Run `python3 summarize.py` to print the contents of `summary.csv`. Python 3.9 or later is sufficient.

- `runs.csv` identifies each 631-frame run, resolution, board power limit and renderer mode. `single` renders on GPU0. `split` shares each frame between GPU0 and GPU1. The engine printed `full_seconds` and `full_fps` at the end of the timedemo. This timer includes worker startup on the first frame in split mode.
- `frame-times.csv` gives the elapsed nanoseconds between two consecutive master presentation timestamps. An interval labelled 61 runs from frame 60 to frame 61. Warm FPS uses the 566 intervals ending on frames 61 through 630 after dropping 120, 121, 320 and 321 for diagnostic image capture.
- `gpu-telemetry.csv` contains per-board readings at approximately 250 ms intervals. The time origin for each run is master frame 60. Samples from frame 60 through 630 inclusive provide the mean board power and GPU utilization for that run. Peak temperatures cover the full pass.
- `summary.csv` takes the arithmetic mean across runs for FPS, power and utilization. Median and 95th-percentile frame times pool the warm intervals from all repetitions of that configuration. The power sum includes the readings from both boards in both modes.
