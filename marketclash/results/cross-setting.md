# Ranking Agreement Across Settings

The starter and 12 final versions, ranked by static score. H has 13 configurations, H_v1 26, of which 13 are matched twins of H's. Kendall's tau-b between two rankings, and the share of bot pairs whose order flips.

| Comparison | Pairs of rankings | τ mean (lowest) | Pairs flipped, mean (highest) |
|---|---|---|---|
| same setting (v1), two blocks of new days | 10 | +0.90 (+0.85) | 5% (8%) |
| same setting (v2), two blocks of new days | 10 | +0.94 (+0.92) | 3% (4%) |
| v1 vs v2 | 1 | +0.36 | 32% |
| H configuration vs H configuration (parameters differ) | 78 | +0.26 (-0.44) | 37% (72%) |
| H_v1 configuration vs H_v1 configuration (parameters differ) | 325 | +0.31 (-0.31) | 34% (65%) |
| matched twins (mechanisms differ) | 13 | +0.33 (+0.00) | 34% (50%) |
| H configuration vs H_v1 configuration (both differ) | 338 | +0.14 (-0.59) | 43% (80%) |
| v1 vs H_v1 average (same mechanisms) | 1 | +0.80 | 10% |
| v2 vs H average (same mechanisms) | 1 | +0.59 | 20% |
| v2 vs H_v1 average (other mechanisms) | 1 | +0.56 | 22% |
| v1 vs H average (other mechanisms) | 1 | +0.15 | 42% |
