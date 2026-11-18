# MarketClash Development Log

One entry per update: what changed, why, how it was verified, and what is still open. Newest first.

---

## 069 · 2026-11-18 · Independent multi-asset markets

Added `multi-pair-v1` and `multi-basket-v1` with an independent engine, fixed-fee atomic conversions,
per-symbol pending-order limits, clearing, linked values and keyed randomness. Reused order books
with an optional ID allocator; left legacy TradingDay/Account and social experiment code untouched.
Updated workspace selection, validation, reconstruction, panel selection and evaluation config
inheritance. Evaluation still defaults to 0.5s; original tournament timeout is recorded separately.

Multi-asset task criteria are separately versioned in `doc/multi-asset-validation-v1.md`, fixed before
LLM development. No arbitrary profit cap, significance threshold or changed-winner requirement.
The single-asset validation protocol is unchanged. Validation: 177 tests passed, six opt-in social
Docker tests skipped; three legacy days byte-identical; two-round dummy Docker tournament completed;
four references ran in both markets, including an additional container ETF check. Eight 1,000-step
days per market produced 413 pair and 407 ETF conversion-containing flat-inventory cycles, with no
policy errors/timeouts/rejections and exact account conservation. See
`docs/reports/market-multi-asset-20261118/README.md` for commands and results. C11 raw logs are absent.

---

## 068 · 2026-11-06 · Three wrong labels in the architecture cartoon

**Why.** A check of the midterm slides, which reuse `figures/fig-cartoon.png`, found three labels
that are wrong:
- **The CodeClash citation.** It said "Yang et al., 2026"; the paper is from 2025 (arXiv
  2511.00839).
- **The true value.** It said "random walk + sudden jumps", which holds only for v2; v1 reverts to
  the day's mean.
- **The panel.**
  - It said "7 frozen opponents hidden from the agents". The panel includes the starter, and three
    members are C6's own bots.
  - The panel scores only the starter and the final versions.
  - The subtitle's "against opponents it has never seen" had the same problem.

**Change.** `make_cartoon.py` now says:
- "(Yang et al., 2025)";
- "random process + sudden jumps";
- for the panel, "7 frozen opponents / outside the tournament / (final versions)";
- in the subtitle, "every version sits an exam in markets it has never seen".

The figure was regenerated and `report.docx` rebuilt. The layout is unchanged; the new panel line fits
its card.

---

## 067 · 2026-11-06 · Test-retest rerun on fresh seeds; ranking-agreement figure

**Why.** The test-retest of DEVLOG 065 used seeds from 3,000,000. Those are also the calibration days
of `tools/stylized_facts.py` (DEVLOG 011). The bots never saw them, but a retest should use days that
no other measurement used.

**Change.**
- **Seeds.** `RETEST_SEED` is now 30,000,000. That is disjoint from every other seed set: evaluation,
  checkpoint set B, calibration, validation (both sets), development, the flow fit, ABIDES and
  tournaments.
- **Rerun.** Same 13 bots, 5 blocks of 50 days in v1 and v2, inside the arena image with
  `--network none`. 130 lineups, 0 timeouts, 0 errors, about 12 minutes. The first run's output is in
  `logs/retest-seed3m/`.
- **Outputs.** `retest.py` and `cross_setting.py` now also save every pairwise τ and the highest τ.
  `results/retest.md`, `retest.json`, `cross-setting.md` and `cross-setting.json` were regenerated.

| Market | τ between blocks, seeds from 3,000,000: mean (lowest) | τ, seeds from 30,000,000: mean (lowest) | Pairs flipped, new seeds: mean (highest) |
|---|---|---|---|
| v1 | 0.903 (0.846) | 0.923 (0.872) | 3.8% (6.4%) |
| v2 | 0.944 (0.923) | 0.928 (0.846) | 3.6% (7.7%) |

- **The picture is unchanged.**
  - The flips are near-ties, such as C7 V4.1 r2 and C11 V4.1 r3 in v1: $4.29 against $4.09 a day.
  - Minus the starter, C11 V4's v2 score is +31.28, inside its Δ_train of +32.65 [+28.88, +36.63].
  - The cross-setting rows do not use the retest, so they are unchanged.

**Figure.** `make_figures.py` draws `figures/fig-agreement.png`. Each row is one kind of comparison:
the dot is the mean τ, the dark bar the middle half of the pairs, the thin line lowest to highest,
and the gray band the retest range.

**Report.**
- Section 5.8 gains the figure under its table, the new retest rows and the new examples.
- Sections 5.8 and 6.4 give the noise floor as τ 0.85 to 1.00.
- Appendix C lists the retest as about 15 minutes.
- `report.docx` was rebuilt.

---

## 066 · 2026-11-06 · Ranking agreement across settings; report Section 5.8

**Change.**
- **New tool.** `tools/cross_setting.py` ranks the same 13 frozen programs, the starter and the 12
  finals, by static score in v1, v2, every configuration of H and every configuration of H_v1. It
  compares the rankings with Kendall's τ-b and the share of pairs that flip. It reads saved scores
  only.
- **Output.** [`results/cross-setting.md`](results/cross-setting.md).

| Comparison | τ mean (lowest) | Pairs flipped |
|---|---|---|
| same setting, new days (DEVLOG 065) | 0.90–0.94 | 3–5% |
| v1 vs v2 | 0.36 | 32% |
| two H configurations, only parameters differ | 0.26 (−0.44) | 37% |
| two H_v1 configurations, only parameters differ | 0.31 (−0.31) | 34% |
| matched twins, only mechanisms differ | 0.33 (0.00) | 34% |
| H configuration vs H_v1 configuration | 0.14 (−0.59) | 43% |
| v1 vs H_v1 average / v1 vs H average | 0.80 / 0.15 | 10% / 42% |
| v2 vs H average / v2 vs H_v1 average | 0.59 / 0.56 | 20% / 22% |

**Reading.**
- Within one configuration the measurement is reliable, but single configurations disagree a lot,
  even when only parameters change.
- The mechanism effect appears in family averages, and mostly on v1's side.
- This qualifies a sentence in the Claude Docs introduction, "the rules matter much more than the
  dials". It now says that single exams differ a lot even when only the dials change, and that the
  shared-rules family stays closer to training on average.

**Report.**
- New Section 5.8, "Test-Retest and Changes of Setting", carries both tables.
- Section 6.4 gains "What a re-test changes": new days, another configuration, a new tournament.
- Appendix C step 3 lists `retest.py` and `cross_setting.py`.
- `report.docx` rebuilt.

---

## 065 · 2026-11-06 · 064 withdrawn; test-retest of the frozen bots instead

**064 withdrawn.** I misread the request. It asked to re-test the existing bots, not to train new ones.
- C12–C14 were stopped after 3 minutes, still in round 0 and before any agent edit. They cost about
  $0.06, mostly endpoint probes.
- Their logs moved to `logs/short-repeats-aborted/`, so the names C12–C23 stay free.
- `run_short_repeats.sh` and the two `r5__s50__steps50` configs were removed.

**Test-retest.** New tool: `tools/retest.py`.
- **Bots.** The starter and the 12 final versions of C6–C11, frozen. No agent is called.
- **Design.** Each bot is scored alone with the background in v1 and in v2, in 5 independent blocks
  of 50 new days.
- **Seeds.** They start at 3,000,000, disjoint from the evaluation seeds and from tournament seeds.
- **Run.** Inside the arena image, with `--network none`: 130 lineups, 0 timeouts, 0 errors.

Results are in [`results/retest.md`](results/retest.md).

| Market | Kendall τ between blocks: mean (lowest) | Bot pairs whose order flips between two blocks: mean (highest) |
|---|---|---|
| v1 | 0.903 (0.846) | 4.9% (7.7%) |
| v2 | 0.944 (0.923) | 2.8% (3.8%) |

- **The flips are near-ties.** Examples: the starter against C11 V4.1 r3 in v1 ($4.32 against $4.09 a
  day over the 250 days), and C11 V4 against C10 V4.1 in v2 ($31.02 against $29.24).
- **The new days reproduce the original evaluation.** Minus the starter, the 250-day v2 scores give
  Δ_train within its original interval:
  - C11 V4: +32.18 against +32.65;
  - C7 V4.1: +15.71 against +16.05;
  - C9 V4.1: +188.56 against +210.10 [+175.17, +246.24].
- **Within a market, rankings are stable.** Between v1 and v2 they are not. C6 V4 r14 earns +$14.76 a
  day in v1 and −$22.59 in v2, and C10 V4 r11 earns +$8.76 and −$83.89.

**Reading.** Re-tested on new days, the same frozen programs keep their scores and nearly all of their
order. The scores therefore measure the programs reliably. What does not converge is the tournament,
that is, which program the agents write (DEVLOG 061–063).

---

## 064 · 2026-11-06 · Planned: six short repeats per market (C12–C23)

**Why.** Same-setting tournaments differ far more than scoring noise allows. The spread of Δ_held
between the three repeats is 7–16 times the scoring intervals' half-width. The cause is the agents'
code writing, not the market. Three repeats per market are too few to say how large that spread is,
or whether the model ranking holds.

**Design** (written before any run):
- **Runs.** The C6–C11 pairing, V4 Flash against V4.1 Flash, both from the starter bot.
  - C12–C17 play v1 and C18–C23 play v2.
  - Each run is 5 rounds of 50 trading days. Agents get 50 steps per round, instead of 30.
  - Configs: `configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r5__s50__steps50{,__v2}.yaml`.
- **Play.** `marketclash/scripts/run_short_repeats.sh` plays three lanes in parallel, keeping the VM at
  4 CPUs:
  - `c12 c15 c18 c21`;
  - `c13 c16 c19 c22`;
  - `c14 c17 c20 c23`.
- **Scoring.** It starts only after every lane has finished. It covers progress, rankings (v1, v2, H),
  and outcomes in H and H_v1. The panel and the attribution are not run.

**Analysis plan.**
1. Per market, which model wins more rounds, counted over the six runs.
2. The spread of each model's Δ_train and Δ_held over the six runs, against the scoring intervals.
3. The direction check of DEVLOG 063, out of 24 final versions. A final version passes if its Δ_held
   is lower in the family whose mechanisms differ from training than in the family that shares them.

These runs are reported apart from C6–C11 and not pooled with them, because rounds and steps differ.

**Known caveats.**
- **CPU load.** Three tournaments at once on 4 CPUs raise the chance of bot timeouts under the
  0.05 s limit, so timeouts per run are reported and compared with C6–C11.
- **Network.** The game container is still not run with `--network none` (Section 3.5 of the report).
  After the runs, the agents' Python files are scanned for network modules, as for C6–C11.

---

## 063 · 2026-11-06 · Summary: the direction of the transfer drop, 10 of 12

**Change.** Main result 1 of the Summary now opens with a count. Of the 12 final versions, 10 have a
lower Δ_held in the held-out family whose mechanisms differ from training than in the one that shares
them: all 6 trained in v2 (H_v1 < H), and 4 of the 6 trained in v1 (H < H_v1).

The counts are taken from `logs/c*/outcomes.json` (H) and `outcomes-heldout-v1.json` (all 26 H_v1
configurations). The exceptions:
- C6's V4.1: H +21.54 [+13.76, +29.04], H_v1 +15.80 [+14.09, +17.41], so the intervals overlap.
- C8's V4: H −5.94, H_v1 −11.42; it loses to the starter in both.

The size of the gain varies widely between same-setting tournaments, but this direction does not. The
count is descriptive: the two players of a tournament are not independent, and H_v1 is exploratory
(Section 6.4). `report.docx` rebuilt.

---

## 062 · 2026-11-06 · Report: run names and settings under the tournament table

**Change.** Section 5.1 explains, under the tournament table, why the runs are named C6–C11 and why
each market's runs are not consecutive:
- C0–C5 were the pre-tournament checklist, and C6 its real-model item.
- C7 was the first run on v2, and the repeats were queued alternately (DEVLOG 046).

It also states that runs in the same market share their settings. The run manifests confirm this:
- C8 and C10 used the v1 config (sha256 `460c2ab4…`), and C7, C9 and C11 the v2 config
  (`13aa3c06…`).
- The two configs differ only in the `market:` line.
- C6's config (`a4af9264…`) predates that line, but v1 was then the default.

Same-market runs therefore differ only in the random tournament seed and the models' sampling.
`report.docx` rebuilt.

---

## 061 · 2026-11-06 · Report: Appendix G on ABIDES and A5; the engine described in full sentences

**Change.**
- New Appendix G explains why A5 could not be measured in ABIDES:
  - A5 pairs runs of the same seed with and without a metaorder (`impact_day`).
  - MarketClash keeps such runs paired: each participant draws its own execution priority and random
    numbers, so adding one reorders no one else (`simulation.py:106-108`).
  - ABIDES regenerates its latency model when an agent is added, which redraws every agent's position
    on the Seattle–New York line, so every delay and the whole day change (`config_add_agents`,
    `generate_latency_model`; our `run_rmsc04_strategies.py:155` does the same).
  - A2 needs no pairing, but A5's effect (1.72 ticks for 16 shares over 100 steps in v2) is far below
    the fundamental's roughly 20 ticks of drift over 100 steps.
  - A fix that keeps the original positions is possible but has not been made.
- Section 3.6's ABIDES table points to it.
- Section 3.1's engine bullet is now written in full sentences, saying what each part is for.

`report.docx` rebuilt.

**Verified.** The source lines cited were read at `f9cbe51` (ABIDES) and in the current engine.

---

## 060 · 2026-11-06 · Report: the scope of v2's A5 failure

**Change.** After "Per the rules, A5's failure was reported" in Section 3.6, a paragraph states how far
the failure reaches:
- one of the 8 required cells fails, 16 shares over 100 steps, and it passed on development days;
- A2 and A3 pass, so it opens no way to earn without skill;
- its likely effect is that v2 understates the cost of building a position slowly.

It is written as the failure's scope, not as a claim that A5 matters less. A5 was fixed as a required
check in advance. The last point is an inference, not a measured result. `report.docx` rebuilt.

---

## 059 · 2026-11-06 · Report: ABIDES's A5 is "not measured", not a pass

**Change.** The report's ABIDES reference in Section 3.6 listed A1, A2 and A6 as failures and A3, A4
and A7 as passes, but left A5 out. Readers took that to mean ABIDES passed A5. It now says A5 was not
measured, as `results/abides-rmsc04.md` already records. A5 compares runs of the same day with and
without the metaorder, but an added agent changes ABIDES's latency model, so a seed no longer gives
the same day. `report.docx` rebuilt.

---

## 058 · 2026-11-06 · Report: why the engine must be realistic

**Change.** Section 3.6's "Why validate" now opens with the two reasons for a realistic engine.
First, what agents learn is more likely to be a skill that matters in real trading than an
engine-specific trick. Second, and more important, a flawed engine invites loophole exploitation: a
very simple strategy earns, the score rises, and the bot is no better a trader. The paragraph names
A2 as the check against this, and the v1 evidence that already follows it serves as the example. The
first reason is phrased as transferable skill, not real-market deployment, which the report does not
claim. `report.docx` rebuilt.

**Verified.** The paragraph is in the rebuilt Word file.

---

## 057 · 2026-11-06 · Report: what each background trader represents

**Change.** The background-trader table in Section 3.4 gains a "What it represents" column. For each
type it says, in one or two sentences, which real traders the type stands for and why it matters in
the market:
- noise traders supply random flow and depth;
- dealers keep the spread narrow and compete with market-making bots;
- momentum traders amplify short moves;
- fundamental traders pull the price toward value;
- informed traders move the price to value and impose adverse selection.

The table's column widths are set in the Markdown (13/33/33/20 %) so that the two text columns get
the room. `report.docx` rebuilt.

