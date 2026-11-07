"""Figures for the MarketClash report, from the scores in marketclash/results/. Nothing is simulated.

    uv run python marketclash/doc/report/make_figures.py

Writes PNGs next to this file, in figures/.
"""

import json
import re
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parents[1] / "results"
OUT = HERE / "figures"

TOURNAMENTS = [("C6", "v1"), ("C8", "v1"), ("C10", "v1"), ("C7", "v2"), ("C9", "v2"), ("C11", "v2")]
PLAYERS = {"deepseek-v4-flash": "V4 Flash", "deepseek-v4.1-flash": "V4.1 Flash"}
# Categorical slots 1-3 of the reference palette, one per market family, in every figure.
COLORS = {"train": "#2a78d6", "H": "#eb6834", "H_v1": "#1baf7a"}
INK, INK_2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
ESTIMATE = re.compile(r"([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]")

plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.size": 8.5,
        "axes.edgecolor": AXIS,
        "axes.labelcolor": INK_2,
        "axes.titlecolor": INK,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    }
)


def parse(estimate: str) -> tuple[float, float, float]:
    return tuple(map(float, ESTIMATE.match(estimate).groups()))


def tournament_files(name: str) -> tuple[dict, dict, dict]:
    c = name.lower()
    progress = json.loads((RESULTS / ("c6-progress.json" if c == "c6" else f"{c}/progress.json")).read_text())
    # C6's full static scores are those of its protocol dry run; results/c6-rankings/ predates H.
    rankings = json.loads((RESULTS / ("c6-dry-run" if c == "c6" else c) / "rankings.json").read_text())
    rankings_v1 = json.loads((RESULTS / "heldout-v1" / f"{c}-rankings.json").read_text())
    return progress, rankings, rankings_v1


def progress_figure() -> None:
    fig, axes = plt.subplots(6, 2, figsize=(7.2, 11.5), sharex=True)
    for row, (name, train) in enumerate(TOURNAMENTS):
        progress, rankings, rankings_v1 = tournament_files(name)
        static = {**rankings["static_pnl"], **rankings_v1["static_pnl"]}
        starter = rankings["versions"][0]
        families = {
            "train": [train],
            "H": [m for m in static if m.startswith("held-out ")],
            "H_v1": [m for m in static if m.startswith("held-out-v1 ")],
        }

        def score(label: str, markets: list[str]) -> float:
            return sum(parse(static[m][label])[0] for m in markets) / len(markets)

        for col, (player, short) in enumerate(PLAYERS.items()):
            ax = axes[row][col]
            rounds = progress["players"][player]
            xs = [r["round"] for r in rounds]
            labels = [starter if r["version"] == 0 else f"{player} r{r['version']}" for r in rounds]
            ends = []
            for family, markets in families.items():
                base = score(starter, markets)
                ys = [score(label, markets) - base for label in labels]
                # Extended by one round so a version that is new in round 15 still shows as a step.
                ax.plot(xs + [16], ys + [ys[-1]], drawstyle="steps-post", color=COLORS[family], linewidth=1.6)
                ends.append(ys[-1])
            low, high = ax.get_ylim()
            gap, placed = 0.08 * (high - low), []
            for end in sorted(ends, reverse=True):  # final values as direct labels, nudged apart downwards
                placed.append(min(end, placed[-1] - gap) if placed else end)
            for end, y in zip(sorted(ends, reverse=True), placed, strict=True):
                ax.annotate(f"{end:+.0f}", (16.25, y), va="center", fontsize=7, color=INK_2, annotation_clip=False)
            ax.axhline(0, color=AXIS, linewidth=0.9, zorder=0)
            ax.set_title(f"{name} ({train}) · {short}", fontsize=8.5, loc="left")
            ax.set_xlim(0, 18.3)
            ax.set_xticks([0, 5, 10, 15])
            if col == 0:
                ax.set_ylabel("$ / day vs starter")
    for ax in axes[-1]:
        ax.set_xlabel("round")
    handles = [plt.Line2D([], [], color=COLORS[k], linewidth=1.6) for k in COLORS]
    fig.legend(
        handles,
        ["training market", "H (v2 mechanisms, 13 configs)", "H_v1 (v1 mechanisms, 26 configs)"],
        loc="upper center",
        ncol=3,
        frameon=False,
        bbox_to_anchor=(0.5, 1.0),
    )
    fig.tight_layout(rect=(0, 0, 1, 0.975))
    fig.savefig(OUT / "fig-progress.png", dpi=200)
    plt.close(fig)


