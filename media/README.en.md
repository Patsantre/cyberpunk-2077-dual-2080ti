# Video samples and decoding checks

[Read in Russian](README.md)

The six-second side-by-side comparison shows the same section of the built-in scene rendered at 1440p with 4K output. The left side shows the first run with external LSFG on GPU0. The right shows the first run with LSFG on GPU1 over NVLink. Each side was placed on a 60 Hz timeline using its own packet-ready timestamps. The English-captioned presentation copy was downscaled and re-encoded in H.264. [Side-by-side video](comparison-1440p.en.mp4)

For timing and decoded-image checks, download the original HEVC samples. Both start with an independently decodable frame. They contain original 3840×2160 packets cut from the camera sequence at around 24–30 seconds. The lead-in to each sample is required for decoding. In `sample.rows`, frame and source-pair numbers are relative to the start of the clip. Timestamps retain their original values. [Download the HEVC samples](https://github.com/Patsantre/cyberpunk-2077-dual-2080ti/releases/download/samples-v1/hevc-samples-1440p.zip) · [Archive and file SHA-256 hashes, sample boundaries and reference values](hevc-samples.json)

After installing the Python dependencies, FFmpeg and FFprobe, run these commands from the repository root.

```sh
unzip hevc-samples-1440p.zip -d samples
python3 analysis/stream_metrics.py samples/fg-b1/sample.rows samples/fg-b1/sample.hevc \
  --layout x2 --start 9116.404467532851 --end 9122.404467532851 > sample-result.json
python3 -c 'import json; print(json.load(open("sample-result.json"))["decoded_changed_by_patch_mae"]["1.0"]["fps_between_first_and_last"])'
```

For GPU1 this short segment gives 59.781 distinct image updates per second. The main table uses 50 seconds from each of the two runs with this configuration. [Results for the full recordings](../data/series.csv)

Game footage belongs to CD PROJEKT RED and the respective rights holders. This is an unofficial project and is not endorsed by CD PROJEKT RED. [Fan content guidelines](https://www.cdprojektred.com/en/fan-content)
