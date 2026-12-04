# Light-grid events

[Read in Russian](README.md)

The observer TSV records command submissions, sampled reads by the consumer, copy confirmations, comparisons of light-list order and membership, and output image comparisons. The worker log records its acknowledgments and timings for GPU execution and readback. Within each file, the same temporary Vulkan handle always maps to the same `object_N` label. Timestamps are in nanoseconds, and command numbers are preserved.
