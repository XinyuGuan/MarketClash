# 四 agent × 三轮：竞争开发与跨市场评分

**实际运行：DeepSeek v4 Flash、v4.1 Flash 各两个独立 agent，直接提交完整交易程序，三轮同场竞争。**

**更正：ETF 零交易源于代码不支持该资产结构。汇报行情稳定性时，请使用[同一双资产规则下的复测](../2026-11-18-pair-regime-retest/README.md)。**

- [给助教看的结果和图表](report/README.md)
- [英文简报](report/TA-BRIEF.md)
- [固定流程和评测设置](protocol.md)
- [请求与预算范围](outbound-preview.json)
- [机器可读结果](analysis/summary.json)
- [全部程序版本](report/programs.zip)
- [运行与代码一致性检查](analysis/audit.json)

训练市场为 multi-pair-v2，每轮四程序同场，16 天 × 1,000 步。每轮并行生成四份新代码，
模型收到公开规则、自身代码和上一轮真实评分摘要。没有提供参考算法，没有修改模型权重。
模型使用 OpenRouter 的 DeepInfra FP8 路由；源代码和引擎版本保存在运行清单中。

第三轮后冻结四份程序，逐个独立面对背景交易者，在 pair/ETF × 500/1,000 步的四个环境各测 32 天。
每环境另比较前后两个 16 天区组的排名一致性。评测种子与开发分离；所有模型调用在冻结后结束。

## 复现

以下启动命令会产生新的模型调用，输出应使用本目录的新副本，避免覆盖原始结果：

```bash
.venv/bin/python experiments/2026-11-18-four-agent-direct-pilot/scripts/run.py
```

报告重建不调用模型：

```bash
MPLCONFIGDIR=/private/tmp/marketclash-pilot-mpl .venv/bin/python experiments/2026-11-18-four-agent-direct-pilot/scripts/report.py
```

原始请求、响应、预算、三轮代码、对局反馈和逐日评测在 `artifacts/`。
此前未完成有效实验的六 agent 终端尝试保留在相邻目录，没有混入本次四 agent 的结果。

## 原始材料恢复

原始材料备份在[实验 Release](https://github.com/XinyuGuan/MarketClash/releases/tag/experiment-four-agent-pilot-20261118)。
每项下载的大小与 SHA-256 见 `archive.json`；`inventory.json` 保存逐文件校验值。
归档包含全部请求、响应、预算、代码版本、反馈和逐日评分及行为计数。该评测流程未保存完整逐笔盘口日志。

```bash
gh release download experiment-four-agent-pilot-20261118 --repo XinyuGuan/MarketClash \
  --pattern '2026-11-18-four-agent-direct-pilot-data.tar.gz' \
  --dir experiments/2026-11-18-four-agent-direct-pilot/archives
python3 experiments/verify.py 2026-11-18-four-agent-direct-pilot
tar -xzf experiments/2026-11-18-four-agent-direct-pilot/archives/2026-11-18-four-agent-direct-pilot-data.tar.gz
```

在干净副本中解压。运行引擎源码为 `22d1017`；本次启动和报告脚本保存在 `76e128b`。
容器沿用[多资产 v2 镜像归档](https://github.com/XinyuGuan/MarketClash/releases/tag/experiment-multi-v2-20261118)，
镜像 ID 和校验值见 `analysis/audit.json` 与 `archive.json` 的 `runtime_archive`。
