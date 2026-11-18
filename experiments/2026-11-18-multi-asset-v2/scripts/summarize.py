"""Check completed validation payloads and render the archived result tables/figure."""

import argparse
import gzip
import json
import math
import shutil
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    study = args.study
    summary = {}
    for name in ("pair", "basket"):
        directory = study / "artifacts" / f"validate-{name}"
        score = json.loads((directory / "scorecard.json").read_text())
        manifest = json.loads((directory / "manifest.json").read_text())
        records = [json.loads(line) for line in (directory / "records.jsonl").read_text().splitlines()]
        counts = Counter((r["kind"], str(r["item"])) for r in records)
        assert len(counts) == 13 and set(counts.values()) == {200}
        health = Counter()
        payloads = list((directory / "days").rglob("*.json.gz"))
        assert len(payloads) == len(records) == 2600
        for path in payloads:
            with gzip.open(path, "rt") as stream:
                day = json.load(stream)
            assert day["audit"]["cash_ticks"] == day["audit"]["pnl_ticks"] == 0
            assert not any(day["audit"]["positions"].values())
            for bot in day["bots"].values():
                assert bot["errors"] == bot["timeouts"] == 0
                assert bot["decisions"] == 1000
                health.update({k: bot[k] for k in ("errors", "timeouts", "decisions", "rejected")})
        assert len(score["a2"]) == score["a2_comparisons"] == 9 * (len(manifest["params"]["symbols"]) + 1)
        assert len(score["precision"]) == 3
        summary[name] = {"days": len(records), "health": dict(health), "scorecard": score}
        shutil.copy2(directory / "scorecard.json", study / "analysis" / f"validation-{name}.json")
        print(f"{name}: all 2600 daily payloads and 13 fixed lineups checked", flush=True)
    (study / "analysis/summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    lines = [
        "# 多资产 v2 验收结果",
        "",
        "市场参数先由背景订单流拟合，再固定运行以下验证。每个策略或配对各 200 天、1,000 步/天。",
        "每市场 2,600 天，共 5,200 天；所有原始逐日日志已检查守恒、实际决策次数和程序健康。",
        "",
        "## 简单策略检查",
        "",
        "原 A2 八种策略及审查中的多资产动量，各自单独面对背景市场；同时检查各品种和组合收益。",
        "Bonferroni 校正后区间下界不大于零即通过既定检查。",
        "",
        "| 市场 | 校正后的检验数 | 通过数 | 结果 |",
        "|---|---:|---:|---|",
    ]
    for name, row in summary.items():
        score = row["scorecard"]
        lines.append(
            f"| {name} | {score['a2_comparisons']} | {sum(r['passes'] for r in score['a2'])} | {'通过' if score['a2_passed'] else '未通过'} |"
        )
    lines += [
        "",
        "## 固定参考程序的表现",
        "",
        "各程序独立面对背景市场，美元/天，95% bootstrap 区间。套利收益不作为验收门槛。",
        "",
        "| 市场 | 动量 | 套利 |",
        "|---|---:|---:|",
    ]
    for name, row in summary.items():
        values = []
        for reference in ("momentum", "arbitrage"):
            x = row["scorecard"]["references"][reference]
            values.append(f"{x['mean']:+.2f} [{x['low']:.2f}, {x['high']:.2f}]")
        lines.append(f"| {name} | {' | '.join(values)} |")
    lines += [
        "",
        "![参考收益与评分精度](results.png)",
        "",
        "## 开发评分精度",
        "",
        "下表使用独立种子的真实双程序同日收益差，误差为 `1.96 × sd / √n`。正式开发配置采用 200 天。",
        "原 $10 目标所需天数仍列出；200 天是控制耗时的实施选择，修订记录见 [protocol.md](../protocol.md)。",
        "",
        "| 市场 | 配对 | 平均收益差 | 差值标准差 | 8 天半宽 | 200 天半宽 | 原 $10 目标所需天数 |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for name, row in summary.items():
        for x in row["scorecard"]["precision"]:
            d = x["difference"]
            lines.append(
                f"| {name} | {' / '.join(x['pair'])} | {d['mean']:+.2f} | {d['sd']:.2f} | {x['half_width_by_days']['8']:.2f} | {x['half_width_by_days']['200']:.2f} | {x['selected_days']} |"
            )
    lines += ["", "完整分品种结果和程序健康统计见 [analysis/summary.json](../analysis/summary.json)。", ""]
    (study / "report/results.md").write_text("\n".join(lines))

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), constrained_layout=True)
    for i, name in enumerate(summary):
        score = summary[name]["scorecard"]
        for j, strategy in enumerate(("momentum", "arbitrage")):
            point = score["references"][strategy]
            y = i * 3 + j
            axes[0].errorbar(
                point["mean"],
                y,
                xerr=[[point["mean"] - point["low"]], [point["high"] - point["mean"]]],
                fmt="o",
                capsize=4,
                color=("#ad482d", "#15786d")[j],
            )
        x = score["precision"][2]
        days = [8, 50, 100, 200, 400]
        axes[1].plot(days, [1.96 * x["difference"]["sd"] / math.sqrt(n) for n in days], marker="o", label=name)
    axes[0].set_yticks([0, 1, 3, 4], ["Pair: momentum", "Pair: arbitrage", "ETF: momentum", "ETF: arbitrage"])
    axes[0].invert_yaxis()
    axes[0].axvline(0, color="gray", linewidth=0.8)
    axes[0].set_xlabel("Mean daily PnL ($), 95% bootstrap interval")
    axes[0].set_title("Frozen references, 200 independent days")
    axes[1].axvline(200, color="gray", linestyle="--", label="Development: 200 days")
    axes[1].set(
        xlabel="Simulated days per round",
        ylabel="95% half-width of mean difference ($)",
        title="Momentum vs arbitrage: paired precision",
    )
    axes[1].legend()
    fig.savefig(study / "report/results.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