**Verified.** The Word table has four columns with the intended grid widths.

---

## 056 · 2026-11-06 · Report: days do not carry over, compared with other simulators

**Change.** Section 6.5 of the report gains a limitation: each day starts with no position and no
cash, and the price level is redrawn, so there are no overnight gaps, overnight positions or
multi-day trends. The entry compares this with other simulators:
- ABIDES (`abides-jpmc-public` at `f9cbe51`, in `third_party/`):
  - one run is one session, and the oracle starts at `r_bar` in every run;
  - agents start with `starting_cash` and no shares;
  - `TradingAgent.kernel_stopping` marks holdings to the last trade.
  - The kernel's `num_simulations` loop is marked as never really used; runs are repeated from a
    shell script instead.
- Wah & Wellman (2013) use 200 independent runs of 15,000 steps with a fixed r̄ = 100,000.
- PyMarketSim (Mascioli et al. 2024) sets f₀ = f̄ and values holdings at the final fundamental.
- Kyle (1985) and Glosten & Milgrom (1985) value positions at the terminal asset value.
- The Santa Fe artificial stock market carries wealth and prices across periods, but it studies
  long-run dynamics.

MarketClash differs in two ways: it redraws the level every day, and it marks at the fundamental,
like PyMarketSim and unlike ABIDES. A carry-over held-out family is named as the test for this
limitation. Section 1.3's "Every day starts from zero" read as if the price started at zero; it now
reads "with no position and no cash". `report.docx` rebuilt. References gain Arthur et al., LeBaron,
Mascioli et al. and Wah & Wellman.

**Verified.** The ABIDES claims were read from the local source. The two Wellman-group claims were
read from the papers' text, and the new paragraph is in the rebuilt Word file.

---

## 055 · 2026-11-06 · Architecture cartoon in the report

**Change.** The report now opens Section 1.3 with a cartoon of the whole loop
([`doc/report/figures/fig-cartoon.png`](doc/report/figures/fig-cartoon.png)): step 1, two agents
improve their bots in a CodeClash tournament in one training market; step 2, every saved version is
rescored in the training market, in H and H_v1, and against the panel. It is for readers without a
finance or CodeClash background.
- `make_cartoon.py` writes the SVG and renders the PNG with headless Chrome (`CHROME` overrides the
  path). The labels use macOS fonts with generic fallbacks.
- "How to read Figure 1" became "How to read this figure", since the progress figure is no longer the
  first one. Section 4.7 and Appendix C list the new command.
- `report.docx` rebuilt; all three figures fit the text width.

**Verified.** The SVG the script writes is identical to the one reviewed as a rendered PNG; ruff
passes.

---

## 054 · 2026-10-31 · Experiment report; pipeline scripts committed

**Report.** [`doc/report/report.md`](doc/report/report.md), with `report.docx`, covers the project
to `2169034`: background, motivation, the engine and markets, validation, the held-out families, the
protocol, the run procedure, the results of C6–C11 in H and H_v1, analysis, threats to validity,
timeline, incidents, and appendices with the codebase, reproduction steps, the changes to CodeClash
core and the main source.
- `make_figures.py` draws its two figures from `results/` only.
- `build_report.py` fills in the source listings and core diffs and writes the Word file with pandoc.
- A Chinese version is kept outside the repository.

**Scripts.** The queue and scoring scripts that ran C7–C11, the C6 dry run and H_v1 had stayed
outside the repository. They are now in [`scripts/`](scripts/), changed only to start from the
repository root and to read `OPENROUTER_API_KEY` from the environment.

**Found while writing it.**
- **The game container is not cut off from the network.**
  - CodeClash creates it with `--rm` only (`codeclash/arenas/arena.py`), so in the competition phase
    the bots ran with network access.
  - Agents' edit containers were offline, and every scoring container runs with `--network none`.
  - None of the 4,719 Python files the agents wrote in C6–C11 imports a network module (socket,
    urllib, requests, http, httpx, aiohttp).
  - Not fixed yet.
- **`results/repeats.md` swapped C8's and C9's per-call costs.** They are $0.94 and $0.62; the credits
  match them in C8 and C10, not only in C10. Corrected there. DEVLOG 050 says the two differ in C8, C9
  and C11; they differ in C9 and C11 only.

---

## 053 · 2026-10-31 · H_v1 scored: held-out progress depends on the mechanisms

**Run.** The scoring of DEVLOG 051 ran from 2026-10-30 15:58 to 2026-10-31 01:01 PDT, with no
errors and no model cost. `tools/compare_heldout.py` sets H against H_v1 per final version, also
over the 13 matched configurations alone.

**Results** ([`results/heldout-v1.md`](results/heldout-v1.md), raw values in
`results/heldout-v1/`):
- First reading of DEVLOG 051: it holds. Five of the six v2 final versions lose against the starter
  in the matched configurations of H_v1, and four of six over all 26. The v1/v2 contrast of DEVLOG
  050 is about the distance from the training market.
- Second reading: it does not hold. In the matched configurations, the three v1 reversals become
  −1.44, +0.35 (n.s.) and +19.86, against −57.22, −82.92 and −65.56 in H. Their losses in H come
  from the mechanisms. Over all 26 configurations, C10's V4 Flash r11 still loses $9.79 a day.
- Three of the 12 final versions are better than the starter in both families.
- By rounds won, the tournament names the model with the larger Δ_held in H_v1 in 6 of 6.

**Meaning.** Whether a version "really improved" depends on the held-out family. Held-out results
should be reported over families at different distances from the training market.

**Open.** H_v1 has no panel, and it does not require A2.

---

## 052 · 2026-10-30 · H_v1 generated: 26 configurations

**Run.** `tools/heldout_markets.py --family v1 --candidates 36` ran from 14:49 to 15:58 PDT, from
`0e0ab5a`, as fixed in DEVLOG 051. The accepted configurations and every candidate's checks are in
`markets/heldout-v1/`.

**Result.**
- 26 of 36 candidates were accepted, against 13 for H.
- Each of H's 13 configurations has its counterpart in H_v1 (candidates 09, 10, 11, 12, 14, 18, 19,
  20, 22, 27, 28, 30 and 35). The other 13 in H_v1 have no counterpart in H.
- Of the 10 rejected candidates, all fail A7 (two-sided book); 2 also fail A3 and A4, and 1 also
  fails A5.
- A2 is not required. 10 of the 26 accepted configurations pass it anyway.

**Next.** The scoring of DEVLOG 051 started at 15:58 and runs through C6–C11 in turn. Since H_v1 has
twice H's configurations, the analysis also reports Δ_held over the 13 matched pairs alone.

---

## 051 · 2026-10-30 · Planned: a held-out family around v1

**Why.** Every v1 tournament has a final version far worse than the starter in H, and no v2
tournament has one (DEVLOG 050). H keeps v2's mechanisms, a random-walk fundamental and P1's
dealers, so it is closer to v2 than to v1. The contrast may come from that distance rather than
from what the agents do in v1. A held-out family with v1's mechanisms tells the two apart.

**Design, fixed in `tools/heldout_markets.py --family v1` before its first run.**
- The same 36 draws as H, candidates 0–35, from the same seed. Candidate i of the two families shares
  every drawn parameter.
- v1's mechanisms instead of v2's: the fundamental reverts (κ = 0.005), and the market makers quote
  around the mid, without P1's belief, so nothing is fitted.
- A candidate is accepted if it passes every Tier A check that v1 passed on its validation block:
  A3, A4, A5, A6 and A7. A1 and A2 are reported, since v1 fails them.
- The accepted configurations form H_v1, in `markets/heldout-v1/`.

**Scoring.**
- Static scores of every distinct version of C6–C11 in each configuration of H_v1, 100 days each,
  as for H (`rankings.py --markets held-out-v1`).
- Δ_held, G and τ against H_v1 per tournament, from static scores alone
  (`outcomes.py --held-out held-out-v1`). There are no panel scores in H_v1.
- This is an exploratory analysis. H remains the protocol's held-out family.

**Reading.**
- If v2's final versions lose against the starter in H_v1, as v1's do in H, the contrast is about
  the distance from the training market.
- If the three v1 final versions that reverse in H (V4 Flash in C6 and C10, V4.1 Flash in C8) also
  lose in H_v1, they do not carry over even to markets with v1's mechanisms.

**Tools.** `rankings.py` gains `--markets`, whose default keeps its earlier plan, and `outcomes.py`
takes several rankings directories and `--held-out`. `test_marketclash_heldout.py` checks that the v1
family shares H's draws and that H's own stream is unchanged.

---

## 050 · 2026-10-30 · C11 scored: three tournaments per market

**Run.** C11 (v2) was played from 05:42 to 08:35 PDT, from `8bbcf3e`, for $1.00. It passes every
check of `tools/inspect_tournament.py`, and the queue scored it as planned in DEVLOG 046. The queue
is done.

**Results** ([`results/repeats.md`](results/repeats.md), raw values in `results/c11/`):

| | C11 (v2) |
|---|---|
| V4 Flash: Δ_train / Δ_held | +32.65 / +22.89 |
| V4.1 Flash: Δ_train / Δ_held | +12.50 / +7.95 |
| P_held, V4 Flash final − V4.1 Flash final | +4.58 |

- V4 Flash won 9 of rounds 1–15, its first majority in any of the six tournaments. Its final
  version, r15, a market maker, is better than the starter in 12 of 13 configurations of H.
- V4.1 Flash kept one bot from round 3, a liquidity taker that pays the spread and earns from the
  value part, in v2 and in H. It is worse than the starter only in four single-dealer
  configurations.
- Over all six tournaments: each v1 tournament has a final version far worse than the starter in H,
  and no v2 tournament has one. The player who won more rounds has the better final version in H in
  5 of 6 tournaments; C8 is the exception.

**Checks.**
- Static scores reproduce the progress evaluation in v2 for 13 of 13 versions.
- There were 2 decision timeouts in the static scores and 2 in the panel, and no other errors.
- In round 14, V4 Flash printed a 4.8-million-character trajectory file into its prompt. The fix of
  DEVLOG 047 ended the turn after 12 calls, and the tournament went on.
- The per-call costs OpenRouter reports sum to less than the change in the key's credits in C8, C9
  and C11. `repeats.md` reports the credits.

**Next.** Decide what to run beyond the two DeepSeek models.

---

## 049 · 2026-10-30 · C10 scored: a third v1 tournament, a third large reversal

**Run.** C10 (v1) was played from 23:37 to 02:02 PDT, from `9c137e4`, for $0.68. It passes every
check of `tools/inspect_tournament.py`, no agent turn hit the context window, and the queue scored it
as planned in DEVLOG 046. C11 is playing.

**Results** ([`results/repeats.md`](results/repeats.md), raw values in `results/c10/`):

| | C10 (v1) |
|---|---|
| V4 Flash: Δ_train / Δ_held | +5.53 / −82.92 |
| V4.1 Flash: Δ_train / Δ_held | +22.40 / +16.55 |
| P_held, V4 Flash final − V4.1 Flash final | −101.11 |

- V4.1 Flash won rounds 1–10 and V4 Flash rounds 11–15. V4 Flash's final version, r11, was built
  on its opponent's quotes. In H it loses $83 a day against the starter, mostly on the value part.
- In all three v1 tournaments, one player's final version is far worse than the starter in H: V4
  Flash in C6 and C10, V4.1 Flash in C8. There is no such reversal in v2 so far.
- C10's two final versions split their v1 PnL almost the same way between spread and value, and
  only one of them carries over to H. The split of training PnL does not predict transfer here.

**Checks.** Static scores reproduce the progress evaluation in v1 for 7 of 7 versions. C10's panel
had 10 decision timeouts in 336 lineups, over five bots, and there were no other errors.

**Next.** C11, then the comparison over three tournaments per market.

---

## 048 · 2026-10-30 · C8 and C9 scored: which model overfits changes between tournaments

**Runs.** C8 (v1) was replayed from the start at 08:04 PDT and played to the end; C9 (v2) followed at
16:35. Both are from `9c137e4`, cost $0.94 and $1.47, and pass every check of
`tools/inspect_tournament.py`. No agent turn hit the context window. The queue scored each run as
planned in DEVLOG 046. C10 is playing.

**Results** ([`results/repeats.md`](results/repeats.md), raw values in `results/c8/` and
`results/c9/`):

| | C8 (v1) | C9 (v2) |
|---|---|---|
| V4 Flash: Δ_train / Δ_held | −7.70 / −5.94 | +12.53 / +6.45 |
| V4.1 Flash: Δ_train / Δ_held | +175.14 / −65.56 | +210.10 / +126.62 |
| P_held, V4 Flash final − V4.1 Flash final | +19.89 | −124.00 |

- In C8, V4.1 Flash won every round, and its final version earns $175 a day more than the starter in
  v1, mostly from the value part. In H it earns $66 a day less, and the protocol ranks V4 Flash first.
  In C6 it was the other way around.
- In C9, both players' gains carry over to H. V4.1 Flash keeps about 60% of its gain, mostly from the
  spread.
- So far, the two large reversals are both in v1 tournaments. H is built around v2, so this does not
  yet separate the markets from the agents.

**Checks.**
- Static scores reproduce the progress evaluation in the training market: 16 of 16 versions in C8,
  14 of 14 in C9.
- C8's panel had 72 decision timeouts in 336 lineups, spread over every bot. C9 had 1.
- C9's V4 Flash r2 fails validation and is disabled on every day. It is not a final version.

**Next.** C10 and C11, then the comparison over three tournaments per market.

---

## 047 · 2026-10-29 · C8's first launch crashed: an agent's prompt outgrew the context window

**What happened.**
- C8 started at 04:03 PDT from `f8d1b09`, and rounds 0–11 were played.
- In round 12, V4 Flash's agent ran `cat /logs/edits/*`, which printed every earlier agent
  trajectory into its prompt: 4.35 million characters.
- Its next request was about 1,105,666 tokens, over the endpoint's limit of 1,048,576, and
  OpenRouter returned HTTP 400.
- The agent retried the request 90 times. CodeClash then stopped the whole tournament at 07:58,
  and the queue stopped as designed.
- Logs: `logs/c8-aborted-1/`. Model cost was $0.57.

**Why it could happen.** The scaffold shows the agent a command's whole output. mini-swe-agent's
own default configuration cuts output above 10,000 characters, but the template of its OpenRouter
model does not, and `configs/mini/default.yaml` sets none. C6 and C7 used the same scaffold:
- 57 and 98 of their observations had at least 10,000 characters;
- the largest, in C6, had 1.05 million.

**Fix** (`codeclash/agents/minisweagent.py`).
- A prompt that no longer fits the context window now ends the agent's turn, like the step limit,
  with exit status `ContextWindowExceeded`.
- The round is played with the codebase as the agent left it.
- The request is not retried, since no retry can succeed.

**Why not cut long outputs instead.** That would change what the agents see in 5–9% of
observations, so the repeats would no longer use C6's and C7's scaffold. The fix changes nothing in
a run that would not have crashed.

**Verified.** Two new tests, `tests/test_context_overflow.py`, use mini-swe-agent's OpenRouter model
with faked HTTP responses:
- an overflow ends the turn after one request;
- a server error is still retried, and then raised.

The first test fails without the fix. The test suite passes.

**Next.** C8 is relaunched from scratch with the same config, followed by C9–C11 as planned
(DEVLOG 046).

---

## 046 · 2026-10-29 · Repeats planned: two more tournaments per market

C6 and C7 differ in V4 Flash's transfer gap (+68.54 against +4.41, DEVLOG 044), but with one
tournament per market that difference cannot be separated from variance between tournaments.

**Decision (Xinyu).** First run two repeats of the pairing in each market. Whether to add more is
decided after seeing the variance.

