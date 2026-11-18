"""Rebuild the same-contract comparison from complete saved daily results."""

import hashlib
import itertools
import json
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
STUDY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codeclash/arenas/marketclash/tools"))
from evaluate import estimate, paired  # noqa: E402
from rankings import kendall_tau  # noqa: E402

NAMES = ["v4-1", "v4-2", "v41-1", "v41-2"]
MARKETS = ["baseline", "low-vol", "high-vol", "less-noise"]
ZH = ["原市场", "较低波动", "较高波动", "随机订单更少"]
EN = ["Original", "Lower volatility", "Higher volatility", "Fewer noise orders"]
COLORS = ["#154b8a", "#3689b9", "#9c381c", "#d16b31"]


def main():
    records = list(json.loads((STUDY / "artifacts/baseline-results.json").read_text()).values())
    fresh = list(json.loads((STUDY / "artifacts/evaluation/results.json").read_text()).values())
    assert len(records) == 4 and len(fresh) == 12, "Evaluation incomplete"
    arrays = {m: {} for m in MARKETS}
    stats = {m: {} for m in MARKETS}
    activity = {m: {} for m in MARKETS}
    for entry in records + fresh:
        job = entry["job"]
        m = "baseline" if job["market"] == "multi-pair-v2-1000" else job["market"]
        n = job["player"]
        assert len(entry["days"]) == 32
        assert [d["seed"] for d in entry["days"]] == list(range(74000000, 74000032))
        arrays[m][n] = [d["bots"]["bot"]["pnl"] for d in entry["days"]]
        stats[m][n] = estimate(arrays[m][n]).__dict__
        activity[m][n] = {
            k: sum(d["bots"]["bot"][k] for d in entry["days"])
            for k in ["orders", "fills", "conversions", "decisions", "errors", "timeouts", "rejected"]
        }
        assert activity[m][n]["decisions"] == 32000
    assert all(set(arrays[m]) == set(NAMES) for m in MARKETS)
    start = json.loads((STUDY / "artifacts/start.json").read_text())
    original_summary = json.loads(
        (ROOT / "experiments/2026-11-18-four-agent-direct-pilot/analysis/summary.json").read_text()
    )
    original_hashes = {n: original_summary["fingerprints"][n]["3"] for n in NAMES}
    assert start["fingerprints"] == original_hashes, "Programs differ from the original evaluation"
    for n in NAMES:
        code = STUDY / f"artifacts/evaluation/versions/{n}/r3/trader.py"
        assert hashlib.sha256(code.read_bytes()).hexdigest() == start["fingerprints"][n]
    means = {m: [stats[m][n]["mean"] for n in NAMES] for m in MARKETS}
    ranks = {m: {n: 1 + sum(x > stats[m][n]["mean"] for x in means[m]) for n in NAMES} for m in MARKETS}
    winners = {m: [n for n in NAMES if ranks[m][n] == 1] for m in MARKETS}
    same_winner = all(winners[m] == winners["baseline"] for m in MARKETS)
    cross = {f"{a} vs {b}": kendall_tau(means[a], means[b]) for a, b in itertools.combinations(MARKETS, 2)}
    retest = {
        m: kendall_tau([np.mean(arrays[m][n][:16]) for n in NAMES], [np.mean(arrays[m][n][16:]) for n in NAMES])
        for m in MARKETS
    }
    differences = {m: {n: paired(arrays[m][n], arrays["baseline"][n]).__dict__ for n in NAMES} for m in MARKETS[1:]}
    health = {k: sum(activity[m][n][k] for m in MARKETS for n in NAMES) for k in ["errors", "timeouts", "decisions"]}
    all_active = all(activity[m][n]["orders"] > 0 and activity[m][n]["fills"] > 0 for m in MARKETS for n in NAMES)
    summary = {
        "scores": stats,
        "ranks": ranks,
        "winners": winners,
        "same_winner": same_winner,
        "paired_change_from_original": differences,
        "cross_market_tau": cross,
        "split_half_tau": retest,
        "activity": activity,
        "health": health,
        "all_programs_traded_in_all_markets": all_active,
        "code_hashes_verified": start["fingerprints"],
    }
    (STUDY / "analysis").mkdir(exist_ok=True)
    (STUDY / "report").mkdir(exist_ok=True)
    (STUDY / "analysis/summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), constrained_layout=True)
    for ax, m, label in zip(axes.flat, MARKETS, EN, strict=True):
        for i, (n, color) in enumerate(zip(NAMES, COLORS, strict=True)):
            s = stats[m][n]
            ax.errorbar(
                i, s["mean"], yerr=[[s["mean"] - s["low"]], [s["high"] - s["mean"]]], fmt="o", capsize=5, color=color
            )
            ax.annotate(f"{s['mean']:+.1f}", (i, s["high"]), xytext=(0, 7), textcoords="offset points", ha="center")
        ax.axhline(0, color="gray", lw=0.7)
        ax.set(title=label, xticks=range(4), xticklabels=NAMES, ylabel="Mean daily PnL ($)", xlim=(-0.5, 3.5))
        ax.margins(y=0.2)
    fig.suptitle(
        "Same two-asset rules: 32 matched days, frozen final programs\nPoints: means; bars: 95% bootstrap intervals"
    )
    fig.savefig(STUDY / "report/returns.png", dpi=160)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 4.5), constrained_layout=True)
    for n, color in zip(NAMES, COLORS, strict=True):
        ax.plot(range(4), [ranks[m][n] for m in MARKETS], marker="o", color=color, label=n)
    ax.set(
        xticks=range(4),
        xticklabels=EN,
        yticks=[1, 2, 3, 4],
        ylim=(4.2, 0.8),
        ylabel="Rank (1 = best)",
    )
    fig.suptitle("Ranking under the same trading contract")
    ax.legend(ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.01))
    fig.savefig(STUDY / "report/ranks.png", dpi=160)
    plt.close(fig)
    winner = ", ".join(winners["baseline"])
    headline = (
        f"{winner} 在四种行情下均排名第一，原市场冠军保持稳定。"
        if same_winner
        else "改变行情后冠军发生变化，原市场排名不能稳定保持。"
    )
    lines = [
        "# 同一双资产规则下的四种行情",
        "",
        f"**结论：{headline}**",
        "",
        "固定四份三轮开发后的程序，始终交易 A、B 两个等价资产。1:1 兑换、手续费、持仓上限、撮合及结算规则完全相同。",
        "只改变波动大小，或背景随机交易者的下单频率；不修改程序、不重新训练。每格 32 天 × 1,000 步。",
        "",
        "| 程序 | 原市场 | 较低波动 | 较高波动 | 随机订单更少 |",
        "|---|---:|---:|---:|---:|",
    ]
    for n in NAMES:
        cells = [f"{stats[m][n]['mean']:+.2f} [{stats[m][n]['low']:.2f}, {stats[m][n]['high']:.2f}]" for m in MARKETS]
        lines.append(f"| {n} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "单位：美元/模拟日；方括号为日均收益的 95% bootstrap 区间。",
        "",
        "![日均收益](returns.png)",
        "",
        "![排名](ranks.png)",
        "",
        "## 是否真的运行和交易",
        "",
        f"所有程序在所有行情均有下单和成交：{all_active}。合计 {health['decisions']:,} 次决策；错误 {health['errors']}，超时 {health['timeouts']}。",
        "",
        "| 程序 | 原市场下单/成交 | 低波动下单/成交 | 高波动下单/成交 | 随机订单少：下单/成交 |",
        "|---|---:|---:|---:|---:|",
    ]
    for n in NAMES:
        lines.append(
            f"| {n} | " + " | ".join(f"{activity[m][n]['orders']}/{activity[m][n]['fills']}" for m in MARKETS) + " |"
        )
    lines += [
        "",
        "## 相对原市场的配对收益变化",
        "",
        "每个差值在同一模拟日种子上相减后汇总。",
        "",
        "| 程序 | 较低波动 − 原市场 | 较高波动 − 原市场 | 随机订单更少 − 原市场 |",
        "|---|---:|---:|---:|",
    ]
    for n in NAMES:
        cells = [
            f"{differences[m][n]['mean']:+.2f} [{differences[m][n]['low']:.2f}, {differences[m][n]['high']:.2f}]"
            for m in MARKETS[1:]
        ]
        lines.append(f"| {n} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## 设置和来源",
        "",
        "波动标准差为原市场的一半/两倍；低、高波动同时缩放扩散与跳跃幅度。随机订单少的设置只把噪声交易者激活概率从 0.30 降至 0.15。P1 做市商与其他参数保持不变。",
        "",
        "原市场复用此前完全相同配置、代码和种子的 32 天评分；其余三种新测，共 384 个模拟日。全部设置在新评测前固定。",
        "",
        "此前 ETF 部分暴露的是程序不支持三品种/多成分篮子的实现缺陷，已从本次行情稳定性结论中移除。原始记录保留，使用本报告汇报同规则下的结果。",
        "",
        "[固定方案](../protocol.md) · [完整数据摘要](../analysis/summary.json)",
        "",
    ]
    (STUDY / "report/README.md").write_text("\n".join(lines))
    brief = [
        "# Four market regimes, identical trading rules",
        "",
        f"**{winner} ranks first in all four regimes.**"
        if same_winner
        else "**The top-ranked program changes across market regimes.**",
        "",
        "Two DeepSeek v4 Flash agents and two v4.1 Flash agents developed trading programs over three competitive rounds. These four programs are now frozen. Every market uses the same two assets A and B, 1:1 conversion, fixed fee, position limits and fundamental settlement. Only volatility or background noise-order frequency changes. Each cell averages the same 32 held-out seeds, 1,000 steps per day.",
        "",
        "| Program | Original | Lower volatility | Higher volatility | Fewer noise orders |",
        "|---|---:|---:|---:|---:|",
    ]
    for n in NAMES:
        brief.append(f"| {n} | " + " | ".join(f"${stats[m][n]['mean']:+.2f}" for m in MARKETS) + " |")
    brief += [
        "",
        "![Mean daily returns and intervals](returns.png)",
        "",
        "![Ranks](ranks.png)",
        "",
        f"Every program traded in every regime: {all_active}. Runtime errors: {health['errors']}; timeouts: {health['timeouts']}. No new model calls. Original-market data are reused exactly; 384 new simulated days evaluate the three additional regimes.",
        "",
        "The earlier ETF comparison exposed an implementation bug (unsupported asset/basket counts). This report replaces it with a comparison within the programs' shared two-asset contract.",
        "",
        "[Detailed results and activity](README.md) · [Fixed protocol](../protocol.md)",
        "",
    ]
    (STUDY / "report/TA-BRIEF.md").write_text("\n".join(brief))
    print(headline)
    print(json.dumps({"scores": means, "health": health, "all_active": all_active}, indent=2))


if __name__ == "__main__":
    main()
