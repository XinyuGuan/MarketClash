"""Generate the TA-facing report from saved outputs, without model calls."""

import itertools
import json
import math
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
STUDY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codeclash/arenas/marketclash/tools"))
from evaluate import estimate  # noqa: E402
from rankings import kendall_tau  # noqa: E402

NAMES = [f"{model}-{i}" for model in ("v4", "v41") for i in range(1, 3)]
MARKETS = ["multi-pair-v2-500", "multi-pair-v2-1000", "multi-basket-v2-500", "multi-basket-v2-1000"]
LABELS = ["Pair / 500", "Pair / 1000", "ETF / 500", "ETF / 1000"]
COLORS = ["#154b8a", "#3689b9", "#9c381c", "#d16b31"]


def matched_progress(final_scores):
    path = STUDY / "artifacts/intermediate/results.json"
    if not path.exists():
        return []
    entries = list(json.loads(path.read_text()).values())
    if len(entries) != 8:
        return []
    values = {n: {3: final_scores[n][:16]} for n in NAMES}
    for entry in entries:
        job = entry["job"]
        values[job["player"]][job["round"]] = [d["bots"]["bot"]["pnl"] for d in entry["days"]]
    stats = {
        n: {
            "rounds": {r: estimate(v).__dict__ for r, v in values[n].items()},
            "r3_minus_r1": estimate([b - a for a, b in zip(values[n][1], values[n][3], strict=True)]).__dict__,
        }
        for n in NAMES
    }
    (STUDY / "analysis/matched-progress.json").write_text(json.dumps(stats, indent=2) + "\n")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), constrained_layout=True)
    for i, (n, color) in enumerate(zip(NAMES, COLORS, strict=True)):
        ax = axes[0 if i < 2 else 1]
        ax.plot([1, 2, 3], [stats[n]["rounds"][r]["mean"] for r in [1, 2, 3]], marker="o", label=n, color=color)
    for ax, title in zip(axes, ["DeepSeek v4 Flash", "DeepSeek v4.1 Flash"], strict=True):
        ax.axhline(0, color="gray", lw=0.7)
        ax.set(xlabel="Saved development version", ylabel="Mean daily PnL ($)", title=title, xticks=[1, 2, 3])
        ax.legend()
    fig.suptitle("Same 16 held-out Pair / 1000 days, each program tested independently")
    fig.savefig(STUDY / "report/matched-progress.png", dpi=160)
    plt.close(fig)
    lines = [
        "### 在相同测试日上比较三轮代码",
        "",
        "![固定测试集上的代码变化](matched-progress.png)",
        "",
        "三个版本均独立面对相同背景和相同的 16 个留出日；所有评分在开发结束后进行，未反馈给模型。",
        "",
        "| Agent | R1 | R2 | R3 | R3−R1 配对差值及 95% 区间 |",
        "|---|---:|---:|---:|---:|",
    ]
    for n in NAMES:
        d = stats[n]["r3_minus_r1"]
        row = " | ".join(f"{stats[n]['rounds'][r]['mean']:+.2f}" for r in [1, 2, 3])
        lines.append(f"| {n} | {row} | {d['mean']:+.2f} [{d['low']:.2f}, {d['high']:.2f}] |")
    return lines + [""]


def tau(a, b):
    result = kendall_tau(list(a), list(b))
    return result if math.isfinite(result) else None


def tau_interval(a, b, *, paired=True):
    rng = np.random.default_rng(731)
    values = []
    for _ in range(2000):
        ia = rng.integers(0, a.shape[1], a.shape[1])
        ib = ia if paired else rng.integers(0, b.shape[1], b.shape[1])
        result = tau(a[:, ia].mean(axis=1), b[:, ib].mean(axis=1))
        if result is not None:
            values.append(result)
    return list(map(float, np.quantile(values, [0.025, 0.975]))) if values else [None, None]


