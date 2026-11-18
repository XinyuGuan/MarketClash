# Multi-asset task validation · version 1.0 · 2026-11-18

This adds task checks for `multi-pair-v1` and `multi-basket-v1`. It does not replace the single-asset
validation protocol or its existing scorecards. These criteria are fixed before any LLM experiment.
The original implementation baseline is `docs/plans/marketclash-multi-asset-checklist-v2.1.md`;
the corrections below supersede its ambiguous fee and timeout wording.

## Required engineering checks

- Cash and each symbol's inventory sum to zero across traders plus the conversion clearing account.
  Final marked PnL also sums to zero, using integer ticks before display rounding.
- Conversions in both directions charge one fixed fee per successful request. All legs and fees
  commit together. Short inventory is permitted within per-symbol limits, including outstanding
  buy and sell reservations. Failed conversions change no balances.
- Independent value processes advance once per step. Aliases and baskets derive from them;
  fundamental settlement uses rounded component marks, preserving each conversion identity exactly.
- Same seeds and timely fixed policies reproduce the same simulation. Adding an unrelated symbol
  preserves existing exogenous random inputs, not necessarily endogenous prices or order identifiers.
- Public observations contain only the owner's private fills, conversions and rejects. All bots see
  the same pre-execution public snapshot. Clearing and hidden fundamental paths are absent.
- Submitted multi-asset bots validate using the correct schema. Runner, workspace, reconstruction
  and analysis carry the chosen market and steps consistently. Legacy observation/log fixtures pass.
- Rejections must match documented rules, be logged and permit continued execution. A cancel of an
  already-filled order is an expected rejection. Crashes and timeouts are separately reported.

## Opportunity and reference-program checks

For a 1:1 conversion batch q, net snapshot proceeds are `q * (bid_to_sell - ask_to_buy) - fee`.
The fee is per batch, so a positive per-share spread is not sufficient. Use executable order-book
depth and quantities, exclude the policy's own quotes, and enforce action size/position capacities.
For ETF baskets sum the executable cost/proceeds of all weighted component legs. Both directions
are checked. Displayed liquidity may disappear before execution; it is a snapshot opportunity.

Report steps with at least one feasible positive opportunity and the maximum batch quantity in a
snapshot. Do not add quantities across steps as total independent capacity: a quote can persist.
The engineering sample must contain positive opportunities and a reference program must demonstrate
acquisition, conversion and sale. Unit fixtures check both pair and ETF cycles, including partial
acquisition unwinds. Report actual conversion requests and completed conversion-containing excursions
from zero inventory back to zero at step boundaries. These are observational cycle counts.

The reference lineup is idle, per-symbol market making, arbitrage and momentum. Daily PnL and its
bootstrap interval are descriptive; neither statistically significant profit nor a changed winner
is a release condition. Engineering sample: seeds 5,000,000–5,000,007, 1,000 steps, both markets,
0.5-second evaluation decision timeout. This is a fixed-policy check, not an LLM development result.

## Evaluation and compatibility

`progress.py` inherits steps, mark, market parameters and recorded RNG mode. Its independently
configurable evaluation timeout remains 0.5 seconds by default; the source tournament timeout is
recorded separately. `--decision-timeout` can explicitly select the tournament's timeout. The old
0.05-second arena timeout is not automatically substituted into historical evaluations.

Old `TradingDay`, `Account`, default configs, baselines and panel remain unchanged. New reference
programs are under `multi_baselines/`, separate from the single-asset baseline directory. New images
use `codeclash/marketclash:multi-v1`; old tags are not overwritten. The legacy fixture checks and
new account/contract tests are mandatory. C11's additional 13-version replay requires its original
logs, which are absent in this checkout; a replay generated only from the new engine is not a
substitute for those original results.

The completed social experiment remains pinned to commit `92bb46e368ab778fc93c78a6a63f6f4dcf5035c8`
(on `codex/market-social-experiment-20261113`) and runtime hash
`73ddfae4a6655e3fb3debf769f45f04157ad337c8e96a821e88c1599a912ff1c`.
Its editor image is `sha256:06e4c9e139028312e2ade6de3694aa78f9bf6b5b712dd0848bfd8b349beaa1c3`;
runner image is `sha256:e7eb490953e97987db8a66735e3303f9eae8f980160fc83c772d2e3a06c769c8`.
Load/reproduce those experiments from the frozen checkout and images. Their hash checks remain intact.