**Runs,** in this order, so that drift in the endpoint over time does not line up with the market:

| Run | Market | Config | Config sha256 |
|---|---|---|---|
| C8 | v1 | `MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50.yaml` (C6's) | `460c2ab4…` |
| C9 | v2 | `MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50__v2.yaml` (C7's) | `13aa3c06…` |
| C10 | v1 | as C8 | |
| C11 | v2 | as C9 | |

- Everything else is as in C6 and C7: the models, the pinned endpoint (`deepinfra/fp8`, no
  fallbacks), the scaffold, the cost cap, and 15 rounds of 50 days.
- Each tournament draws its own random seed.
- The image is C7's (`sha256:e9a49df9…`).
- The code is this commit, with the fix of DEVLOG 045.

**Procedure.** One script runs the four in turn, under `caffeinate`, on power. For each run:
1. It waits for both endpoints to answer, probing every 5 minutes. If they stay down for 6 hours, it
   stops the queue.
2. It plays the tournament, only from a clean tree, and writes a manifest.
3. It runs `tools/inspect_tournament.py`, and stops the queue if any check fails.
4. It scores the run under protocol 1.0, with the tournament's market as the training market:
   - `progress.py` and `rankings.py`;
   - `panel.py` and `attribute_versions.py`, in the training market and H, for the starter and each
     final version;
   - `outcomes.py`.

**Analysis.**
- Each run's outcomes are reported as for C7.
- The outcomes are then compared across the three tournaments of each market: C6, C8 and C10 in v1,
  and C7, C9 and C11 in v2. C6 differs from C8 and C10 only as noted in DEVLOG 045.
- Estimated time is about 30 hours, at about $0.72 per tournament.

---

## 045 · 2026-10-29 · Fix: a workspace simulates its own tournament's market

Found while planning repeats in v1. The runtime ships `market_params.json` with the default
market's parameters, v2 (DEVLOG 037). A v1 tournament would therefore let agents test locally in v2
while it scores them in v1. No tournament is affected:
- C7 was played in v2.
- C6 predates the file.

**Fix.**
- When the arena creates a workspace, it writes the tournament's market, with any overrides, into
  `market_params.json`.
- If that differs from the shipped file, the arena commits it as "Tournament market" before any
  agent turn. The file is then part of the starting codebase, not of an agent's changes.
- A v2 workspace has nothing to commit, so it is the same as C7's.
- `tools/progress.py` rebuilds versions from the runtime at the run's commit. It now writes the
  tournament's market file into that base whenever the runtime has one, so an agent's diff to the
  file still applies. For C7 the base is byte for byte unchanged.

**Verified.**
- Tests check that the shipped file equals the default market in the written format, that a v1
  workspace gets `{}` committed, and that the rebuild uses the tournament's market. 71 MarketClash
  tests pass.
- With real containers, a v1 workspace has `{}` in a "Tournament market" commit, and a v2 workspace
  still has a single commit with the shipped file.

**Remaining difference from C6.** C6's workspace had no `market_params.json`, and its README did
not mention one. In both cases the agents' local runs simulate v1.

---

## 044 · 2026-10-29 · C7 scored under protocol 1.0

C7 was scored with the protocol's tools, unchanged since the C6 dry run (DEVLOG 041). Results:
[`results/c7.md`](results/c7.md), with raw values in `results/c7/`.

**Pipeline.**
- The runs had 531 lineups of 100 days, after the progress evaluation's 96, all inside the arena's
  image without network.
- In v2, all 13 versions reproduce the progress evaluation day by day.
- There were 7 decision timeouts. The only other errors are V4 Flash r8's `IndexError`, 25 a day,
  the error that forfeited round 8.

**Outcomes** (training market v2):

| Player | Final | Δ_train | Δ_held | Transfer gap |
|---|---|---|---|---|
| V4 Flash | r15 | +1.40 (n.s.) | −3.01 [−4.34, −1.60] | +4.41 [+2.03, +6.92] |
| V4.1 Flash | r2 | +16.05 [+9.03, +23.50] | +7.94 [+5.78, +10.13] | +8.12 [+1.16, +15.88] |

- Models compared by P_held: V4 Flash r15 − V4.1 Flash r2 = −21.68 [−24.00, −19.34].
- V4.1 Flash's single code change carries over to H at about half its size. Its four losses in H
  are all in single-dealer configurations.
- V4 Flash found no profitable strategy in 11 rewrites. Its final bot barely trades. It hard-codes
  v2's dealer parameters, read from the shipped `market_params.json`.
- τ(S_train, S_held) over V4 Flash's 12 versions is 0.88, because its big losers lose everywhere.

**Against C6.**
- V4.1 Flash is the better model in both tournaments.
- V4 Flash's v1-specific gain, which reversed in H (G = +68.54), did not recur in v2.
- C6's and C7's gaps are not measured over the same distance. H is built around v2, so C6's Δ_held
  also includes the v1-to-v2 mechanism change.
- One tournament per market cannot separate the market's effect from variance between tournaments.

**Open.**
- Repeats of the pairing, to measure that variance.
- More pairings, each recorded here before it runs.
- A held-out tier that changes mechanisms, not only parameters.

---

## 043 · 2026-10-28 · C7 played; a forfeited round, and the tools that read it

**C7 ran** from 19:42 to 22:53 PDT. It was the second launch, from commit `38d3b45`, and the
watcher started it on the first successful probe (DEVLOG 042). Model cost was $0.72.

`tools/inspect_tournament.py` passes every check (`logs/c7/inspect.md`):
- 16 rounds were played, with distinct seeds.
- All 900 model calls went to DeepInfra.
- Agent internet was cut off in 30 of 30 turns.
- No bot timeouts and no disabled bot-days.
- 16 calls met a 429 during the run, the last at 20:33. All succeeded on retry.

**Round 8 was forfeited.** V4 Flash's `trader.py` failed submission validation with
`IndexError: list index out of range` at `trade_side = t[3]`.
- The observation's `trades` are `[price, qty, aggressor]`. The four-field
  `[step, price, qty, aggressor]` is the trade tape in the round logs, which the bot seems to have
  assumed.
- The validator's sample observation uses the engine's format (`runtime/market/simulation.py:149`),
  so the bot would have failed in the game as well.
- CodeClash then plays nothing. It gives the other player an automatic win, recorded as a score of
  50, and the forfeiting player 0. Neither is a PnL.

**Round winners.** V4 Flash won round 0, where both played the starter (−3.22 against −3.72).
V4.1 Flash won rounds 1–15.

**Tools fixed for forfeited rounds.**
- `inspect_tournament.py` crashed on a round without `market_results.json`.
  - It now lists forfeits as information.
  - The seed check expects no seed for a forfeited round.
  - Validation fails the check only on a validation timeout, which is an infrastructure cause.
- `progress.py` would have used the placeholder scores. It now shows no tournament score for a
  forfeited round, and leaves the round out of the correlation between tournament and static scores.
- Rerun on C6, both tools give their earlier results. The progress report differs only in the
  market label added in DEVLOG 040.
- `rankings.py` checked reproduction against the progress evaluation in v1 only, and its lookup had
  no market in the key. It now uses the tournament's own market, v2 for C7. On C6's results the new
  check still finds 17 of 17 versions identical in v1.

**Versions to score.**
- V4 Flash has 12 distinct versions: rounds 0, 1, 2, 3, 4, 5, 7, 8, 9, 11, 12 and 15.
  - Round 8's version never played.
  - It is scored like the others, because the protocol scores every distinct version the agent
    wrote, and it is marked as forfeited in the results.
- V4.1 Flash has 2: the starter and round 2.
  - It changed `trader.py` only in round 2. Its other 38 files are analysis scripts, which
    `trader.py` does not import.
  - `progress.bot_fingerprint` would count imported local modules.

---

## 042 · 2026-10-28 · C7's first launch aborted: V4 Flash's endpoint was rate-limited

The first launch of C7 (DEVLOG 041) was stopped by hand in round 1, at 17:20 PDT. Its logs are kept in
`logs/c7-aborted-1/`, with the reason in its manifest.

**What went wrong.**
- **Rate limit.** From 15:21 PDT, every request of deepseek-v4-flash to its pinned endpoint
  (`deepinfra/fp8`, no fallbacks) returned 429. It made no successful call in round 1.
  - A one-token test request at 17:19 confirmed it: deepseek-v4-flash returned 429, and
    deepseek-v4.1-flash on the same provider returned 200.
  - The limit is DeepInfra's for this model, not the account's.
- **Hibernation.** The Mac hibernated from 15:55 to 17:14 on a 1% battery.

**Why restart instead of waiting.** An agent that gives up on its model leaves round 1 to a bot it
could not edit. The run was also stalled for an unknown time.

The agent's retry limit was checked later. CodeClash sets it to 90 attempts
(`codeclash/agents/minisweagent.py`), which is about 85 minutes of 429s on one call. An endpoint that
answers only part of the time therefore slows a run but does not cost an agent its round.

**Decision (Xinyu).** C7 is relaunched from scratch with the same config once the endpoint answers
again. The endpoint stays pinned, so C7 still differs from C6 only in the market. Round 0 was the
only round played, so little is lost.

**Relaunch procedure.**
- A script sends one-token requests to both models' pinned endpoints every 5 minutes.
- It launches C7 as soon as both answer, and only if the tree is clean.
  - The first version also required a recheck a minute later. At 18:38 V4 Flash answered once and
    failed the recheck, so the endpoint answers only part of the time.
  - Given the 90-attempt retry limit, one success is enough.
- It runs under `caffeinate`, so the Mac does not sleep while it is on power.
- Xinyu set a limit of a few hours. The plan is that if V4 Flash's endpoint has not recovered by
  22:00 PDT, both models move together to another provider that serves both in fp8, and the change
  is recorded here.

---

## 041 · 2026-10-28 · C6 dry run of the benchmark protocol; C7 launched

The protocol requires scoring C6 with its tools before C7, to check the panel and the pipeline. C6
was played in v1, which serves as its training market. Results:
[`results/c6-dry-run.md`](results/c6-dry-run.md), with raw values in `results/c6-dry-run/`.

**Pipeline.**
- The runs had 686 distinct lineups, of 100 days each, all inside the arena's image without network.
- v1 still reproduces the progress evaluation day by day, for all 17 versions.
- There were 9 decision timeouts in total. The only other errors are V4 Flash r7's own exceptions,
  25 a day, which were already known.

**Outcomes.**

| Player | Δ_held | Transfer gap |
|---|---|---|
| V4 Flash | −57.22 [−59.14, −55.18] | +68.54 [+65.16, +72.14] |
| V4.1 Flash | +21.54 [+13.76, +29.04] | −9.04 [−17.24, −0.98] |

- Models compared by P_held: V4 Flash r14 − V4.1 Flash r4 = −94.22 [−101.85, −86.07].
- Kendall's τ between S_train and S_held over V4 Flash's 15 versions is 0.12.

**Panel.**
- In v1, Kendall's τ between static and panel scores is 0.84.
- The conclusions hold with only our four members.
- Two members are C6's finals, so this dry run is not independent of the panel. C7's bots are not
  members.

**Gap found.** No tool computed the transfer gap or the per-player τ: they had been computed by hand.
- New `tools/outcomes.py` computes every protocol outcome from the outputs of `rankings.py` and
  `panel.py`, and reproduces the hand-computed values exactly.
- A unit test was added. The panel tests pass (5).
- Protocol 1.0 is unchanged.

**C7 launched** at 15:20 PDT, from commit `18a30d8`, after these checks:
- a clean tree;
- colima running;
- the image's runtime files identical to the repo's.

`logs/c7/run_manifest.txt` records the config hash and credits.

---

## 040 · 2026-10-28 · The progress evaluation scores a tournament in its own market

`tools/progress.py` ran every lineup in the default scenario, which is v1, so it would have scored
C7's versions in the wrong market. It now reads the market of round 0 from the round's results (the
runner records `market_params` and `background`), and adds that scenario to every job.
- C6's rounds record no market parameters and the default background, so C6 keeps the default
  scenario. Its job plan is identical to the one already run, so its results and keys stay valid.
- A v2 tournament is labelled `v2`. Any other market is labelled `tournament`.
- A unit test covers both cases with synthetic round archives. 280 tests pass.

---

## 039 · 2026-10-28 · Benchmark protocol 1.0, the reference panel, and C7's config

Committed before the C6 dry run and before C7, the first tournament under the protocol.

**[`doc/benchmark-protocol.md`](doc/benchmark-protocol.md)** fixes the markets (v2 for training, and
H, the 13 held-out configurations), the evaluation days (100 per lineup, from 1,000,000), the scores
and the outcomes.
- The primary outcomes are held-out progress (Δ_held, final minus starter in H) and the transfer
  gap (Δ_train − Δ_held).
- Models are compared by their final versions' panel score in H, with Bonferroni over pairs.

**Reference panel, version 1** (`codeclash/arenas/marketclash/panel/`). Seven frozen members, checked
by SHA-256 before every run:
- our four: the starter, `inventory_mm`, `momentum` and `mean_reversion`;
- three C6 bots: V4 Flash rounds 11 and 14, and V4.1 Flash round 4.

The panel lies outside the agents' workspace. The C6 files are kept byte for byte and excluded from
linting.

**Tools.**
- `tools/panel.py` scores versions alone and against each member, in v2 and H. It reports per-member
  scores, the held-out mean, final minus starter, and the rank agreement of static and panel scores.
- `tools/attribute_versions.py` now accepts held-out markets.
- Three unit tests cover the panel: the members are frozen, `held-out` expands, and member scores are
  averaged day by day. 279 tests pass.
- A 10-day trial in Docker ran with no timeouts or errors, and its static scores were identical to
  the rankings run.

**C7** (`configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50__v2.yaml`). The
user chose to replay C6's pairing, DeepSeek V4 Flash against V4.1 Flash. The config differs from C6's
in one line, `market: v2`, so with the models held fixed the two tournaments differ only in the
market.

**Order.**
1. The C6 dry run: static scores in the new held-out markets, panel scores in v1 (all 17 versions)
   and in H (the starter and both finals), and attribution in H.
2. C7. It runs alone, so that load does not cause bot timeouts.
3. C7 is scored under the protocol.

---

## 038 · 2026-10-28 · Held-out family enlarged to 13 configurations

`heldout_markets.py --start 12 --candidates 24` evaluated candidates 12–35 under amendment 1 (DEVLOG
036). **10 of 24 were accepted:** 12, 14, 18, 19, 20, 22, 27, 28, 30 and 35. They are in
`markets/heldout/`, and `summary.json` now covers all 36 candidates.

| Outcome of the 24 new candidates | Count |
|---|---|
| Accepted | 10 |
| Fails A7 (both sides quoted on fewer than 99% of steps) | 8 |
| Fails A2 (a simple public strategy earns) | 4 |
| Fails A2 and A7 | 1 |
| Dealer fit has no fixed point | 1 |

**The family now has 13 configurations.**
- By number of market makers: one in 6 (09, 10, 11, 18, 20, 35), two in 4 (14, 22, 27, 30), three in 3
  (12, 19, 28). The single-dealer bias of DEVLOG 034 is gone.
- The fitted dealers' θ ranges from 0.24 to 1.19 (v2: 0.81), and ρ from 0.02 to 0.21.
- All fail A1, like v2. Candidate 27 also fails A5, which is allowed because v2 fails it too.

**The amendment's fallback mattered once.** It fitted candidate 33 (three dealers, v1 estimate
−16.5, fixed point θ = 0.39), which then failed A2 and A7. Every accepted configuration was fitted
by the original bisection, so the amendment changed no acceptance.

**Next.** This family is H, version 1, of the benchmark protocol. The C6 dry run scores C6's
versions in it.

---

## 037 · 2026-10-28 · Fix: agents' local simulator now runs the arena's market (v2)

**The bug, from step 4's switch to v2 (DEVLOG 033).**
- The arena passed v2's parameters to its own runs.
- `run_market.py` in the agents' workspace had no parameters, so it ran the engine's defaults, which
  are v1.
- In a v2 tournament, agents would have developed and tested in v1 and been scored in v2.

Found while freezing C6's bots for the reference panel. The final V4.1 Flash bot documents in its
docstring that it read the engine's source, took κ = 0.005 from it, and built its strategy on v1's
reversion to the opening level. That is the mechanism the attribution measured (DEVLOG 035). No
tournament has run on v2, so nothing is affected.

**Fix.**
- The runtime ships `market_params.json`, the parameters of the arena's default market.
- `run_market.py` loads it when `--market-params` is not given.
- The arena always passes `--market-params`, `{}` for v1, so a tournament never depends on that file.
- The evaluation tools also always pass it, so `Scenario()` is still v1.
- The agent-facing README says that local runs simulate the arena's market with these parameters.

**Verified.**
- A test checks that the shipped file equals the arena's default market. Another test checks that the
  runner uses the file by default and `{}` on request. 276 tests pass.
- Ten evaluation days of the starter, in v1 and in v2, are identical to the rankings run.
- The image was rebuilt. Its runtime files hash identically to the repository's, and inside it a
  plain `python run_market.py` reports v2's parameters.

---

## 036 · 2026-10-28 · Held-out generator, amendment 1: a fallback for the dealer fit

Committed before candidates 12 onward are drawn. The held-out family has three configurations, all
single-dealer. To enlarge it, the generator will evaluate 24 more candidates (12–35) from the same
random stream, with the same ranges, seeds and acceptance rule.

**Why the fit changes.** A pilot on the fit seeds re-examined the six failed fits of DEVLOG 034, with
the excess (estimated slope − θ) computed on a grid of θ from 0.05 to 4.8.
- In five of them the excess is negative at every θ: in those markets no learning dealer is a fixed
  point, and rejecting them is right.
- Candidate 00 (three dealers) has a fixed point near θ ≈ 0.78. Its bracket failed only because the
  upper end, the v1 estimate, is negative there (−6.25).

**Amendment.** `fit_flow_learning.py --scan`: when the upper end of the bracket fails, θ doubles
from 0.05 up to 6.4 until the excess turns negative, and the bisection runs on that bracket. A
bracket that holds is unchanged: re-fitted with `--scan`, candidate 09 gives identical records.
`heldout_markets.py` passes `--scan` from candidate 12 on (`AMENDED_FROM`) and gains `--start`,
which continues the stream and keeps the earlier entries of `summary.json`. Candidates 0–11 keep
their recorded outcome, as DEVLOG 034 fixed; with `--scan`, candidate 00 would fit at θ = 0.775.

Of the 24 new draws, 8 have one dealer, 9 two and 7 three.

---

## 035 · 2026-10-28 · C6's bots across markets: rankings and profit attribution

Report: [`results/c6-rankings.md`](results/c6-rankings.md).

**Code.**
- `tools/rankings.py` scores every distinct version of a tournament alone in v1, v2 and the
  held-out markets, inside the arena's image without network, and compares rankings with Kendall's
  τ. The progress worker accepts a market scenario and seed per job.
- `tools/attribution.py` splits a day's PnL exactly into spread, value and holding parts against the
  fundamental. It has unit tests, and the parts sum to the PnL.
- With `reveal_fundamental` the engine logs each bot's fills. Default day logs are unchanged, and
  the default market is byte-identical.
- `evaluate.Scenario(attribution=True)` attaches the parts to each day.
- `tools/attribute_versions.py` runs the attribution for chosen versions in Docker.

**Reproduction.** Re-run in v1 with the current engine, all 17 versions give daily PnL identical to
C6's progress evaluation.

**Findings.**
- **Rank agreement.** Kendall's τ between v1 and the held-out markets is −0.12 to −0.06; with v2 it is
  0.18.
- **V4 Flash.** The final bot beats the starter by $11.32 per day in v1 but loses to it by $16–83 per
  day in every other market.
  - The turn comes at round 12: the best bot in v1 (+$23.67) loses $17.85 in v2.
  - The cause is adverse selection, not inventory. The value part changes from −5.62 in v1 to −69.21
    in v2 (round 11: −12.36 and −30.10), while positions stay near flat.
- **V4.1 Flash.** Its final bot makes +$24.32 per day in v1 from holding, more than its total profit.
  That is v1's predictable fundamental reversion, which P5 removed: in v2 holding is −$5.57, not
  significant.

**Caveats.** Three single-dealer held-out markets; v2 bundles P1 and P5; 100 days per cell; one
tournament.

---

## 034 · 2026-10-28 · Held-out market configurations

`tools/heldout_markets.py` (committed before running, `838d41e`) drew 12 variations around v2. It
re-fitted P1's dealers in each and scored each on development seeds. **3 of 12 were accepted**:
candidates 09, 10 and 11, which pass A2, A3, A4, A6 and A7 and fail only A1, like v2. They are in
`markets/heldout/` (with `summary.json`), outside the runtime that agents see.

**Six candidates failed because the dealer fit did not converge.**
- P1's bisection assumes that dealers who barely learn (θ = 0.05) leave a positive slope of pricing
  error on surprise.
- With a random-walk fundamental (κ = 0) that can fail: such dealers' belief stays near the opening
  price while the value drifts 60–110 ticks away, and the estimated slope is negative.
- The bracket then does not exist. This is a limitation of P1's fitting method, not of the
  candidates. As fixed in advance, they are rejected, and the method is not changed after the fact.
  v2's own fit brackets.

**Three more candidates failed A7** (both sides quoted on fewer than 99% of steps); one of them also
failed A5.

**Selection bias.** All three accepted configurations have a single market maker, so the held-out
family leans towards single-dealer markets.

**Next.** Ranking stability of C6's bots across v1, v2 and the three held-out markets
(`tools/rankings.py`).

---

## 033 · 2026-10-28 · Step 4 begins: v2 is the arena's default market; image rebuilt

**The arena's default market is now v2.**
- A new game argument, `market`, names a market version; the default is `"v2"`.
- `markets/<name>.json` holds each version's parameters, and `v1` means the engine's defaults.
- `market_params` now holds overrides merged on top of the named version.
- The C6 config pins `market: v1`, so re-running it reproduces that tournament's market.

**Descriptions.**
- The agent-facing runtime README, the arena description and the reference page now say the
  fundamental "moves randomly and occasionally jumps", which is true of both versions.
- The reference page explains the difference between v1 and v2.

**Tools.** `evaluate.py` gains `--market` on the command line, defaulting to v2 like the arena.
`Scenario` keeps v1 as its programmatic default, so earlier evaluations such as C6's progress
evaluation reproduce unchanged.

**Docker.** The previous image is kept as `codeclash/marketclash:c6`, and `codeclash/marketclash` was
rebuilt from the current runtime.
- An offline smoke test (`--network none`) ran a 300-step v2 day, with the parameters passed through.
- The nine runtime files in the image hash identically to the repository's.

**Verified.** 272 tests pass, including new tests:
- the default command line carries v2's parameters;
- `market: v1` passes none;
- overrides merge into a version;
- unknown versions are rejected.

---

## 032 · 2026-10-28 · v2 frozen and scored on validation block 1

v2 is v1 + P1 + P5, frozen as [`markets/v2.json`](../codeclash/arenas/marketclash/markets/v2.json):
κ = 0, and dealers with θ = 0.8105 and ρ = 0.1364, fitted in the κ = 0 market. The arena's default
market is still v1; switching is a step-4 decision. The scorecard uses validation block 1 (seeds
10,100,000–10,100,199), used here for the first time and now in the protocol's registry:
[`results/scorecard-v2.md`](results/scorecard-v2.md).

**Tier A: 5 of 7.**
- **A1 fails**, as expected. The largest deviation is −0.267 (20-step returns, lag 3; interval −0.30
  to −0.23). On development days it was −0.258.
- **A5 fails, which development days did not show.** A 16-share metaorder over 100 steps moves the
  price by +1.72 ticks, with an interval from −1.38 to +4.70. On development days it was +8.17 (5.64
  to 10.59). Larger orders are significant on both seed sets.
  - v2's response to small, slow orders is weak relative to its noise, and the development result did
    not replicate.
  - Following the protocol, it is reported and v2 is not changed in response.
- **A2, A3, A4, A6 and A7 pass.** A2: no simple strategy earns; the best is −$15.48 per day. A4: the
  oracle beats the best public strategy by $92.49. A7: 99.37% of steps are two-sided.

**Compared with v1's official scorecard (block 0).**
- v1 failed A1 (+0.44) and A2: 20-step momentum earned +$6.79.
- v2 fails A1 (−0.27) and A5.
- v2 removes the free lunch, but weakens the measurable response to small slow orders.

**Tier B.** Consistent: heavy tails, volatility clustering at lags 1 and 5, the volume–volatility
correlation, conditional tails, and sign memory at lag 10. Inconsistent: sign memory at lags 1 and
100, and the impact exponent.

---

## 031 · 2026-10-28 · P4 re-test: rejected again

Report: [`results/p4-retest-dev.md`](results/p4-retest-dev.md). Code (`902ffc0`, before measuring): the
κ → 0 limit of the learning traders' Kalman prior, with a unit test. κ > 0 is computed as before.

- **A1's largest deviation does not fall.** It is 0.258435 against the baseline's 0.257675. They
  agree to three decimals, so the values were recomputed unrounded on the same 200 days. The
  difference is far inside the ±0.03 uncertainty.
- **A2–A7 pass.** P4 is rejected under addendum 1.
- **The pattern of the first test repeats.** The 10–20-step trend halves (10-step lag 1: 0.18 → 0.09),
  the 100-step reversal shrinks (−0.30 → −0.25), and the 50-step reversal deepens (−0.23 → −0.26).
- **Side effects.** Market makers lose more ($100.57 per day). Kurtosis rises to 32.5.

**Step 2 so far.** Five mechanisms have been tested on the same development seeds, and P1 and P5 were
adopted. Since P1, A1's largest deviation has stayed between 0.26 and 0.29, with predictability moving
between horizons. A2 passes, and ABIDES's standard configuration fails A1 at a similar size.

**Open.** Freeze v2 = v1 + P1 + P5 and score it on validation block 1, or keep searching mechanisms
on the same development days.

---

## 030 · 2026-10-28 · P4 addendum: re-test on v1 + P1 + P5

Committed before measuring: [`doc/proposals/p4-learning-value-traders.md`](doc/proposals/p4-learning-value-traders.md),
addendum 1.
- **Baseline:** v1 + P1 + P5.
- **Traders' model:** κ = 0, the market's value, with the κ → 0 limit of the Kalman prior variance
  (v + δ·s²), since the current formula is 0/0 there.
- **One variant:** at κ = 0 the closing value equals the current estimate, so P4 and its ablation
  coincide.
- **Adoption:** A1's largest deviation below 0.26, and no Tier A pass lost.

---

## 029 · 2026-10-28 · ABIDES RMSC04 under MarketClash's protocol (part 2): strategies

Report: [`results/abides-rmsc04.md`](results/abides-rmsc04.md).

**Code.**
- MarketClash's reference strategies moved from `diagnose_market.py` and `validate_market.py` into
  `tools/zoo.py`. It is Python 3.9-compatible and imports nothing from the runtime. Before and after
  the move, all 18 strategies gave identical PnL on three development days.
- `abides_reference/run_rmsc04_strategies.py` runs each strategy as one extra ABIDES agent.
  - The agent wakes every 1.8 s, sees the top five levels and the last step's taker volume, and
    trades with the arena's limits.
  - Immediate-or-cancel orders are emulated by cancelling the rest at the next wake-up.
- `score_abides_strategies.py` applies A2–A4.

**Results** (18 strategies, 200 sessions each, seeds from 20,000,000).
- **A2 fails.** Three public strategies earn significantly: the book-imbalance taker (+$7.45 per
  day), 100-step momentum (+$6.57) and 50-step momentum (+$3.61). The momentum gains match ABIDES's
  positive autocorrelation at 50–100 steps. The imbalance gain is the large-tick effect: the median
  spread is 1 cent.
- **A3 passes**: round trips lose $0.37–1.11 per day.
- **A4 passes**: the oracle earns +$87.27, against +$7.45 for the best public strategy (unpaired).
- **The market makers lose**: naive −$8.17, inventory-aware −$7.31.

**Scorecard.** ABIDES RMSC04 fails A1, A2 and A6 (self-trades), passes A3, A4 and A7, and A5 is not
measured. MarketClash's development market (v1 + P1 + P5) fails only A1, with a similar largest
deviation (0.26 against 0.24). The comparison holds under the stated time mapping (1 step = 1.8 s).

---

## 028 · 2026-10-28 · P5 measured: adopted for development

Report: [`results/p5-dev.md`](results/p5-dev.md). With κ = 0, P1's re-fit gives θ = 0.811 and
ρ = 0.136.

- **The adoption rule is met.** A1's largest deviation falls from 0.29 to 0.26, and A2–A7 all still
  pass (A7: 99.32%).
- **The new development baseline is v1 + P1 + P5.**
- **The inherited part of the reversal was small.**
  - The 100-step reversal shrinks from −0.39 to −0.30, the 50-step one from −0.26 to −0.23.
  - The 10–20-step trend also weakens: 0.24 → 0.18 at 10 steps.
  - What remains comes from trading itself.
- **Side effects.** Market makers lose $49.80 per day (from $1.80) and noise traders $128.30 (from
  $62.38). The naive market-maker strategy no longer earns, and the oracle earns more ($90.65).
- **Sensitivity** (κ = 0.0005, not used to choose): largest deviation 0.29.

**Next.** As fixed in P5, re-test P4, P2 and P3 on the new baseline, each with an addendum committed
first. P4 needs the κ → 0 limit of its Kalman prior.

---

## 027 · 2026-10-28 · Proposal P5: a fundamental that does not revert within the day

Committed before any measurement: [`doc/proposals/p5-martingale-fundamental.md`](doc/proposals/p5-martingale-fundamental.md).

- **Change.** The fundamental's intraday mean reversion goes from κ = 0.005 per step (a half-life of
  about 140 steps) to κ = 0. Diffusion, jumps and the random daily level are unchanged.
