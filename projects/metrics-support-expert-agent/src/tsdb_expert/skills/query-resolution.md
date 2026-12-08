---
id: query-resolution
title: Graph gaps from the range window
cause: expected_behaviour
min_window_samples: 2
---
## Symptoms
A rate graph has holes while the raw samples are all present. The rate function needs at least two samples inside its lookbehind window. When the window is shorter than two scrape intervals, many steps have fewer than two samples and return nothing. This is expected behaviour of the query, not data loss.

## Mitigation
No change to the database. Use a window of at least four scrape intervals, or the dashboard's interval variable, and a step not smaller than the scrape interval. Nothing to approve.

## Verify
With a window of four scrape intervals the graph is continuous over the same data.
