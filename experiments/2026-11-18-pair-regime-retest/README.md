# 四程序在同一交易规则内的行情稳定性复测

沿用四 agent 三轮开发后的冻结代码，固定双资产规则，在原市场、低波动、高波动、随机订单更少四种行情各测 32 天。
不更改程序，不调用模型。原市场复用完全相同种子和设置的已有结果。

- [结果和图表](report/README.md)
- [英文简报](report/TA-BRIEF.md)
- [五页英文 PowerPoint：市场、实验设置与排名稳定性](report/MarketClash_Experiment.pptx)
- [固定方案](protocol.md)
- [参数快照](configs/)
- [结果摘要](analysis/summary.json)

运行：

```bash
.venv/bin/python experiments/2026-11-18-pair-regime-retest/scripts/run.py
```

报告重建：

```bash
MPLCONFIGDIR=/private/tmp/marketclash-pilot-mpl .venv/bin/python experiments/2026-11-18-pair-regime-retest/scripts/report.py
```

启动脚本拒绝覆盖已有结果。原始数据和程序复制件保存在 `artifacts/`。

新增 384 个模拟日用时 349 秒（5 分 49 秒），没有模型调用。四个程序在四种行情中均有成交，错误和超时均为 0。

## 原始材料恢复

[实验归档 Release](https://github.com/XinyuGuan/MarketClash/releases/tag/experiment-pair-regime-retest-20261118)
包含四份代码、三种新行情的逐日评分、复用的原市场评分、配置来源与运行记录。
`archive.json` 和 `inventory.json` 分别记录归档及逐文件 SHA-256。复用的运行镜像下载地址也在 `archive.json` 中。

```bash
gh release download experiment-pair-regime-retest-20261118 --repo XinyuGuan/MarketClash \
  --pattern '2026-11-18-pair-regime-retest-data.tar.gz' \
  --dir experiments/2026-11-18-pair-regime-retest/archives
python3 experiments/verify.py 2026-11-18-pair-regime-retest
tar -xzf experiments/2026-11-18-pair-regime-retest/archives/2026-11-18-pair-regime-retest-data.tar.gz
```

在干净副本中解压，随后可执行上面的报告重建命令。