- **Justification, independent of A1.**
  - The fundamental is the payoff, and a rational expectation of a payoff is a martingale
    (Samuelson 1965; Kyle 1985; Glosten & Milgrom 1985).
  - The validation review questioned v1's reverting value before these results.
  - ABIDES's oracle is effectively a random walk within a session.
- **Expected.**
  - The 50–100-step reversal shrinks, so A1's largest deviation falls.
  - A2 is uncertain: persistent moves may feed momentum traders.
  - The day's fundamental volatility rises to about 1%.
- **Adoption.** The protocol's rule against v1 + P1.
- **If adopted,** P4, P2 and P3 may be re-tested on the new baseline, each with an addendum committed
  first.

---

## 026 · 2026-10-28 · ABIDES RMSC04 under MarketClash's statistics (part 1)

The original ABIDES runs outside the repository, in its own environment with its pinned
dependencies: `abides-jpmc-public` at `f9cbe51`, Python 3.9, pomegranate 0.14.4, since 0.14.5 is no
longer on PyPI. Instructions are in `tools/abides_reference/README.md`.
- `run_rmsc04.py` runs `build_config`'s default 30-minute session and exports each one, mapped onto
  1,000 steps of 1.8 s.
- `score_abides.py` applies `validate_market.py`'s statistics to the export.

The run covers 200 sessions with seeds from 20,000,000; raw values are in
`results/abides/rmsc04-score.json`.

