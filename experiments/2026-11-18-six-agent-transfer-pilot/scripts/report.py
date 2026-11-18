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

NAMES = [f"{model}-{i}" for model in ("v4", "v41") for i in range(1, 4)]
MARKETS = ["multi-pair-v2-500", "multi-pair-v2-1000", "multi-basket-v2-500", "multi-basket-v2-1000"]
LABELS = ["Pair / 500", "Pair / 1000", "ETF / 500", "ETF / 1000"]
COLORS = ["#154b8a", "#3689b9", "#75b3ce", "#9c381c", "#d16b31", "#e6a267"]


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
    for entry in entries:
        job = entry["job"]
        scores[job["market"]][job["player"]] = [d["bots"]["bot"]["pnl"] for d in entry["days"]]
        for day in entry["days"]:
            for k in health:
                health[k] += day["bots"]["bot"][k]
    assert all(set(scores[m]) == set(NAMES) for m in MARKETS), "Primary evaluation incomplete"
    arrays = {m: np.asarray([scores[m][n] for n in NAMES]) for m in MARKETS}
    assert all(x.shape == (6, 32) for x in arrays.values())
    means = np.array([arrays[m].mean(axis=1) for m in MARKETS]).T
    ranks = np.array(
        [
            [1 + sum(means[:, j] > means[i, j]) + 0.5 * (sum(means[:, j] == means[i, j]) - 1) for j in range(4)]
            for i in range(6)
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
        xlabel="Development round", ylabel="Mean daily PnL ($)", title="Six competitors: observed development scores"
    )
    ax.set_xticks(sorted(rounds))
    ax.legend(ncol=3)
    fig.savefig(STUDY / "report/development.png", dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 5), constrained_layout=True)
    bound = max(float(np.max(np.abs(means))), 1)
    axes[0].imshow(means, cmap="RdYlGn", vmin=-bound, vmax=bound, aspect="auto")
    axes[1].imshow(ranks, cmap="RdYlGn_r", vmin=1, vmax=6, aspect="auto")
    for k, data in enumerate((means, ranks)):
        axes[k].set_xticks(range(4), LABELS, rotation=25, ha="right")
        axes[k].set_yticks(range(6), NAMES)
        for i in range(6):
            for j in range(4):
                axes[k].text(
                    j, i, f"{data[i, j]:+.1f}" if k == 0 else f"{data[i, j]:g}", ha="center", va="center", fontsize=11
                )
    axes[0].set_title("Frozen final programs: $ / day (32 days)")
    axes[1].set_title("Rank within each environment (1 = best)")
    fig.savefig(STUDY / "report/transfer.png", dpi=160)
    plt.close(fig)

    finite = [x["tau"] for x in cross if x["tau"] is not None]
    conclusion = (
        "六个程序在四种环境中的完整排名保持一致。"
        if finite and min(finite) == 1
        else "六个程序的排名随市场环境变化，没有保持统一的跨环境排名。"
    )
    lines = [
        "# 六智能体竞争开发：跨市场稳定性小实验",
        "",
        f"**结论：{conclusion}**",
        "",
        f"两个模型各 3 个独立 agent，在 pair 市场同场竞争开发 **{last} 轮**，每轮 24 天；随后冻结全部六个程序，",
        "分别在 pair/ETF × 500/1000 步的四个环境中独立评测，每环境 32 天，分成两个 16 天区组。",
        "",
        "这里的训练指反复修改交易程序；没有更新模型权重。各 agent 使用相同初始代码、公开规则和预算。",
        "",
        "## 1. 开发中发生了什么",
        "",
        "![逐轮对抗收益](development.png)",
        "",
        "这张图是在不断变化的六程序对局中的收益。每轮使用新交易日，不能把线条直接当作固定测试集上的提升。",
        "",
        "| Agent | 不同代码版本数（含初始） | 最后开发轮日收益 | 最后轮兑换次数 |",
        "|---|---:|---:|---:|",
    ]
    for n in NAMES:
        lines.append(
            f"| {n} | {len(set(changes[n].values()))} | {rounds[last][n]['mean_pnl']:+.2f} | {rounds[last][n]['conversions']} |"
        )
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
        f"正式重跑记录到 {queries} 次成功模型查询，费用 ${cost:.4f}；评测错误 {health['errors']}，超时 {health['timeouts']}。",
        "首次启动因未限制工具输出出现上下文超限，完整保留为 attempt-1，未纳入以上六程序结果。",
        "[固定方案](../protocol.md) · [配置](../configs/pilot.yaml) · [原始汇总](../analysis/summary.json)",
        "",
    ]
    (STUDY / "report/README.md").write_text("\n".join(lines))
    print(conclusion, flush=True)
    print(
        json.dumps({"rounds": last, "queries": queries, "cost_usd": cost, "cross_tau": finite, "health": health}),
        flush=True,
    )


if __name__ == "__main__":
    main()
