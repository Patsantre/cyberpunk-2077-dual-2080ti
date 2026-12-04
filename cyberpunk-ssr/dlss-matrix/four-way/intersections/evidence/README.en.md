# Ray-intersection validation data

[Read in Russian](README.md)

In each mode's directory, `qualification.json` contains counters for the benchmark route and the individual events. Each `answers-TOKEN.csv.gz` stores the second GPU's exact output sequence as `answer_u32,count` pairs. To reconstruct the original answer buffer, emit each value as a little-endian 32-bit word `count` times, preserving row order. For each event, `verified-returns.json` lists the SHA-256 of the expanded array, the total ray count, and the number of ones. A value of 1 marks a confirmed miss.
