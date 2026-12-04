# Building the local-light grid on the second RTX 2080 Ti

[Read in Russian](REPORT.md)

**Average performance in Cyberpunk 2077 fell from 28.97 FPS on one card to 27.89 FPS on two (−3.73%).** GPU1 built the game's light grid for RT reflections. The difference appeared 39 seconds into the scene, when the game started calling this pass. Between 40 and 64 s, mean frame time rose by 4.12 ms. We measured two independent runs per configuration. [Pooled data](evidence/comparison.json)

| Metric | One RTX 2080 Ti | Grid on the second RTX 2080 Ti |
|---|---:|---:|
| FPS in individual runs | 28.9684 and 28.9678 | 27.9303 and 27.8473 |
| Average FPS over the full scene | 28.97 | 27.89 |
| p95 frame time | 42.64 ms | 46.60 ms |
| 1% low | 11.40 FPS | 9.05 FPS |
| 2–35 s | 31.52 FPS | 31.43 FPS (−0.30%) |
| 40–64 s | 25.69 FPS | 23.23 FPS (−9.56%) |

The graphics settings files were byte-for-byte identical in all four runs. We used 3840 × 2160, DLSS Quality, RT reflections on, and frame generation off. For each configuration, we divided the total frame count by the combined duration of both official CDPR measurements. Percentiles and 1% lows use the pooled frame times. [First control](evidence/r1606-control.json) · [Second control](evidence/r1680-control.json)

## Transfer path and cost

Across the two full runs the layer intercepted 600 and 577 original calls, respectively. The worker on PCI 04:00.0 executed all 1,177. For every command, the layer resolved the resource bindings and skipped the original call on GPU0. Of these commands, 1,175 completed inside the official CDPR windows and two completed just after their respective boundaries. Trimming one second from each end leaves 1,129 completions. For the 16 ray-tracing commands we checked, the consumer's `VkBuffer` and offset matched the destination where we wrote the result. The 1 MiB readback matched byte for byte in all 16 cases.

Each call transferred 8,192 bytes of light data and 32 bytes of parameters. The 1 MiB return transfer used mapped host memory and a Unix socket. The median time from request to result was 4.85 and 4.83 ms in the two runs. Within that interval, the median time from submission on the second Vulkan queue to availability of the host copy was 1.59 ms in both runs. During the active interval of the first run, the second card's median clock was 300 MHz and median utilization was 4%, with a 250 W power limit. [First offload run](evidence/r1635-full.json) · [Repeat](evidence/r1636-repeat.json)

## Light-list membership and ordering

In r1634 the game produced 83 three-way comparisons. List membership matched across all 339,968 cells, covering 953,455 light assignments. No cell reached the limit of 63 entries. The order of light IDs differed between GPU0 and GPU1 in 45,810 cells. Two successive executions on GPU0 also produced different orders in 46,019 cells. In all 83 samples, the data read back on GPU0 matched the buffer received from PCI 04:00.0 byte for byte. All 83 samples fell inside the official CDPR window, and 80 remained after trimming one second from each end. [r1634 validation](evidence/r1634-checked.json)

## In-game reflection color

On the 400th grid dispatch in r1638 there were 108 lights and 13,976 occupied list entries. ID order differed in 742 cells between the first GPU0 run and GPU1, and in 730 cells between the two GPU0 runs. We restored the same input surface for all three reflection traces. Only the list buffer changed. In all three pairwise comparisons, the final 2560 × 1440 RGBA16F surfaces matched bit for bit. The reflection pass changed 1,778,470 pixels from the input image. The test covered one frame and one intermediate render target. The source counters and maximum absolute error per channel are in the [r1638 results](evidence/r1638-color.json).

[Guide to the light-grid event logs](events/README.en.md)