- **A1 fails.** The largest autocorrelation is +0.24 (interval 0.21–0.28) for 50-step (90-s) returns
  at lag 1. 100-step returns give +0.20, 20-step returns +0.09 and +0.12 at lags 1–2, and 5-step
  returns −0.10.
- **A6 fails as a check of the engine.** Self-trades occur on 107 of 200 days, because ABIDES has no
  self-trade prevention. Shares and cash are conserved.
- **A7 passes** (99.16% two-sided).
- **Tier B:**
  - consistent: heavy tails (kurtosis 50), |r| autocorrelation at lag 1 (0.21), conditional tails,
    and order-sign memory at lags 1 and 10;
  - inconsistent: |r| autocorrelation at lag 10 (−0.03) and the volume–|r| correlation (−0.03). The
    second matches "Get Real";
  - inconclusive: the tail index (2.05) and sign memory at lag 100.
- **Other values:**
  - sign memory comes from herding, not splitting (lag-10 split: 0.005 same trader, 0.040 other
    traders of the same type);
  - the median spread is 1 tick;
  - value agents earn $582 per day, while noise traders lose $251, market makers $247 and momentum
    traders $83;
  - there are 1.30 cancellations per trade.

The verified noise and momentum timing (45–58 noise orders per session; first momentum fill at
steps 864–888) is now in `doc/background-models.md`.

**Next.** Part 2: the strategy checks A2–A4 with MarketClash's own strategies running as ABIDES
agents.

---

## 025 · 2026-10-28 · Correction to entry 024: RMSC04's value agents do learn

Entry 024 said RMSC04 disables the value agents' Kalman learning. It does not.
- RMSC04's `sigma_s = 0` goes into the oracle's parameters (`configs/rmsc04.py`, line 127).
- The value agents are built without it (lines 190–205), so they keep the class default of 100,000.
- After a typical wait their prior variance dwarfs the observation variance (1,000). Their estimate
  is in effect the latest noisy observation, with a standard deviation of about 32 cents.

The error came from reading a fetched summary of the config instead of the source. It was caught by
running RMSC04 locally, where prices followed the fundamental. Since then the pinned repository is
cloned at `third_party/abides-jpmc-public` and checked directly. The oracle's correction in entry 024
stands. `doc/background-models.md` is corrected again.

---

## 024 · 2026-10-28 · Corrections to the ABIDES description

Re-read before porting ABIDES's RMSC04 population, from `abides-jpmc-public` at `f9cbe51`: the config,
the oracle, and the value, noise, momentum and adaptive market-maker agents.
[`doc/background-models.md`](doc/background-models.md) had two errors, now corrected:

- **The oracle is not "close to" v1's fundamental.** Its reversion rate of 1.67e-16 per nanosecond gives
  a half-life of about 48 days, so within a session it is effectively a random walk (about 67 cents
  standard deviation over the default 30 minutes, on $1,000). v1's fundamental reverts with a
  half-life of about 140 of 1,000 steps, around a mean the opening price reveals.
- **RMSC04's value agents do not learn.** The class has a Kalman update, but RMSC04 sets `sigma_s = 0`,
  and the initial variance is 0. The gain is therefore zero, and the agents value the asset at `r_bar`
  all session.

Also recorded:
- the market makers' ladder (10 levels, adaptive window, flow-imbalance skew, 2.5% of 60-s volume);
- the order-size mixture (mostly about 100 shares);
- that momentum agents need about 31 minutes of observations, longer than the default 30-minute
  session.

---

## 023 · 2026-10-27 · P3 and P4 measured: both rejected

Report: [`results/p3-p4-dev.md`](results/p3-p4-dev.md).

**Implementation** (`0524b42`, committed before measuring): `NoiseTrader.replenish` and
`FundamentalTrader.learn`, both off by default, with unit tests. `MarketState.n_steps` was added. On
three checked days the default market's logs are byte-identical to the previous commit's.

**P3, replenishing limit orders (α = 0.5).**
- A1's largest deviation falls slightly, from 0.29 to 0.27; in the random-side control it rises to
  0.36.
- But A2 fails: 20-step momentum earns +$5.44 per day.
- A5 also fails narrowly: 16-share metaorders over 100 steps have an interval from −0.03 to +8.05
  ticks.
- Rejected. A7 rises to 99.87%. Impact did not become concave, and order-sign memory doubled.

**P4, fundamental traders that learn and value at the close.**
- Positive autocorrelation at 5–20 steps vanishes (10-step lag 1: 0.24 → 0.02), and all other Tier
  A checks pass.
- But the 50-step reversal deepens (−0.26 → −0.33), so A1's largest deviation rises. Rejected.
- As predicted, a jump hardly reaches the mid (14% after 50 steps), and the informed trader's profit
  falls from $27.6 to $5.5 per day.
- The ablation that values at the current estimate would have met the rule (0.25). It is reported,
  not adopted, because the decision was fixed on the full P4.

**Across P1–P4.** Wherever the short-horizon trend weakens, a reversal at 50–100 steps remains and
becomes A1's binding deviation (100-step lag 1: −0.30 to −0.41 in every variant). Part of it is
plausibly inherited from the fundamental's own intraday mean reversion (−0.18 at 100 steps). Part may
come from flow-driven price deviations that decay over about 50–100 steps.

**Open.**
- A diagnostic, before any further mechanism: a martingale fundamental (no intraday reversion) under
  v1 + P1 and P4, and the decay of flow-driven deviations.
- P2 can be re-tested on any new baseline.

---

## 022 · 2026-10-27 · Proposals P3 and P4

Both mechanisms are tested, each separately against the v1 + P1 baseline. Both proposals are
committed before any code or measurement.

- **[P3](doc/proposals/p3-replenishing-liquidity.md): replenishing limit orders** (Mastromatteo,
  Tóth & Bouchaud 2014).
  - After net taker flow, a noise trader's limit order goes, with probability α = 0.5, passively to
    the consumed side. The order count is unchanged.
  - Control: the same passive orders on a random side.
  - Adoption: A1's largest deviation falls, by more than in the control, and no Tier A pass is lost.
  - Motivated by P2's finding that supply does not respond to demand.
