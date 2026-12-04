# Sun-shadow rays

[Read in Russian](README.md)

In each run directory, `events.csv` gives the number of sampled rays and applied answers for each event. Files named `rays-TOKEN.csv.gz` store consecutive identical answers as a value and its repeat count. Expanding the rows in order restores the original ray order. A value of 0 means the first card handled the ray as usual, and 1 means a confirmed miss. In the distance variant, other values encode exact float32 distances. Validation run r1706 also records the original word from the first card and whether the shader used the returned answer. For an accepted miss, the reference float32 value is 10,000.
