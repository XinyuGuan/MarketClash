# 启动、恢复与分析

## 检查已有结果（不调用模型）

先按[归档说明](../../README.md)恢复数据，保留包里的原始 `logs/` 路径。
实际分析脚本也在包中，没有改写：

- `logs/market-social-formal-parallel-20261113/detailed-report/analyze.py`：从逐轮记录重建统计和图表。
- `logs/market-social-formal-parallel-20261113/detailed-report/build_doc.py`：生成报告。
- `logs/market-social-formal-parallel-20261113/audit_formal.py`：执行完整性检查。
- 同目录的 `run_experiment.py`、`supervise.py`：当时实际使用的启动和中断恢复脚本。

历史分析脚本会写入旧 `docs/reports/market-social-20261113/`，并使用 macOS 的 Arial Unicode 字体；
报告生成还需 `python-docx`。已经生成的报告和图表直接保存在本实验 `report/` 中。

```bash
# 在对应版本的独立源码副本中运行；数据解压到该副本根目录。
uv sync --extra dev
.venv/bin/python logs/market-social-formal-parallel-20261113/detailed-report/analyze.py
```

## 当时的正式启动命令

以下记录历史命令；已完成目录不需要再次启动。密钥由环境变量 `OPENROUTER_API_KEY` 提供。
源代码版本：`92bb46e368ab778fc93c78a6a63f6f4dcf5035c8`。

```bash
colima start --cpu 4 --memory 6
PY=.venv/bin/python
RUN=logs/market-social-formal-parallel-20261113
"$PY" -m codeclash.experiments.market_social freeze   --config configs/experiments/market_social_parallel.yaml --out "$RUN"
PYTHONPATH=. "$PY" -u "$RUN/run_experiment.py" > "$RUN/console.log" 2>&1
# 当时遇到接口中断后，使用此入口恢复：
PYTHONPATH=. "$PY" -u "$RUN/supervise.py" > "$RUN/supervisor.log" 2>&1
```

## 新建同配置运行

使用单独的源码副本及原镜像，选择尚不存在的目录。以下 `develop` 会产生新的模型调用和费用。

```bash
PY=.venv/bin/python
NEW_RUN=logs/market-social-replication-01
"$PY" -m codeclash.experiments.market_social freeze   --config configs/experiments/market_social_parallel.yaml --out "$NEW_RUN"
"$PY" -m codeclash.experiments.market_social develop --out "$NEW_RUN"
"$PY" -m codeclash.experiments.market_social evaluate --out "$NEW_RUN"
```

源码包恢复：新建空目录，将 `source/source-92bb46e.tar.gz` 解压进去，安装锁定依赖，再恢复实验数据。
正式归档保留本次输出；新调用的结果另存，不覆盖原目录。