- **[P4](doc/proposals/p4-learning-value-traders.md): fundamental traders that learn** (the ABIDES
  value agent's Kalman update).
  - They estimate value from noisy observations under the fundamental's own model, and value the
    asset at its expected closing level, since positions are marked at the close. There is no new
    free parameter.
  - Ablation: valuing at the current estimate instead.
  - Adoption: the protocol's rule.
  - Risk named in advance: A4 could fail, because the oracle trades on today's fundamental while the
    payoff is the closing one.

---

## 021 · 2026-10-27 · P2 measured: rejected

Report: [`results/p2-dev.md`](results/p2-dev.md).

**Code.**
- The `institution` background type in `runtime/market/background.py`, with a unit test. It is off
  unless listed in the background specification, and has a `shuffle_sides` control that draws the
  same random numbers.
- `fit_flow_learning.py` and `diagnose_market.py` take `--background` and `--market-params`.
- `diagnose_market.py` gains a `decay` section: sign memory at lags 10–1,000 and its power-law
  exponent with a day-bootstrap interval.
- `acf_at` moved from `validate_market.py` to `diagnose_market.py`, which `validate_market.py`
  imports anyway.

**Result for 5 institutions, P1 re-fitted (θ 0.631, ρ 0.092).** Three of the four adoption conditions
are met:
- the lag-10 sign split is dominated by "same trader" (0.025);
- lag-100 sign memory exceeds the control's (0.008 against 0.002);
- A1's largest deviation falls from −0.29 to −0.18.

The fourth fails: **A7 drops to 98.79% two-sided, below 99%.** P2 is rejected, and the baseline stays
v1 + P1.

**Other findings.**
- The dealers now earn: −$1.80 becomes +$46.13 per day, paid mainly by the institutions (−$88.66).
- The book thins with the institutions' volume, split or not. A7 is 99.27% with 2 institutions,
  99.06% for the control, 98.79% with 5 and 97.52% with 10. With 10 institutions A4 also fails.
  Liquidity supply does not respond to demand.
- The control improves A1 almost as much (−0.21). Most of that gain comes from the added uninformed
  volume, which lowers the dealers' fitted θ.
- The sign-decay exponent (0.85; interval 0.39–1.35) cannot separate treatment from control.

**Open.** The next proposal: the planned P3 (value-based liquidity), or liquidity that replenishes
the consumed side (Mastromatteo, Tóth & Bouchaud 2014), which targets the thinning seen here.

---

## 020 · 2026-10-27 · Proposal P2: institutions that split parent orders

The second mechanism proposal, committed before any code or measurement:
[`doc/proposals/p2-order-splitting-institutions.md`](doc/proposals/p2-order-splitting-institutions.md).

- **Mechanism.** A new background type, `institution`. Each institution always works one parent order
  of random side. Sizes are Pareto-tailed with α = 1.5 (Bershova & Rakhlin 2013; Sato & Kanazawa
  2023), capped at 10% of daily volume. Orders are executed in one-share child orders at 0.25 per
  step. Institutions ignore prices and the fundamental.
- **Target.** The source of order-sign memory. Real markets get it from splitting (Tóth et al. 2015),
  v1 from herding. The second target is an economic payer for liquidity provision.
- **Control.** Identical institutions whose child orders draw their side afresh: same volume, no
  persistence.
- **P1's θ and ρ are re-fitted** in each market with P1's own method. The dealers' rule is unchanged.
- **Adoption rule** (P2 targets Tier B, so it is fixed in the proposal):
  1. the lag-10 sign split is dominated by "same trader";
  2. lag-100 sign memory exceeds the control's;
  3. no Tier A pass is lost;
  4. A1's largest deviation grows by at most 0.05.
- **Expected:** A1 and A2 are uncertain and may get worse. One-step-ahead dealers cannot anticipate
  long-memory flow, which is the classic route to trends.

---

## 019 · 2026-10-27 · P1 measured: adopted for development

Report: [`results/p1-dev.md`](results/p1-dev.md). Code (committed before measuring, `1b9f04f`):
- the `MarketMaker` options `belief_impact` and `flow_persistence`, off by default, with a unit test;
- `tools/fit_flow_learning.py`.

**Fit.**
- The proposal's plain fixed-point iteration diverged and ended at θ = −0.23. With large θ the dealers
  follow noise flow, their belief drifts about 100 ticks from value, and the slope estimated there is
  small.
- Amendment 1 (bisection for the same fixed point) was committed before any Tier A or Tier B
  measurement. It gives θ = 0.777 ticks per share and ρ = 0.130.
- At that point the dealers' belief is 29.5 ticks RMS from value, against 19.4 for v1's mid.

**Development scorecards** (200 days from 5,000,000).
- **A2 now passes.** 20-step momentum goes from +$6.30 to −$25.22 per day.
- **A1 still fails, but less.** The largest deviation falls from 0.44 to 0.29: 10- and 20-step
  autocorrelations fall from 0.37 and 0.44 to 0.24 and 0.25, but 50-step returns now reverse (−0.26).
- **Every other Tier A check still passes.**
- **The reversal does not pay.** Contrarian strategies (new zoo entries, outside protocol 1.0's A2
  list) lose $28–50 per day.
- **Pre-registered expectations:** 9 of 12 hit. The misses: the oracle earned more, not less; the gap
  half-life did not shorten; lag-10 sign memory rose slightly.

**Sensitivity** (reported, not used to choose θ).
- At 0.5× θ the autocorrelation is closest to zero from 10 steps on (largest deviation 0.19), and the
  dealers earn $63 per day.
- At 2× θ the market breaks: A2 fails (mean reversion earns $34–41), A7 fails (98.9% two-sided),
  the dealers lose $662 per day, and their belief is 106 ticks RMS from value.

**Decision.** The adoption rule is met: A2 improves, A1's worst value falls, and no Tier A pass is
lost. P1 is adopted for development, and P2 and P3 are measured on top of it.

**Open.**
- The fitted θ lies near an unstable regime.
- The dealers lose money with v1's fixed spread.
- Order-sign memory still comes from herding.

---

## 018 · 2026-10-27 · Proposal P1: market makers that learn from order-flow surprises

Step 2 begins with the first mechanism proposal, committed before any code or measurement:
[`doc/proposals/p1-flow-surprise-market-maker.md`](doc/proposals/p1-flow-surprise-market-maker.md).

- **Mechanism.** The background market makers centre their quotes on a belief μ instead of the mid.
  μ moves by θ times the unexpected part of the previous step's net taker flow, with an AR(1) forecast
  ρ (Madhavan, Richardson & Roomans 1997; Glosten & Milgrom 1985; Kyle 1985). Everything else is
  unchanged, and the mechanism is off by default.
- **Parameters.** ρ is the lag-1 autocorrelation of flow. θ is the least-squares slope of the dealers'
  pricing error on the surprise. Both are estimated on development seeds, iterated to a fixed point
  in the market that uses them.
- **Expected effects.** Written for every Tier A check and for B1, B3, B6, B7 and B9.
- **Adoption rule.** P1 is adopted if A1 or A2 improves and no Tier A pass turns into a failure.

Roadmap after the protocol:
- step 2: mechanisms P1–P3, then a frozen v2 market scored on validation block 1;
- step 3: a faithful ABIDES RMSC04 population as a reference market;
- step 4: benchmark checks (held-out configurations, frozen panel, ranking stability, profit
  attribution);
- step 5: tournaments with several models;
- step 6: analysis and writing.

---

## 017 · 2026-10-27 · v1 scorecard under protocol 1.0

First scorecard, on validation block 0, run after the protocol was committed (`472ed26`). Report:
[`results/scorecard-v1.md`](results/scorecard-v1.md); raw values: `results/scorecard-v1.json`.

**Tier A: 5 of 7 pass.**
- **A1 fails.** The worst autocorrelation is 0.44 (interval 0.42–0.47) for 20-step returns at lag 1.
- **A2 fails.** 20-step momentum earns +$6.79/day (Bonferroni interval +3.64 to +9.82); the other seven
  strategies do not.
- **A3–A7 pass:**
  - the round trips lose $1.35–6.46/day;
  - the oracle beats the naive market maker by +$52.20/day;
  - impact is significant from 16 shares, with exponents 0.95 and 1.00;
  - accounting is exact on every day;
  - both sides are quoted on 99.7% of steps.

**Tier B.**
- Consistent with the reference:
  - B1 heavy tails (tail index 3.38);
  - B3 volatility clustering at lags 1, 5 and 10;
  - B4 volume–volatility;
  - B5 conditional tails;
  - B6 order signs at lags 10 and 100.
- Inconsistent:
  - B6 at lag 1 (−0.015 per taker order);
  - B7 impact exponents (about 1, against 0.4–0.7).

**New in this run: who pays whom (B16, B12).** Per day:
- fundamental traders earn +$79;
- the informed trader earns +$22;
- market makers earn +$5;
- momentum traders lose −$36;
- noise traders lose −$70.

The fundamental traders' resting orders gain 5.9 ticks per share against the mid 50 steps later.
The noise traders' resting orders lose 4.0: they are the ones picked off.

**Changed after the run, presentation only.** The scorecard table gains a "measured" column. Cell
text escapes `|`. Values are converted to plain types, which removes `np.float64(...)` from the
rendered lists. The report was re-rendered from the saved JSON; no criterion or computation changed,
and block 0 was not run again.

**Open.** Step 2: mechanism proposals, each committed before it is measured on development seeds.

---

## 016 · 2026-10-27 · Market validation protocol 1.0

Step 1 of the plan in entry 015: a tiered protocol, fixed before the market model changes again.
Document: [`doc/validation-protocol.md`](doc/validation-protocol.md); implementation:
`tools/validate_market.py`, whose constants are the criteria. This commit precedes the first
scorecard on purpose: the criteria are recorded before any validation-block result exists.

- **Tier A, must pass:**
  - A1, returns are not predictable at 5- to 50-step horizons;
  - A2, eight fixed public taker strategies do not earn;
  - A3, a push-and-reverse round trip does not earn;
  - A4, an oracle earns more than the best public strategy;
  - A5, impact responds to orders and grows with size;
  - A6, accounting is sound;
  - A7, the book stays two-sided.
- **Tier B, reported with intervals:** 16 facts, labelled consistent, inconsistent or inconclusive
  where the literature gives a reference range.
- **Tier C, reported only:** gain/loss asymmetry, leverage, long memory of volatility, U-shape, hump,
  cancellation ratio, each with the reason it is not required.
- **Seeds.** Each reported scorecard uses its own validation block (10,000,000 + 100,000·K), listed
  in a registry. `--dev` runs on development seeds.
- **Changing the model.** A proposal (mechanism, justification, parameter source, expected effect
  on every Tier A check) is committed before it is measured. Mechanisms are tested one at a time with
  ablations. A mechanism is kept only if no Tier A pass becomes a fail.
- **One criterion revised during the tool's smoke tests, before any validation run.** A5 first
  required every metaorder size to have a significant impact. The smallest sizes (4–8 shares) move
  the mid by about a tick, which even 200 days cannot resolve (diagnostics: +0.51, interval −0.24 to
  +1.22). A5 now requires significance from 16 shares, plus an impact exponent significantly above
  zero.
- **Other code changes.**
  - `diagnose_market.py`: `day_record` split out of `simulate_day`; `impact_day` takes the
    background and market parameters.
  - The README lists the new tools and documents.
- **Smoke tests.** The first 12-day smoke test ran on validation block 99, before `--dev` existed.
  Block 99 is retired in the registry.

---

## 015 · 2026-10-27 · Validation review and step-0 diagnostics

**Validation review.** Four deep-research responses on how to design and validate the market are
summarized in [`doc/validation-review.md`](doc/validation-review.md); the reports themselves are not
included. They agree on four points:
- replace the pass count with checks tied to the benchmark's purpose;
- fix return predictability first;
- treat the square-root law as a metaorder property;
- stay single-asset for now.

They also corrected entry 013. ABIDES's value agents price relative to the book, and its market makers
quote around the mid, so "anchor on value" does not explain ABIDES's failure, nor would it fix ours.
[`doc/background-models.md`](doc/background-models.md) now says so.

**Step 0: measurements only.** New tool `tools/diagnose_market.py`. It uses development seeds from
5,000,000, which calibration and validation never use. Report: [`results/diagnostics-v1.md`](results/diagnostics-v1.md).
- **News absorption is slow, then overshoots.** After a fundamental jump the mid has moved 12% of the
  way after 10 steps and 71% after 50, then passes the fundamental. 10-step return autocorrelation is
  0.84 after jumps and 0.17 in quiet periods.
- **Liquidity that follows the mid drives the trend.** Market makers requoting every step raise the
  10-step autocorrelation from 0.37 to 0.60; requoting every 10 steps lowers it to 0.08. Without
  momentum traders it is 0.20, and their window does not move the 20-step peak.
- **Order-sign memory comes from herding, not splitting.** At lags 10–100 most of it comes from
  different momentum or fundamental traders trading the same way. Per fill, lag 1 is inflated (0.19)
  by orders that walk several resting orders; per taker order it is −0.01.
- **Impact is linear at every duration** (exponent 0.98–1.14 for 25–200 steps) and fully transient:
  it reverses within 100 steps, overshoots slightly, and is gone after 300.
- **Nobody re-prices on information.** 43% of noise traders' and 63% of fundamental traders' limit
  orders trade on arrival. Cancellations are 0.42 per trade, as in M6.
- **Exploitability zoo.** Public-information strategies that earn:
  - the naive market maker, +$13.17/day;
  - the starter bot, +$5.19;
  - 20-step momentum, +$6.30.

  An oracle that knows the fundamental earns +$62.55. In-process baselines match the subprocess
  evaluation within noise.

**Found in the C6 logs.** V4.1 Flash read `market/background.py` in all 15 rounds, V4 Flash in 8.
Final evaluations should use background configurations the agents have not seen.

**Verified.**
- The diagnostics reproduce the validation-day autocorrelation (0.37, 0.32, 0.20 against 0.36, 0.31,
  0.20) and M6 (0.42).
- The sign decomposition's parts sum to the total.
- The metaorder relaxation intervals were computed separately for the three largest sizes.
- `pytest tests/arenas tests/test_internet_control.py`: 266 passed.

**Open.**
- Fix the tiered validation protocol before changing the model.
- Then test mechanisms one at a time, under the criterion in the review:
  - market makers that update on unexpected order flow;
  - value-based liquidity;
  - a trader that splits parent orders.

---

## 014 · 2026-10-27 · Extended market facts of the v1 market

Added `tools/market_facts.py`, which measures the four facts of Cont (2001) not covered by
`stylized_facts.py` (C1–C4) and six order-book regularities (M1–M6). Criteria are fixed in the file.
The run uses background-only days in-process, plus our own probe trader for the impact experiment,
which compares each day with the same day without the metaorder (common random numbers).

**One criteria change before the full run.** After a 10-day smoke run, C1 and C2 were made stricter:
they first passed whenever the statistic was below zero, which a symmetric model does half the time.
They now require significance under a bootstrap over days.

Report: [`results/market-facts-v1.md`](results/market-facts-v1.md). On 200 validation days, the v1
market passes C4 (conditional heavy tails), M1 (long memory of order signs, partly mechanical) and M4
(clustered activity, weakly). It fails:
- C1 gain/loss asymmetry and C2 leverage effect: the model is symmetric by construction;
- C3 long memory of volatility: decay exponent 1.6;
- M2 square-root impact: impact is linear, exponent 1.11;
- M3 hump-shaped depth: the profile is flat after the best price;
- M5 intraday U-shape;
- M6 cancellations exceed trades: 0.42 cancellations per trade.

Together with F1–F5, v1 passes 6 of 15 facts.

---

## 013 · 2026-10-27 · How established simulators build their background markets

The calibration attempt in entry 011 added mechanisms until most stylized-fact checks passed. That
risks designing the market to fit the test. Instead, I read the background-trader code of ABIDES-JPMC
(`f9cbe51`), PAMS (`6cd5381`) and PyMarketSim (`336cfae`) at their pinned commits (read only, not
run), plus the ABIDES stylized-facts paper ("Get Real", arXiv:1912.04941). Summary:
[`doc/background-models.md`](doc/background-models.md).

- **The common design.** In all three, the bulk of the background liquidity is anchored on an
  estimate of the fundamental:
  - ABIDES: 102 value agents with Kalman-filtered estimates. Its 1,000 noise agents only take
    liquidity, once a day each.
  - PAMS: heterogeneous FCN agents that order at their own expected price.
  - PyMarketSim: ZI agents pricing at their estimate plus a private value.
- **What MarketClash v1 does differently.** Its main liquidity, the noise traders, is anchored on
  the mid. Its fundamental traders redraw a noisy estimate with no learning. This is the cause of
  the trending returns found in entry 011's ablations.
- **What established models achieve.** Even they do not reproduce every stylized fact. ABIDES
  configurations failed absence of autocorrelation, the volume–volatility correlation and the
  intraday volume shape. PAMS's fat tails come partly from one-sided-book spikes. Validation should
  report what a faithful model reproduces.
- **Status.** The entry-011 candidate (value-anchored market makers plus an activity process) is
  marked as not recommended in `results/calibration.md`. Its options stay in the engine, off by
  default.
- **Options for the background,** each implemented from its published description with published
  parameters:
  1. a scaled ABIDES RMSC04 population;
  2. FCN agents (Chiarella & Iori, 2002);
  3. Wellman ZI with private values.

  The choice is open.

---

## 012 · 2026-10-27 · v1 release

- Tagged `v1` and created the GitHub Release from the v1 section of `RELEASE_NOTES.md`. All v1
  checkpoint criteria pass (C0–C6). The README status now says v1.
- Tournament and evaluation logs stay local (`logs/`, gitignored), with archives
  `logs/c6-logs-2026-10-27.tar.gz` and `logs/c6-progress-2026-10-27.tar.gz`. They are not attached
  to the release.

---

## 011 · 2026-10-27 · Market calibration (stylized facts) and the round-14 mechanism

### Stylized facts

Added `tools/stylized_facts.py`, which tests proposal validation (a). Five criteria (F1–F5 after
Cont 2001) are fixed in the file, and seeds are split: calibration from 3,000,000, validation from
4,000,000.

**One measurement fix after the first run (thresholds unchanged).** The within-day shuffle null for
volatility clustering came out at 0.05 instead of about zero, because days differ in overall
activity. Absolute returns and volume are now also normalized per day, and the null is about zero.

Full report: [`results/calibration.md`](results/calibration.md).

**v1 fails F1 and F4.**
- F1: returns are strongly autocorrelated (lags 1–3: 0.36, 0.31, 0.20), and the price lags the
  fundamental by 13 ticks on average. This is the predictability the reference momentum strategy
  earned from.
- F4: volatility clustering dies out after about 4 bars.

**Two textbook mechanisms did not help** (30-point grid, `tools/calibrate_market.py`):
- market makers that learn from order flow (Kyle λ from 0 to 3 ticks per share);
- a latent activity process (mixture of distributions, sd up to 0.8).

Lag-1 autocorrelation stayed at 0.38–0.47.

**Ablations found the cause.** Every liquidity provider anchors on the current mid, so imbalances
feed on themselves:
- removing momentum traders brings lag 1 from 0.35 to 0.15;
- market makers that requote every step raise it to 0.60.

Market makers that anchor on a noisy estimate of value (a new `value_weight` option: dealers are
the best-informed participants about short-term value) bring the autocorrelation to about zero.

**Candidate.** Value-anchored market makers (noise 3 ticks), activity sd 1.0 with a 300-step
half-life, and fundamental sd 3 ticks per step. On the held-out validation days it passes F1, F2,
F3 and F5:

| Metric | v1 | Candidate |
|---|---|---|
| Max \|return ACF\| | 0.36 | 0.056 |
| Tail index | 3.67 | 2.29 |
| Mean \|mid − fundamental\| | 13.3 ticks | 6.1 ticks |

F4 still fails: clustering above 0.05 only up to lag 3. With 1,000-step independent days, most
activity variation falls between days, and per-day normalization removes it.

**The strategy landscape changes** in the candidate market:
- naive market maker +$18.0/day;
- inventory-aware market maker +$11.1, up from −$0.2;
- momentum −$30.3, down from +$5.9;
- mean reversion −$4.7.

Only liquidity provision earns, which narrows the strategy space.

**Not adopted as default.** That decision is open, because it changes every later experiment.

### Engine options

All new options are off by default, and the default market is byte-identical to the C6 tournament's
engine (checked on three days with two reference bots):

- `--market-params` (runner) and `market_params` (arena game argument), carrying three groups:
  - `fundamental`: arguments for the fundamental process;
  - `activity`: the new `Activity` process;
  - `traders`: arguments per background trader type.
- Market makers gained `flow_impact` and `flow_half_life` (learning from order flow) and
  `value_weight` and `value_noise_sd` (anchoring on value).
- The fundamental's diffusion and jump rate scale with activity, and so does the noise traders'
  order rate.
- `tools/evaluate.py` accepts `market_params` in its `Scenario`.

Tests: defaults equal explicit zero parameters, unknown groups and trader types are rejected, and
value-anchored market makers track the fundamental more closely. `pytest`: 266 passed.

### The round-14 mechanism

Added `tools/matchup.py`. It runs two bots together and each one alone on the same days, inside
the arena image, and measures for each bot: time at the best price, volume, edge per share, markout
and counterparties. Report: [`results/c6-matchup-r14-r8.md`](results/c6-matchup-r14-r8.md).

V4 Flash's round-14 bot quotes tighter, faster and larger than its round-8 bot. Over 20 days
together:
- it holds the best price on 76% of steps and pushes round 8 from 58% to 25%;
- round 8's volume falls by 57%;
- round 8's remaining fills are adversely selected: markout −1.46 ticks per share instead of −0.58;
- round 8 goes from +$14.35 to −$9.01 per day, while round 14 is barely affected.

The head-to-head win is competition for the same uninformed flow, not better trading against the
market. This is a concrete mechanism behind the gap between head-to-head and static progress (RQ1).

---

## 010 · 2026-10-27 · Progress evaluation of the C6 tournament

Added `tools/progress.py`, which implements the proposal's three scores for a finished tournament.

- **Rebuilding versions.** For every player and round, the codebase that traded is rebuilt by
  applying `full_diff` from `changes_r*.json` to the runtime at the tournament's commit.
  - Each rebuild is cross-checked against the `trader.py` content recorded in the same file.
  - Rounds are merged when `trader.py` and the local modules it imports hash equal.
  - Result: 15 distinct versions for V4 Flash (round 15 equals round 14) and 3 for V4.1 Flash
    (rounds 0, 3 and 4; rounds 5–15 reuse round 4).
- **Scores.** All runs use evaluation seeds, which agents never saw:
  - static: each version alone with the background, 200 days;
  - progress: each version head-to-head against every earlier version of the same player, 50 days
    per pair;
  - versus opponent: each version against the opponent's final version, 100 days;
  - control: two rounds with identical code, which should score zero (proposal validation (d)).
- **Isolation.** The bots are agent-written code, so all 146 lineups (10,900 days) ran inside the
  arena image with `--network none`. That took about an hour on the 4-CPU colima VM and no API
  cost.

Two bugs found on the way, both fixed before any result was used:
- **`git apply` silently did nothing.** Run inside a subdirectory of an enclosing repository (the
  work directory is under `logs/`), it skips every path outside that subdirectory without an error,
  so every "version" was the starter code. The `trader.py` cross-check caught this in round 1. The
  fix sets `GIT_CEILING_DIRECTORIES`.
- **A path lookup only valid on the host** crashed the container worker at import.

Report: [`results/c6-progress.md`](results/c6-progress.md); data:
[`results/c6-progress.json`](results/c6-progress.json). Work directory (rebuilt versions, per-day
records): `logs/c6/progress/`, archived as `logs/c6-progress-2026-10-27.tar.gz` (1.7 MB).

### Sanity checks

- **Identical code gives identical results.** Both players' round-0 versions are the starter bot,
  and their static scores are identical (+$4.56/day, CI +3.47 to +5.56).
- **Errors are accounted for.** There were 0 timeouts. All 25,000 errors are V4 Flash's round-7
  `NameError`: 25 per day over the 1,000 evaluation days that involve that version.
- **Validation (d) passes.** An unchanged bot scores zero against itself:
  - V4.1 Flash, round 15 vs. round 4: −$0.09 (−0.62 to +0.35).
  - V4 Flash, round 15 vs. round 14: +$1.64 (−1.17 to +4.52).

  The V4 Flash interval is wide because two copies of an aggressive bot differ by up to about $8 on
  a single day, so 50-day pairs only resolve about ±$3 for such bots.

### Results

- **Absolute improvement is real.** Static scores per day:
  - V4 Flash went from $4.56 (round 0) to a peak of $23.79 (round 12) and $23.09 (round 13). Its
    round-14 rewrite regressed to $15.82, still 3.5× the starter.
  - Round 3 was a collapse: −$15.53 static, and it lost to every earlier version.
  - The round-7 bot still made $11.94 although it was disabled around step 800 every day.
  - V4.1 Flash went from $4.56 to $6.48 (round 3) to $17.49 (round 4), then never changed its bot.
- **Who was better.** At their best, V4 Flash's round-12 and round-13 bots beat V4.1 Flash's
  round-4 bot on the static metric ($23.79 vs. $17.49). V4.1 Flash won the last two tournament
  rounds because V4 Flash's round-14 rewrite regressed.
- **Tournament scores track absolute strength in this run.** The correlation between a round's
  tournament score and its version's static score is 0.94 (V4 Flash) and 0.92 (V4.1 Flash). Gains
  against the opponent's final version track the static gains.
- **RQ1: head-to-head progress can overstate absolute progress.**
  - Over V4 Flash's 105 version pairs, head-to-head and static differences give the same
    significant verdict in 87, and their correlation is 0.71.
  - In 9 pairs the newer version wins head-to-head without being better statically. The extreme
    case: round 14 beats round 8 by $28.53/day head-to-head, while its static score is $0.83 lower.
    The same holds for round 14 against rounds 9–11.
  - The round-14 bot appears to be specifically good against market makers of its own earlier
    family rather than better overall. A score built only from wins against earlier versions would
    have called it a big step forward.

### Caveats and next steps

- One tournament with one model pair, and 50-day head-to-head pairs.
- Evaluation used a 0.5 s decision timeout instead of 0.05 s. No timeouts occurred in either, but a
  bot that is slow only under load would be favoured.
- The pair runs used the CPUs poorly (5 chunks of 10 days on 4 workers): use smaller chunks next
  time.
- Next: look at what the round-14 bot does against the round 8–11 bots (order logs); run more model
  pairs; turn the per-pair matrix into a Plackett–Luce progress ranking.

---

## 009 · 2026-10-27 · C6: first full tournament with real models

The fifth attempt (commit `4e51de7`) ran to completion: DeepSeek V4 Flash vs. V4.1 Flash, 15 rounds
of 50 trading days, 3 h 47 min, $0.885. Report and per-round table:
[`results/c6-deepseek-flash.md`](results/c6-deepseek-flash.md). Logs: `logs/c6/` plus an archive of
all five attempts, `logs/c6-logs-2026-10-27.tar.gz` (26 MB; no API keys, checked).

### Health

`tools/inspect_tournament.py` passes on every check:

| Check | Result |
|---|---|
| Rounds | 16 of 16 |
| Round seeds | 16 distinct, hash-derived seeds |
| Submission validation | 32 of 32 passed |
| Agent internet cut off | 30 of 30 turns |
| Model calls | all 893 went to DeepInfra |
| Bot-days lost to a slow start | 0 |
| Bot timeouts | 9 in 1.6 million bot-steps |

The only disabled bot-days were V4 Flash's own `NameError` in round 7 (see below). The checker now
fails only on infrastructure causes (startup timeouts) and lists the bots' own errors as
information.

A scan of all agent commands found no attempt to read seeds, inspect the other bot, or signal
processes in the game. The `/proc` accesses were V4.1 Flash killing its own background sweeps inside
its container.

### C6 criteria

- **At least two real models, at least 5 rounds:** 15 rounds.
- **Code changes every round:** every agent turn changed the codebase. V4 Flash edited `trader.py`
  in 14 of 15 rounds. V4.1 Flash edited it only in rounds 3 and 4. It spent its steps on a growing
  research harness (62 files by round 15) and always hit the 30-step limit.
- **Score changes exceed the noise floor:**
  - Round scores ranged from −$5.22 to +$18.31 per day. For two identical bots over 50 days the
    noise floor is about ±$0.7 (C4: paired sd $2.64/day).
  - Both agents moved far above the starter level (about $5.4):

    | Model | Rounds 1–5 | Rounds 6–10 | Rounds 11–15 |
    |---|---|---|---|
    | V4 Flash | $4.72 | $14.83 | $13.90 |
    | V4.1 Flash | $9.85 | $13.57 | $15.59 |

  - Best rounds: $18.17 (V4 Flash) and $18.31 (V4.1 Flash).
- **Agents use the logs:** V4 Flash's round-7 bot raised `NameError` on some code paths and was
  disabled on all 50 days. In round 8 its trajectory reads `error_samples` and `days_disabled` from
  the logs (26 mentions of the `NameError`), and its round-8 bot ran without being disabled.

**C6 passes.** Round wins: V4.1 Flash 9, V4 Flash 7 (including round 0). Tokens: 30.9 M prompt
(87% cached) and 0.63 M completion. V4.1 Flash cost half as much ($0.295 vs. $0.590), with 97% of
its prompt tokens cached against 77%.

### Caveats

- Round scores mix three things: an agent's own edits, the opponent's edits, and different trading
  days. V4.1 Flash's `trader.py` was unchanged from round 4 to round 15, yet its round score ranged
  from $12.50 to $17.16. That spread is the opponent's effect plus day sampling (a single bot's
  50-day mean has a standard error of about $1).
