# In-game SSR events

[Read in Russian](README.md)

Each filename includes the run number. In `ssr-pair`, each `live_check` row gives the validation frame number, pixel count, numbers of differing color and mask values, original dispatch dimensions, and dimensions assigned to each GPU. Each of the three diagnostic series contains 72 comparisons. In `mux-placement`, the fields after the `ssr` label give the placement, visit counter, replacement counter, and Unix timestamp in microseconds. The `async` logs record sampled confirmations of submissions to both GPU queues.