def heldout_figure() -> None:
    compare = json.loads((RESULTS / "heldout-v1" / "compare.json").read_text())
    rows = []
    for name, train in TOURNAMENTS:
        for player, line in compare[name.lower()]["players"].items():
            final = line["final"].rsplit(" ", 1)[1]
            rows.append((f"{name} ({train}) · {PLAYERS[player]} {final}", line))
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    for i, (_, line) in enumerate(rows):
        y = len(rows) - 1 - i
        h, hv1 = parse(line["H"]["delta_held"]), parse(line["H_v1 matched"]["delta_held"])
        ax.plot([h[0], hv1[0]], [y, y], color=AXIS, linewidth=1.2, zorder=1)
        for (mean, low, high), family, marker in ((h, "H", "o"), (hv1, "H_v1", "D")):
            ax.plot([low, high], [y, y], color=COLORS[family], linewidth=2, zorder=2)
            ax.plot(mean, y, marker=marker, markersize=6, color=COLORS[family], markeredgecolor="white", zorder=3)
    ax.axhline(5.5, color=AXIS, linewidth=0.8, linestyle=(0, (2, 2)))
    ax.axvline(0, color=INK_2, linewidth=0.9, zorder=0)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([label for label, _ in reversed(rows)])
    ax.set_xlabel("Δ_held, final version − starter ($ / day, 95% CI)")
    ax.grid(axis="y", visible=False)
    handles = [
        plt.Line2D([], [], color=COLORS["H"], marker="o", linewidth=2, markeredgecolor="white"),
        plt.Line2D([], [], color=COLORS["H_v1"], marker="D", linewidth=2, markeredgecolor="white"),
    ]
    ax.legend(
        handles,
        ["H (13 configs)", "H_v1, the 13 matched configs"],
        loc="lower right",
        frameon=False,
    )
    ax.text(0.99, 0.97, "trained in v1", transform=ax.transAxes, color=INK_2, va="top", ha="right")
    ax.text(0.99, 0.47, "trained in v2", transform=ax.transAxes, color=INK_2, va="top", ha="right")
    fig.tight_layout()
    fig.savefig(OUT / "fig-heldout.png", dpi=200)
    plt.close(fig)


AGREEMENT = [
    (
        "Same setting, new days",
        [
            ("same setting (v1), two blocks of new days", "v1"),
            ("same setting (v2), two blocks of new days", "v2"),
        ],
    ),
    (
        "One setting against another",
        [
            ("v1 vs v2", "v1 vs v2"),
            ("H configuration vs H configuration (parameters differ)", "two H configs: parameters differ"),
            ("H_v1 configuration vs H_v1 configuration (parameters differ)", "two H_v1 configs: parameters differ"),
            ("matched twins (mechanisms differ)", "matched twins: mechanisms differ"),
            ("H configuration vs H_v1 configuration (both differ)", "an H vs an H_v1 config: both differ"),
        ],
    ),
    (
        "A market against a family's average",
        [
            ("v1 vs H_v1 average (same mechanisms)", "v1 vs H_v1 average: same mechanisms"),
            ("v2 vs H average (same mechanisms)", "v2 vs H average: same mechanisms"),
            ("v2 vs H_v1 average (other mechanisms)", "v2 vs H_v1 average: other mechanisms"),
            ("v1 vs H average (other mechanisms)", "v1 vs H average: other mechanisms"),
        ],
    ),
]


def agreement_figure() -> None:
    rows = {r["comparison"]: r for r in json.loads((RESULTS / "cross-setting.json").read_text())["comparisons"]}
    retest = [t for name, _ in AGREEMENT[0][1] for t in rows[name]["taus"]]
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    ticks, labels, headers, y = [], [], [], 0
    for header, members in AGREEMENT:
        ticks.append(y)
        labels.append(header)
        headers.append(y)
        y += 1
        for name, label in members:
            taus = rows[name]["taus"]
            mean = statistics.fmean(taus)
            if len(taus) > 1:
                q1, _, q3 = statistics.quantiles(taus, n=4, method="inclusive")
                ax.plot([min(taus), max(taus)], [y, y], color=AXIS, linewidth=1.2, zorder=1)
                ax.plot([q1, q3], [y, y], color=INK_2, linewidth=3.5, solid_capstyle="butt", zorder=2)
            ax.plot(mean, y, marker="o", markersize=6, color=INK, markeredgecolor="white", zorder=3)
            ax.text(1.03, y, f"{mean:.2f}", va="center", fontsize=7.5, color=INK_2)
            ticks.append(y)
            labels.append(label if len(taus) == 1 else f"{label} ({len(taus)} pairs)")
            y += 1
        y += 0.4
    ax.axvspan(min(retest), max(retest), color=GRID, alpha=0.6, linewidth=0, zorder=0)
    ax.axvline(0, color=INK_2, linewidth=0.9, zorder=0)
    ax.set_xlim(-0.7, 1.0)
    ax.set_ylim(y - 0.6, -0.6)
    ax.set_yticks(ticks)
    ax.set_yticklabels(labels)
    for tick, label in zip(ticks, ax.get_yticklabels(), strict=True):
        label.set_color(INK if tick in headers else INK_2)
        if tick in headers:
            label.set_fontweight("bold")
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Kendall's τ between two rankings of the same 13 programs")
    handles = [
        plt.Line2D([], [], color=INK, marker="o", linestyle="", markersize=6, markeredgecolor="white"),
        plt.Line2D([], [], color=INK_2, linewidth=3.5, solid_capstyle="butt"),
        plt.Line2D([], [], color=AXIS, linewidth=1.2),
        plt.Rectangle((0, 0), 1, 1, color=GRID, alpha=0.6, linewidth=0),
    ]
    ax.legend(
        handles,
        ["mean", "middle half of the pairs", "lowest to highest", "range of the re-test"],
        loc="lower left",
        frameon=False,
        fontsize=7.5,
    )
    fig.tight_layout()
    fig.savefig(OUT / "fig-agreement.png", dpi=200)
    plt.close(fig)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    progress_figure()
    heldout_figure()
    agreement_figure()


if __name__ == "__main__":
    main()