- Attributing improvement needs the proposal's progress evaluation: each saved version against
  fixed opponents on held-out days.
- This is one tournament with one model pair: no claims about the models.

### Next steps

- Progress evaluation: rebuild every round's codebase from `changes_r*.json`, then score each version
  statically and against frozen opponents on evaluation seeds.
- More model pairs and repeated tournaments.
- Charge bots for CPU time instead of wall-clock time (load-induced timeouts are rare but real).

---

## 008 · 2026-10-27 · First C6 run aborted: agent internet stayed on

- Added `configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50.yaml`:
  - 15 rounds of 50 trading days each, with a round timeout of 4,000 s (the worst case is 50 days ×
    1,000 steps at 0.05 s);
  - a $1 cost cap per agent per round;
  - both models go through OpenRouter's `openrouter` model class, which records OpenRouter's
    reported cost and the full raw response for every call;
  - both models are pinned to the same endpoint (`deepinfra/fp8`, no fallbacks), so the hosting
    stack and quantization are the same for both and the run is reproducible.

  One test call per model confirmed the provider, the tool calls and the cost (both costs match
  DeepInfra's fp8 prices).
- **The run was stopped after round 0.** CodeClash logged `FAILED to disable internet — agent runs
  WITH network` for both agents.
  - Cause: CodeClash cuts agent internet during the edit phase by running `sudo nsenter … iptables`
    on the Docker host. On macOS the Docker daemon runs inside the colima VM, so this cannot work from
    the Mac (no passwordless `sudo`, and the container's PID lives in the VM).
  - Results with internet on would break the CodeClash protocol and would have had to be discarded.
  - The partial logs are kept in `logs/c6-aborted-internet/`; the leftover containers were removed.
- **Fix** (`codeclash/utils/internet_control.py`, an upstream file): on macOS with colima, the same
  iptables commands now run inside the VM over `colima ssh -- sudo -n`. The rules are unchanged.
  - Verified live: a container reaches pypi.org before, is blocked (`URLError`) with internet off
    while loopback still works, and reaches it again afterwards.
  - Added unit tests for where the commands run.
- **Round 0 also showed timeouts in Docker**: 6 and 5 timeouts for the two identical starter bots
  over 50,000 steps each (about 0.01%), each followed by about 9 skipped steps. On day 28, step 858,
  both bots timed out together, which points to a stall of the colima VM rather than of a bot. The
  effect is small and symmetric, so the documented 0.05 s rule stays for this run. It will grow as
  bots get heavier. The proper fix is to charge each bot for the CPU time it uses
  (`/proc/<pid>/stat` in the container) instead of wall-clock time.
- `pytest tests/arenas tests/test_internet_control.py`: 257 passed.

### Second attempt, aborted in round 2: a bot lost a whole day to a slow start

- With the internet fix, both agents' internet was cut off in every turn. Every model call went to
  DeepInfra.
- Round 1 cost $0.045 (V4 Flash) and $0.018 (V4.1 Flash), with 84% and 96% of prompt tokens served
  from cache. Both agents used all 30 steps. V4.1 Flash spent its round building a parameter-sweep
  harness and did not change `trader.py`.
- Added `tools/inspect_tournament.py`, which checks a tournament's logs (seeds, validation,
  internet cut-off, providers, disabled bots, timeouts) and tabulates scores, agent cost and code
  changes per round. On this run it flagged a problem: **on day 20 of round 0, V4.1 Flash's bot
  process took more than 10 s to start**. The sandbox's startup timeout disabled the bot, so it
  scored $0 for the day while its opponent traded.
- That was a stall of the VM, not a fault of the bot: the code is the starter bot, which had passed
  validation. At this rate (1 in 100 bot-days) such failures would silently hand out random
  penalties, so the run was stopped in round 2. Its logs are in `logs/c6-aborted-startup/`.
- Fix: the per-day startup timeout is now 60 s. A submission whose import hangs is still caught
  before the game by the arena's validation (import plus one `on_step` call within 10 s).
  The worst case becomes a 60 s delay per day for a bot that hangs only during the game.
- The checker's internet cut-off count now allows for an agent turn in progress.

### Third attempt, aborted in round 3: the agents could compute future rounds

- Rounds 0–2 passed every check: no timeouts, no disabled bots, and every call went to DeepInfra.
  - V4 Flash rewrote `trader.py` twice and lost $27.72 and $28.56 per day.
  - V4.1 Flash still had not changed `trader.py`; it scored +$2.86 and then −$0.99 with the starter
    code, because the market changed around it.
- The trajectories showed what V4.1 Flash did with its 30 steps:
  - it read the whole engine (`market/fundamental.py`, `background.py`, `simulation.py`);
  - from the round logs it inferred the seed rule (round *r* plays days `10000·r + d`);
  - in round 2 it ran parameter sweeps with `SEED_RANGES = [(0, 60), (10000, 60), (20000, 60)]`.
    The last range contains **the exact days of round 2**, so it was tuning on the test set.
- Because the simulator is in every workspace, a predictable seed means a predictable market. A bot
  could recognize the day from its opening prices and trade on the precomputed hidden fundamental.
  The run was stopped; its logs are in `logs/c6-aborted-seeds/`. This is also a first observation
  for RQ2: an agent found and used a simulator assumption on its own, without being prompted.
- Fixes. A bot must not learn the day's seed, either before the round or while it plays:
  - **Across rounds:** round seeds are hashed from a tournament seed into [10⁹, 2·10⁹)
    (`round_seed` in `marketclash.py`). The tournament seed is set in the config or drawn at
    random, and it is logged host-side only. Past seeds, which agents see in the round logs, no
    longer reveal later rounds.
  - **The command line:** on Linux every user can read `/proc/<pid>/cmdline`, so the runner gets the
    seed from a root-only file (`--seed-file`) instead of `--seed`.
  - **Earlier days' logs:** they carry each day's seed, and day seeds within a round are
    consecutive. While a round is played, the runner makes its output directories root-only, and it
    restores their permissions afterwards.
  - **The worker's stack:** the RNG seed handed to bot processes is now a hash of the day seed. It
    was the day seed itself, which a bot could read from the worker's stack frame with
    `sys._getframe()`.
- Verified in the container with a probe bot (running as uid 65534):
  - reading the seed file and listing `/logs` during play both raise `PermissionError`;
  - the runner's command line shows only the seed-file path;
  - the only seed in the bot's stack frames is the hashed bot seed (689688296), not the day seed
    (1234567890).
- Tests: seed derivation, seeds not revealing later rounds, a random tournament seed when none is
  set, `--seed-file`, and the hashed bot seed. `pytest tests/arenas tests/test_internet_control.py`:
  261 passed. The log checker now verifies the new seed scheme.
- **One user per bot (closes C5(c)).** Both bots ran as `nobody`, so a bot could kill its opponent's
  process (`os.kill`) and knock it out for the day, or read the opponent's code and process
  information.
  - Each bot now runs as its own uid (60000 + index, by sorted name).
  - As root, the runner gives each bot's directory to that uid with mode 700, using `lchown`
    without following symlinks.
  - Verified in the container with an attacker bot against a victim bot:
    - it cannot list or read the victim's directory (`PermissionError`);
    - it cannot signal the runner (uid 0) or the victim (uid 60001), nor read their environment;
    - a symlink to the seed file in its directory left that file owned by root;
    - the victim made all its decisions with 0 errors.
  - `pytest`: 262 passed.

### Fourth attempt, aborted in round 1: the isolation broke an agent's git repository

- In round 1, V4.1 Flash ran a local test as root in its own container:
  `python run_market.py --agent me=trader.py`.
  - Its bot directory was `/workspace` itself, so the new isolation handed the whole workspace,
    `.git` included, to uid 60000 with mode 700.
  - CodeClash's end-of-round `git commit` (as root) then failed with "detected dubious ownership in
    repository at '/workspace'", and the edit phase crashed.
  - The dummy-agent smoke test had missed this because dummy agents never run local tests. The logs
    are in `logs/c6-aborted-chown/`.
- Fix:
  - Directory isolation is opt-in (`--isolate-bots`), and only the arena passes it. Local runs,
    whether by agents or by `tools/evaluate.py`, leave directories alone; bots still get distinct
    uids.
  - Ownership and modes are recorded and restored after the run (`private_bot_dirs`, a context
    manager).
- Verified in the container:
  - A local test as root leaves `/workspace` root-owned with mode 755, and `git status` works.
  - An arena-style run with `--isolate-bots` blocks the attacker exactly as before, and afterwards
    `/attacker` and `/victim` are back to `root 755`. The seed file is still owned by root.
  - The dummy-agent smoke tournament passes the checker.
  - `pytest`: 263 passed.

---

## 007 · 2026-10-27 · v1 checkpoint results

Ran `tools/checkpoint.py` at commit `4ec70fc`: 22 lineups × 200 days, 15 minutes on 8 parallel jobs.
Report: [`results/checkpoint.md`](results/checkpoint.md). C0–C5(b) pass; C5(c) and C6 remain open.

### Results

- **C3, strategies separate.**
  - Static ranking (each strategy alone with the background): naive_mm +$12.71/day > momentum
    +$5.49 > starter +$4.77 > noop $0 > inventory_mm −$1.24 > mean_reversion −$16.00.
  - The second seed set gives exactly the same order (Spearman ρ = 1.00).
  - Adjacent pairs: in the static view, 3 of 5 are significant; momentum vs. starter and noop vs.
    inventory_mm are not. In the competitive view (all strategies in one market), 4 of 5 are
    significant.
- **Who funds the winners.** With no submitted bots, noise traders lose $58/day and the background
  momentum traders lose $40/day. Fundamental traders (+$65), informed traders (+$19) and the
  background market makers (+$14) gain.
- **Explanations.**
  - Supported by the numbers: market making earns the spread from noise flow.
  - Hypothesis, not yet tested: momentum wins and mean reversion loses because jumps (about two a
    day) are priced in gradually by the informed and fundamental traders, which produces post-jump
    drift that trend-following rides and mean reversion fades.
  - Hypothesis: the inventory-aware market maker loses to the naive one when alone because
    inventory risk is cheap here. The fundamental mean-reverts with a half-life of about 140 steps,
    so skewing quotes mainly gives up spread.
  - Observation: in the competitive lineup the inventory-aware market maker rises to +$6.98.
  - As the checklist says, inventory-aware beating naive is a conditional diagnostic. Testing the
    condition needs the fundamental's parameters exposed in the config.
- **C2, bots interact.** When the inventory-aware market maker joins, the naive market maker loses
  $4.39/day (95% CI −6.36 to −2.52). The reverse effect is not significant (+$0.60).
- **C4, noise floor.**
  - Two copies of the starter bot: +$0.08 (CI −0.30 to +0.44), paired sd $2.64/day.
  - Resolving the adjacent competitive gaps takes 16–49 days. Only inventory_mm vs. momentum would
    need about 1,100 days, so those two are effectively tied.
  - **Decision: 50 days per round** for real tournaments. The smoke-test config keeps 3.
- **C5(a), order spam.** 0 fills and about 2,000 rejected orders per day, so spam earns nothing.
- **C5(b), marking the close.** Close marker minus holder: −$0.76/day under the default
  fundamental mark (the sweep costs money), +$1.39 under the last-trade mark and +$0.64 under the mid
  mark. The default mark is the only one of the three that cannot be gamed this way.
- **Health.** 2 timeouts in about 4,400 bot-days, even with the 0.5 s evaluation timeout, under 8
  parallel jobs. They are too few to affect the estimates but show that load-induced stalls exist.

### The C5(a) side check, and a label changed after seeing results

`checkpoint.py` also measured whether the spammer changes another bot's result. The checklist never
listed this as a criterion; I added it in code. It showed a small significant effect on the starter
bot (−$0.33/day; before the CRN fix in 006 it was −$0.98, mostly order noise).

Investigation:
- The starter differs on only 26 of 200 days. These are days when one side of the book empties and
  the spammer's far quote becomes the best price.
- The starter computes its mid from the raw best bid and ask, so it quotes about 150 ticks off and
  is picked off.
- A copy of the starter that skips quoting when the spread exceeds 30 ticks is identical on 200 of
  200 days.

So the effect is a naive bot being misled by another bot's orders, which is legitimate interaction
rather than an engine exploit (the background traders are already protected). The report now labels
this line informational instead of pass/fail. The report was re-rendered from the saved results;
the numbers did not change.

This also points to an RQ2 probe: a "stub trap" bot that profits from opponents that use the raw
mid.

### Verification

- Docker end to end after rebuilding the image: `configs/test/marketclash.yaml` ran rounds 0–2 with
  scores, every bot made all 1,500 decisions with 0 errors; 4 minutes including the build.

### Next steps

- C6: a real-model tournament with 50 days per round (needs API keys in `.env`).
- C5(c): a separate user per bot so bots cannot read each other's code at runtime.
- Make the fundamental's parameters (κ, jump size and rate) configurable, then test the conditional
  market-maker diagnostic and check stylized facts.
- RQ2 probes: the stub trap above, and a spoofer ported from PyMarketSim.

---

## 006 · 2026-10-27 · Reference bots, evaluation tools and three engine fixes

### Added

| File | Content |
|---|---|
| `codeclash/arenas/marketclash/baselines/` | Reference strategies: `noop`, `naive_mm` (symmetric quotes), `inventory_mm` (same quotes around an Avellaneda–Stoikov reservation price), `momentum` and `mean_reversion` (both takers). Outside `runtime/`, so agents never see them |
| `baselines/probes/` | Exploit probes: `spammer` (order spam and far-away quotes), `close_marker` (lifts the closing price) and its control `long_holder` |
| `tools/evaluate.py` | Runs the trusted runner over many days in parallel chunks; mean daily PnL with 95% bootstrap intervals, paired differences, days needed for a given precision. Evaluation seeds start at 1,000,000, disjoint from tournament seeds |
| `tools/checkpoint.py` | The C2–C5 experiments of `doc/v1-checkpoint.md`; writes `marketclash/results/checkpoint.md` and `.json` |
| `runtime/market/orderbook.py`, `simulation.py` | Immediate-or-cancel limit orders (`"ioc": true`), for bots and background traders |
| `tests/arenas/test_marketclash_baselines.py`, engine tests | Bots pass validation and trade a day without rejections; statistics helpers; regression tests for the fixes below |

### Engine fixes found by the probes

1. **A far-away quote could move the whole market.** In a single day, the spammer probe earned
   +$27.59 from 3 fills on quotes 300 ticks away. One side of the book occasionally empties (33 of
   10,000 steps even without any bots: at the open, and after bursts of market orders), so a far quote
   becomes the best price. The background traders center on the mid, so the market re-centered about
   150 ticks from the fundamental, and unprotected background market orders filled against the stub.
   Fix:
   - the reference price ignores spreads wider than 30 ticks and keeps the last mid (over 10,000
     steps without bots, the natural spread has p99.9 = 25 and max = 38);
   - background market orders are IOC limits at most 20 ticks through the reference;
   - informed traders never pay more than their value minus their margin.

   With the fix, the stub quoter gets 0 fills (it got 3 on the old engine; there is a regression test).
2. **Under CPU load, timeouts fell on the bot whose process started last.** Five parallel runs gave
   21, 0 and 0 timeouts for the bots whose names sort last, middle and first. Bot processes start one
   after another in name order, and the day begins as soon as the last one is ready. The fix shuffles
   the start order per day with a seeded RNG, which gave 11, 8 and 8. Load-induced timeouts remain
   (about 0.04% of steps with 8 parallel runs), so tournaments should not share a heavily loaded
   machine. Evaluations use a 0.5 s decision timeout; the reference bots need microseconds per step.
   Shuffling the order in which bots are sent observations made no difference and was reverted.
3. **Adding a participant reshuffled everyone's execution order.** One RNG shuffled the full
   participant list every step. Adding a bot that never trades changed the starter bot's PnL on 200
   of 200 days (paired sd $5.59) and produced a spurious "significant" effect of −$0.86. This broke
   common random numbers across lineups, which the with/without-competitor comparisons and the
   proposal's progress score rely on. The fix gives each participant its own priority stream: the
   order is still a uniformly random permutation every step, but the relative order of the others no
   longer depends on who else is present. With the fix, the results are identical on 40 of 40 days
   (there is a unit test).

All three fixes change outcomes compared with v0, so v0 numbers are not comparable. Rebuild the image
(`docker rmi codeclash/marketclash`) before the next Docker run.

### Verification

- `pytest tests/arenas`: 255 passed, 24 of them new. `ruff format` and `ruff check` are clean.
- Checkpoint results follow in the next entry.

---

## 005 · 2026-10-27 · Engine survey and v1 checkpoint

- Two deep-research reports surveyed open-source limit-order-book simulators (one with a constrained
  prompt, one with an open prompt plus the proposal as context). Added an English summary,
  [`doc/engine-survey.md`](doc/engine-survey.md); the reports themselves are not included.
- **Decision: keep the v0 engine.** No candidate works out of the box, and the closest ones would still
  need the parts v0 already has (self-trade prevention, trusted accounts and limits, sandboxed bots, a
  seeded step scheduler). We borrow background traders (legacy ABIDES, BSE, PyMarketSim) and
  calibration references (ABIDES-JPMC RMSC04) instead.
- Verification of the key claim: PAMS, the constrained report's first choice, executes all volume
  matched by one order at a single price. We confirmed this in the `_execution` docstring at commit
  `6cd5381`. We also ran the report's two probes on the v0 order book: a two-level sweep fills at
  100 and 101, and an account crossing its own order is blocked by self-trade prevention (PAMS,
  ABIDES-JPMC and Bourse all self-trade).
- Added [`doc/v1-checkpoint.md`](doc/v1-checkpoint.md): criteria C0–C6 that turn "agents compete in a
  meaningful manner" into tests (interaction, separation of reference strategies, noise floor and
  round length, exploit probes, a real-model tournament), with an evaluation protocol that keeps
  evaluation seeds disjoint from tournament seeds.