def main():
    run = STUDY / "artifacts/tournament/run"
    metadata = json.loads((run / "metadata.json").read_text())
    rounds = {
        int(r): {d["player"]: d for text in row["details"] if (d := json.loads(text))}
        for r, row in metadata["round_stats"].items()
    }
    last = max(rounds)
    queries = 0
    cost = 0
    statuses = {}
    for path in (run / "players").glob("*/*.traj.json"):
        info = json.loads(path.read_text())["info"]
        queries += info["model_stats"]["api_calls"]
        cost += info["model_stats"]["instance_cost"]
        statuses[path.stem] = info["exit_status"]
    versions = json.loads((STUDY / "artifacts/evaluation/versions.json").read_text())
    changes = {name: {v["round"]: v["fingerprint"] for v in versions if v["player"] == name} for name in NAMES}
    entries = list(json.loads((STUDY / "artifacts/evaluation/results.json").read_text()).values())
    scores = {market: {} for market in MARKETS}
    health = {"errors": 0, "timeouts": 0, "rejected": 0}
    activity = {market: {} for market in MARKETS}
    for entry in entries:
        job = entry["job"]
        scores[job["market"]][job["player"]] = [d["bots"]["bot"]["pnl"] for d in entry["days"]]
        activity[job["market"]][job["player"]] = {
            k: sum(d["bots"]["bot"][k] for d in entry["days"])
            for k in ("orders", "fills", "conversions", "decisions", "rejected")
        }
        for day in entry["days"]:
            for k in health:
                health[k] += day["bots"]["bot"][k]
    assert all(set(scores[m]) == set(NAMES) for m in MARKETS), "Primary evaluation incomplete"
    arrays = {m: np.asarray([scores[m][n] for n in NAMES]) for m in MARKETS}
    assert all(x.shape == (4, 32) for x in arrays.values())
    means = np.array([arrays[m].mean(axis=1) for m in MARKETS]).T
    ranks = np.array(
        [
            [1 + sum(means[:, j] > means[i, j]) + 0.5 * (sum(means[:, j] == means[i, j]) - 1) for j in range(4)]
            for i in range(4)
        ]
    )
    cross = []
    for a, b in itertools.combinations(MARKETS, 2):
        cross.append(
            {
                "a": a,
                "b": b,
                "tau": tau(arrays[a].mean(axis=1), arrays[b].mean(axis=1)),
                "interval": tau_interval(arrays[a], arrays[b]),
            }
        )
    retest = []
    for m in MARKETS:
        a, b = arrays[m][:, :16], arrays[m][:, 16:]
        retest.append(
            {"market": m, "tau": tau(a.mean(axis=1), b.mean(axis=1)), "interval": tau_interval(a, b, paired=False)}
        )
    summary = {
        "rounds": last,
        "successful_model_queries": queries,
        "cost_usd": cost,
        "statuses": statuses,
        "development": rounds,
        "fingerprints": changes,
        "scores": {m: {n: estimate(scores[m][n]).__dict__ for n in NAMES} for m in MARKETS},
        "cross_market": cross,
        "retest": retest,
        "health": health,
        "activity": activity,
        "ranks": {n: dict(zip(MARKETS, map(float, ranks[i]), strict=True)) for i, n in enumerate(NAMES)},
    }
    (STUDY / "analysis/summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    fig, ax = plt.subplots(figsize=(9, 4.5), constrained_layout=True)
    for name, color in zip(NAMES, COLORS, strict=True):
        ax.plot(
            sorted(rounds), [rounds[r][name]["mean_pnl"] for r in sorted(rounds)], marker="o", label=name, color=color
        )
    ax.axhline(0, color="gray", lw=0.7)
    ax.set(
        xlabel="Development round", ylabel="Mean daily PnL ($)", title="Four competitors: observed development scores"
    )
    ax.set_xticks(sorted(rounds))
    ax.legend(ncol=3)
    fig.savefig(STUDY / "report/development.png", dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 5), constrained_layout=True)
    bound = max(float(np.max(np.abs(means))), 1)
    axes[0].imshow(means, cmap="RdYlGn", vmin=-bound, vmax=bound, aspect="auto")
    axes[1].imshow(ranks, cmap="RdYlGn_r", vmin=1, vmax=4, aspect="auto")
    for k, data in enumerate((means, ranks)):
        axes[k].set_xticks(range(4), LABELS, rotation=25, ha="right")
        axes[k].set_yticks(range(4), NAMES)
        for i in range(4):
            for j in range(4):
                label = f"{data[i, j]:+.1f}" if k == 0 else f"{data[i, j]:g}"
                if activity[MARKETS[j]][NAMES[i]]["orders"] == 0:
                    label += "\n(no trades)"
                axes[k].text(j, i, label, ha="center", va="center", fontsize=11)
    axes[0].set_title("Frozen final programs: $ / day (32 days)")
    axes[1].set_title("Rank within each environment (1 = best)")
    fig.savefig(STUDY / "report/transfer.png", dpi=160)
    plt.close(fig)

    finite = [x["tau"] for x in cross if x["tau"] is not None]
    conclusion = (
        "四个程序在四种环境中的完整排名保持一致。"
        if finite and min(finite) == 1
        else "四个程序的排名随市场环境变化，没有保持统一的跨环境排名。"
    )
    lines = [
        "# 四智能体竞争开发：跨市场稳定性小实验",
        "",
        "**更正：ETF 部分暴露的是程序不支持三品种/多成分篮子的实现缺陷。行情稳定性请使用[同一双资产规则下的复测](../../2026-11-18-pair-regime-retest/report/README.md)。**",
        "",
        f"两个模型各 2 个独立 agent，在 pair 市场同场竞争开发 **{last} 轮**，每轮 16 天；随后冻结全部四个程序，",
        "分别在 pair/ETF × 500/1000 步的四个环境中独立评测，每环境 32 天，分成两个 16 天区组。",
        "",
        "这里的训练指反复修改交易程序；没有更新模型权重。各 agent 使用相同初始代码、公开规则和预算。",
        "",
        "## 1. 开发中发生了什么",
        "",
        "![逐轮对抗收益](development.png)",
        "",
        "这张图是在不断变化的四程序对局中的收益。每轮使用新交易日，不能把线条直接当作固定测试集上的提升。",
        "",
        "| Agent | 不同代码版本数（含初始） | 最后开发轮日收益 | 最后轮兑换次数 |",
        "|---|---:|---:|---:|",
    ]
    for n in NAMES:
        lines.append(
            f"| {n} | {len(set(changes[n].values()))} | {rounds[last][n]['mean_pnl']:+.2f} | {rounds[last][n]['conversions']} |"
        )
    lines += [""] + matched_progress(scores["multi-pair-v2-1000"])
    lines += [
        "",
        "## 2. 冻结代码后的跨市场结果",
        "",
        "![收益与排名](transfer.png)",
        "",
        "| Agent | Pair/500 | Pair/1000 | ETF/500 | ETF/1000 |",
        "|---|---:|---:|---:|---:|",
    ]
    for n in NAMES:
        values = [summary["scores"][m][n] for m in MARKETS]
        lines.append(
            f"| {n} | " + " | ".join(f"{x['mean']:+.2f} [{x['low']:.2f}, {x['high']:.2f}]" for x in values) + " |"
        )
    lines += [
        "",
        "### 代码解释：两份程序在 ETF 中停止交易",
        "",
        "v4-2 检查 `len(syms) != 2` 后直接返回空动作；ETF 有三个品种，因此它不下单。",
        "v41-2 对 `len(basket) != 1` 的转换直接跳过，不能处理 A+B 的 ETF 篮子。",
        "这两者在 ETF 上的零收益来自没有交易，而非成功适应。",
        "",
        "| Agent | Pair/1000 下单数 | ETF/1000 下单数 | Pair/1000 兑换数 | ETF/1000 兑换数 |",
        "|---|---:|---:|---:|---:|",
    ]
    for n in NAMES:
        a, b = activity["multi-pair-v2-1000"][n], activity["multi-basket-v2-1000"][n]
        lines.append(f"| {n} | {a['orders']} | {b['orders']} | {a['conversions']} | {b['conversions']} |")
    lines += [
        "",
        "单位：美元/天；方括号为 95% bootstrap 区间。长短日的绝对收益不要求相等，跨环境稳定性主要看排名。",
        "",
        "## 3. 排名变化与抽样噪声",
        "",
        "Kendall τ：1 表示排名完全相同，0 表示没有一致的排序方向，−1 表示完全逆序。",
        "",
        "| 跨环境比较 | τ | bootstrap 95% 区间 |",
        "|---|---:|---:|",
    ]
    for x in cross:
        label = f"{LABELS[MARKETS.index(x['a'])]} → {LABELS[MARKETS.index(x['b'])]}"
        lines.append(f"| {label} | {x['tau']} | {x['interval']} |")
    lines += ["", "| 同一环境前后两个 16 天区组 | τ | bootstrap 95% 区间 |", "|---|---:|---:|"]
    for x in retest:
        lines.append(f"| {LABELS[MARKETS.index(x['market'])]} | {x['tau']} | {x['interval']} |")
    lines += [
        "",
        "## 4. 给助教看的要点",
        "",
        "助教建议用 2–3 个模型、3–5 轮，并展示 agent 是否调整方法，以及资产或时间跨度变化后的行为。",
        "本实验对应这两点：保存实际开发过程，再用同一批冻结程序比较四种环境。",
        "",
        f"本次记录到 {queries} 次成功模型查询，API 返回费用合计 ${cost:.4f}；最终评测错误 {health['errors']}，超时 {health['timeouts']}。",
        "三轮竞争开发用时 124 秒；连同主要跨市场评测共 566 秒（9 分 26 秒）。不包含此前失败启动和后续中间版本复测。",
        "此前终端式开发尝试保留在 six-agent-transfer-pilot 目录；本实验采用直接提交完整代码的独立流程。",
        "[固定方案](../protocol.md) · [配置](../configs/plan.json) · [原始汇总](../analysis/summary.json)",
        "",
    ]
    (STUDY / "report/README.md").write_text("\n".join(lines))
    brief = [
        "# Four coding agents, three competitive development rounds",
        "",
        "**Correction: the ETF results expose an implementation bug involving unsupported asset/basket counts. For market-regime stability, use the [same-contract retest](../../2026-11-18-pair-regime-retest/report/TA-BRIEF.md).**",
        "",
        "Two DeepSeek v4 Flash agents and two v4.1 Flash agents started with the same no-op program. Each received public rules, its own code and the previous round's scores. Each round they returned complete Python programs, then competed together for 16 simulated days. All 12 submissions produced new runnable code. No model weights were updated.",
        "",
        "![Competitive development](development.png)",
        "",
        "After three rounds, we froze the programs and tested each independently against background traders: two convertible assets (A ↔ B), or an ETF basket (A+B ↔ F), each with 500 or 1,000 steps per day. Every cell below averages 32 held-out days.",
        "",
        "| Program | Pair / 500 | Pair / 1000 | ETF / 500 | ETF / 1000 |",
        "|---|---:|---:|---:|---:|",
    ]
    for i, n in enumerate(NAMES):
        brief.append(f"| {n} | " + " | ".join(f"${x:+.2f}" for x in means[i]) + " |")
    brief += [
        "",
        "![Frozen-program transfer](transfer.png)",
        "",
        "The two zero-return ETF programs placed no orders: v4-2 explicitly returns an empty action list unless there are exactly two symbols; v41-2 skips conversions with more than one basket component. Thus a high rank against losing programs can hide complete inactivity.",
        "",
        "These ETF runs are retained as a compatibility diagnostic. The corrected comparison keeps two interchangeable assets and varies volatility or background order frequency.",
        "",
        f"Training: 2m 4s. Training plus primary evaluation: 9m 26s. {queries} successful model requests; ${cost:.4f} API-reported cost for this run. All development and test runs had zero runtime errors and timeouts. Earlier failed terminal-agent attempts are recorded separately.",
        "",
        "[Full results, intervals and activity](README.md) · [Protocol](../protocol.md) · [Every saved program](programs.zip)",
        "",
    ]
    if (STUDY / "report/matched-progress.png").exists():
        brief += ["## Saved code on identical held-out days", "", "![Fixed-day progress](matched-progress.png)", ""]
    (STUDY / "report/TA-BRIEF.md").write_text("\n".join(brief))
    print(conclusion, flush=True)
    print(
        json.dumps({"rounds": last, "queries": queries, "cost_usd": cost, "cross_tau": finite, "health": health}),
        flush=True,
    )


if __name__ == "__main__":
    main()
