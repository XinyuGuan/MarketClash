# 复现命令

从仓库根目录运行；所有输出使用新目录，不覆盖已冻结的 `artifacts/`。
Python 依赖由仓库锁文件管理；这些检查不调用 LLM。

```bash
uv sync --extra dev
ARENA=codeclash/arenas/marketclash
EXP=experiments/2026-11-18-multi-asset-v2
OUT=logs/multi-v2-replay

# 按背景市场报价误差拟合 P1；两个市场分别保存完整迭代。
.venv/bin/python "$ARENA/tools/multi_asset_calibrate.py" --help
.venv/bin/python "$ARENA/tools/multi_asset_calibrate.py" --kind pair --jobs 4 --out "$OUT/fit-pair"
.venv/bin/python "$ARENA/tools/multi_asset_calibrate.py" --kind basket --jobs 4 --out "$OUT/fit-basket"

# 检查仓库冻结的参数，每市场 2,600 个完整模拟日。
.venv/bin/python "$ARENA/tools/multi_asset_validate.py" --params "$ARENA/markets/multi-pair-v2.json" --jobs 4 --out "$OUT/validate-pair"
.venv/bin/python "$ARENA/tools/multi_asset_validate.py" --params "$ARENA/markets/multi-basket-v2.json" --jobs 4 --out "$OUT/validate-basket"

.venv/bin/python "$ARENA/tools/multi_asset_check.py" --market multi-pair-v2 --seed 68010000 --days 8 --out "$OUT/engineering-pair"
.venv/bin/python "$ARENA/tools/multi_asset_check.py" --market multi-basket-v2 --seed 68010000 --days 8 --out "$OUT/engineering-basket"
.venv/bin/python "$EXP/scripts/regress_single.py" --out "$OUT/legacy-regression"
.venv/bin/pytest -q tests/arenas/test_marketclash*.py tests/experiments/

# 需要本机 Docker；只构建新标签。
.venv/bin/python -m codeclash.arenas.marketclash.images --rebuild
.venv/bin/python "$EXP/scripts/check_image.py"
.venv/bin/python "$EXP/scripts/check_private_evaluation.py" --out "$OUT/private-evaluation"
.venv/bin/codeclash run configs/test/marketclash_multi.yaml --cleanup --output-dir "$OUT/tournament-smoke"
git log -1 --format='commit: %H' > "$OUT/tournament-smoke/run_manifest.txt"
```

后续真实开发实验使用 `configs/pvp/MarketClashMulti__deepseek.yaml`，200 天/轮、5 轮；
本次没有执行这个配置，没有模型 API 费用。
切换 ETF 时只改 `game.market: multi-basket-v2`，另存配置和输出目录。

分析入口示例（`RUN` 为实际锦标赛目录）：

`progress.py` 需要锦标赛父目录中的 `run_manifest.txt` 记录本次运行的源码提交。
从干净源码副本运行并在启动时保存上述清单；不要事后填入另一个源码版本。

```bash
.venv/bin/python "$ARENA/tools/progress.py" "$RUN" --out "$RUN/progress"
.venv/bin/python "$ARENA/tools/rankings.py" "$RUN/progress" --markets multi-pair-v2,multi-basket-v2 --out "$RUN/rankings"
.venv/bin/python "$ARENA/tools/panel.py" "$RUN/progress" --markets multi-pair-v2,multi-basket-v2 --out "$RUN/panel"
.venv/bin/python "$ARENA/tools/retest.py" "$RUN" --markets multi-pair-v2,multi-basket-v2 --blocks 5 --block-days 200 --out "$RUN/retest"
.venv/bin/python "$ARENA/tools/cross_setting.py" "$RUN" --markets multi-pair-v2,multi-basket-v2 --out "$RUN/cross-setting"
```

原始逐日日志是 `artifacts/validate-*/days/**/*.json.gz`；`records.jsonl` 为逐日评分摘要。
`scorecard.json` 的 `selected_days` 指原 $10 精度目标所需样本量，实际开发配置采用 200 天；
修订时间和理由见 [protocol.md](../protocol.md)。
完整验证输出恢复后，运行 `.venv/bin/python "$EXP/scripts/summarize.py"` 可重新核验所有
逐日文件并生成汇总和图表；此命令不会重跑模拟或修改原始数据。