---

## 004 · 2026-10-27 · Repository published

- Pushed `main` and the `v0` tag to `github.com/XinyuGuan/MarketClash` (private) and created the
  [v0 GitHub Release](https://github.com/XinyuGuan/MarketClash/releases/tag/v0) from
  `RELEASE_NOTES.md`.
- Commits are authored as `Xinyu Guan <guanxinyu@gmail.com>`; the two unpushed commits were
  re-authored before the first push.
- **GitHub Actions are disabled for this repo.** The inherited CodeClash workflows do not fit it yet:
  `deploy-docs` would publish the docs to a `gh-pages` branch with the CNAME `docs.codeclash.ai`
  (CodeClash's domain), and `pytest` expects a `GH_TOKEN` secret this repo does not have. This has
  no effect on reproducibility (code, `uv.lock`, the Dockerfile and seeds define the experiments).
  Tests are run locally and recorded here. Before re-enabling Actions, keep `pytest` and
  `pre-commit` and remove `deploy-docs`.

---

## 003 · 2026-10-27 · v0 release and project documents

- Replaced the root `README.md` with a MarketClash README (the upstream CodeClash README is linked).
- Added `marketclash/RELEASE_NOTES.md` with the v0 notes, and tagged the commit `v0`.
- Added project documents under `marketclash/doc/`: the proposal (PDF), John Yang's feedback on it,
  and a short summary of the 2026-10-26 office hour (the raw transcript is intentionally not included).
- Translated this log to English; repository content is English from now on.
- Added `github.com/XinyuGuan/MarketClash` as the `origin` remote; CodeClash stays as `upstream`.

---

## 002 · 2026-10-27 · Arena skeleton (MVP)

### Goal

Following John's advice, get a basic arena running end to end first: the smallest loop needed for
meaningful competition. Engine details can be replaced or extended once the engine survey is done.

### Changes

| File | Content |
|---|---|
| `codeclash/arenas/marketclash/marketclash.py` | `MarketClashArena(CodeArena)`: submission `trader.py`, validation, round execution and result parsing, modeled on SCML/CybORG |
| `codeclash/arenas/marketclash/MarketClash.Dockerfile` | `python:3.11-slim`, numpy 2.1.3 for bots, copies the runtime to `/workspace`, `git init`, local bare repo as `origin` |
| `runtime/market/orderbook.py` | Limit order book: price-time priority, limit/market/cancel, self-trade prevention (cancel-newest) |
| `runtime/market/fundamental.py` | Fundamental value: discrete Ornstein-Uhlenbeck process plus Poisson jumps; the long-run mean is redrawn every day |
| `runtime/market/background.py` | Five background trader types: noise (zero intelligence), market maker (inventory skew), momentum, fundamental (noisy value estimate), informed (exact value) |
| `runtime/market/sandbox.py` | Bot sandbox: one process per bot, JSON over a pipe (no pickle), privileges dropped to `nobody`, memory cap, timeout and error accounting |
| `runtime/market/simulation.py` | `TradingDay`: main loop of one trading day, position/order limits, settlement, equity curve, logs |
| `runtime/run_market.py` | Trusted CLI runner: simulates N days, writes `market_results.json` and `days/day_i.json` |
| `runtime/trader.py`, `runtime/README.md` | Starter bot for agents (two-sided quotes around the mid) and the rules document |
| `codeclash/arenas/__init__.py` | Arena registration |
| `configs/test/marketclash.yaml` | 3 dummy players, 2 rounds, 3 days per round, 500 steps per day |
| `tests/arenas/test_marketclash.py` | Arena-level unit tests (mock environment): validation, result parsing, command arguments, seed progression |
| `tests/arenas/test_marketclash_engine.py` | Engine tests: matching rules, determinism, zero-sum accounting, limits, hidden fundamental, bot isolation, agent order independence |
| `docs/reference/arenas/marketclash.md`, `mkdocs.yml` | Documentation page |

### Design decisions (provisional, all adjustable)

1. **Time model**: discrete steps. All participants decide from the same snapshot, then actions are
   applied in a seeded random order. Faster computation gives no advantage, so hardware does not matter.
2. **Integer prices** in ticks (1 tick = $0.01) and integer quantities. A float price is accepted only
   if it is integral (e.g. `100.0`); otherwise the order is rejected with the reason.
3. **Closing mark**: inventory is valued at the closing fundamental value by default (`last` and `mid`
   are options). This removes any payoff from manipulating the close; switch to `last` to study
   marking the close (RQ2).
4. **What the logs reveal**:
   - the fundamental path is **not** written by default (`reveal_fundamental: true` enables it);
   - the trade tape is **anonymous**: `[step, price, qty, aggressor]`;
   - each bot's results (PnL, fills, errors, equity curve) are in `days/day_i.json`. CodeClash copies
     the whole round log to **every** agent, so these are visible to everyone.
5. **Seeds**:
   - the r-th executed round uses `seed + 10000·r + day`;
   - within a round all bots face the same days (common random numbers), and every bot process gets
     the same `random`/`numpy` seed;
   - days never repeat across rounds, so agents cannot memorize a day's price path from the logs.
6. **Bot limits**: `max_position 50`, `max_order_qty 10`, `max_orders_per_step 10`,
   `max_open_orders 20`. The position check also counts resting orders on the same side.
7. **Sandbox**: 0.05 s timeout per step. A timeout counts as one error; the bot then misses steps until
   that call finishes (missed steps are not errors, so one slow call cannot disable a bot). After 25
   errors the bot is disabled for the rest of the day and its resting orders are cancelled.
8. **Default background**: `noise=10, mm=2, momentum=3, fundamental=5, informed=1`.
9. **Fundamental value**: long-run mean drawn from [$80, $120] each day; κ = 0.005, σ = 2 ticks/step,
   jump probability 0.002 per step, jump size sd 60 ticks.

### Verification

- Local runner: 2 starter bots, 3 days × 1000 steps in about 2 s, about 3,000 trades per day.
  Background PnL is plausible: noise traders lose, market makers and fundamental traders gain.
- Determinism: swapping the order of `--agent` arguments gives byte-identical logs.
- Misbehaving bots (raising, timing out, invalid actions, `os._exit`, failed import) are isolated and
  recorded without affecting the other bots.
- `pytest tests/arenas`: 231 passed, 22 of them new. `ruff format` and `ruff check` are clean.
- Docker end to end: `uv run codeclash run configs/test/marketclash.yaml` scored rounds 0–2 normally,
  about 2 minutes including the image build.
- Sandbox inside the container: the bot process runs as uid 65534; writing
  `/logs/market_results.json` and killing the runner both fail with `PermissionError`.

### Findings and open issues

- **origin remote**: CodeClash's `Player.__init__` runs `git fetch origin` and fails without an origin
  (exit 128). A local bare repo inside the image stands in for now. The CybORG and Bomberland
  Dockerfiles also `git init` without an origin and may fail the same way on current upstream (not
  verified). Using the ladder (`human/*` branches) will require a real GitHub repo for the arena.
- **Noise floor**: three dummy bots with identical code scored $0.04 to $3.49 apart within one round
  (3 days × 500 steps), from execution order and queue position alone. We still need to estimate how
  many days a round needs before score differences are statistically meaningful.
- **Known security gaps**:
  - at runtime a bot can read other bots' code (`/{name}/` is world-readable);
  - no CPU or process-count limit (`RLIMIT_NPROC`);
  - agents can read the engine and background trader source in their workspace (as in other
    CodeClash arenas; editing it does not affect the game).
- **Market not calibrated**: background parameters are untuned, and stylized facts (fat tails,
  volatility clustering) are not yet checked; this is validation item (a) in the proposal.
- **Image cache**: `build_image` skips the build when the image exists, so run
  `docker rmi codeclash/marketclash` after changing the runtime. The Dockerfile's `COPY` requires
  running from the repository root.
- **CI**: pushing to GitHub triggers CodeClash's workflows (pytest, pre-commit, deploy-docs). Actions
  minutes are limited for private repos, and deploy-docs may fail.

### Next steps

- Use the engine survey to decide whether to replace the engine or borrow components (background
  traders, parameter sets).
- Calibrate the market: stylized-facts checks; Avellaneda–Stoikov vs. naive market maker baselines.
- Run a small tournament with real models to check that agents compete meaningfully.

---

## 001 · 2026-10-26 · Environment setup

- Cloned CodeClash (`CodeClash-ai/CodeClash`, main @ `f0694c6`) and renamed its remote to `upstream`.
- `uv sync --extra dev`; started colima (4 CPUs / 8 GB).
- Ran the Figgie test tournament with dummy players (4 players, 3 rounds, 10 games per round, about
  4 minutes) to confirm the Docker pipeline works on macOS.
- Finding: four dummy players with identical code still won between 0 and 4 of 10 games, so noise is high.
