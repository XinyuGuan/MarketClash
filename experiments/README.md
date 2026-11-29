# 实验档案

每个目录对应一项完整实验；条件、区组和重复运行放在该实验内部。
共享实现继续保留在 `codeclash/experiments/` 和 `codeclash/arenas/marketclash/`。

本页是所有实验的总索引。最近一批训练已停止，历史查看入口是
[进度概览](2026-11-29-d41-budget-grid-r3/progress/README.md)和
[全部 200 条任务表](2026-11-29-d41-budget-grid-r3/progress/runs.md)。
这两张表由服务器记录生成，每次更新都注明采集时间。
研究表的 ID 采用[语义命名规则](IDENTIFIERS.md)：名称体现实验、条件、玩家和轮次；
哈希单独用于内容校验。

计划中的研究：[代码修改的适应与泛化实验方案](../docs/plans/code-adaptation-generalization-experiment-plan.md)
（2026-11-29 最新状态：D41 的 25 设置 × 8 次＝200 条训练计划已停止，三台训练服务和模型代理已关闭。当前版本保留为修改前检查点，开发流程差异见[审计报告](2026-11-29-d41-budget-grid-r3/analysis/codeclash-compatibility-audit-20261129.md)。R2 全部退役为工程记录；其余模型／人数／结构模块尚未执行。完整研究方案仍保留五个主模型、2–10 人竞争、token 曲线和 N=3–7 双向迁移，共 17 个市场配置）。

服务器部署、启动范围与分批安排见[实验执行列表](../docs/plans/code-generalization-experiment-list.md)。

| 实验 | 内容 | 原始材料状态 |
|---|---|---|
| [2026-11-29 D41 R3 网格（已停止）](2026-11-29-d41-budget-grid-r3/README.md) | 同样 25×8 条；当前代码与记录保留为修改前检查点 | [开发流程差异审计](2026-11-29-d41-budget-grid-r3/analysis/codeclash-compatibility-audit-20261129.md)、[停机记录](2026-11-29-d41-budget-grid-r3/analysis/operator-stop-20261129.json)、[历史进度表](2026-11-29-d41-budget-grid-r3/progress/runs.md) |
| [2026-11-28 D41 三机网格（已退役）](2026-11-28-d41-budget-grid-r2/README.md) | R={5,10,15,20,25} × T={20,25,30,35,40}；每设置 8 次 | 全部作为工程记录，不计入 R3；原始现场与归档保留；[历史运行总表](2026-11-29-d41-budget-grid-r3/progress/runs.md)；[最终结果位置](2026-11-28-d41-budget-grid-r2/results/README.md) |
| [2026-11-28 D41 首次预算网格](2026-11-28-d41-budget-grid/README.md) | 原生工程试跑、固定策略校准、原 35×12 队列 | 工程试跑完成；正式队列于 14:08 PST 按用户要求停止。未完成轨迹保留，不混入新版正式样本 |
| [2026-11-28 泛化实验容量检查](2026-11-28-generalization-preflight/README.md) | GLM／小米模型清单；本机与两台服务器真实模拟测速 | 620 个交易日全部通过；服务器 16＋3 槽，本机 2 槽备用；没有调用模型 |
| [2026-11-18 同规则行情复测](2026-11-18-pair-regime-retest/README.md) | 四份冻结程序在双资产规则内比较波动与随机订单频率变化 | 四环境各 32 天；替代先前由 ETF 不兼容驱动的迁移解释 |
| [2026-11-18 四 agent 竞争开发](2026-11-18-four-agent-direct-pilot/README.md) | 两模型各两个 agent，三轮竞争开发，四环境迁移和固定日复测 | 12 次提交全部成功；保存所有代码版本、逐日评分和图表 |
| [2026-11-18 六 agent 未完成尝试](2026-11-18-six-agent-transfer-pilot/README.md) | 两次终端式开发启动失败记录 | 保留配置和轨迹；不作为有效训练结果 |
| [2026-10-30 C11](2026-10-30-c11/README.md) | 历史双模型开发实验及汇总评测 | 保存现有汇总；缺少原始运行日志和逐轮程序 |
| [2026-11-13 合作／竞争](2026-11-13-cooperation-competition/README.md) | 试跑、12 次正式开发、动态分析和最终结果 | 现有运行目录、程序快照及环境镜像已归档 |
| [2026-11-18 多资产验证](2026-11-18-multi-asset-validation/README.md) | 两个新市场的工程检查及回归结果 | 保存逐日数据、容器试跑、验证日志及环境镜像；没有运行 LLM 实验 |
| [2026-11-18 多资产 v2](2026-11-18-multi-asset-v2/README.md) | P1 拟合、简单策略检查、评分精度和参考程序隔离 | 新版本独立归档；保留多资产 v1 和历史社会实验 |

## 目录约定

```text
YYYY-MM-DD-experiment-name/
  README.md          # 实验说明、固定设置、各类记录的入口
  protocol/          # 方案和固定的评测规则
  configs/           # 实际配置快照；注明尚未运行的配置
  scripts/           # 启动、恢复、分析命令
  progress/          # 运行中的记录，不作为最终研究结果
    README.md        # 当前汇总、运行中任务、更新时间
    runs.md          # 全部条件和重复，包含等待、失败及重跑
    latest.json      # 当前逐任务记录，供脚本读取
    history/         # 每次采集的进度快照，仅本地保留
  artifacts/         # 原始运行材料：条件、重复、程序、消息、逐日结果
  analysis/          # 分析过程、工程检查、估算及审计记录
  results/           # 已冻结的最终指标、统计表和数据说明
  report/            # 报告和图表
  archive.json       # 来源提交、下载地址、文件大小、SHA-256、缺失项
  archives/          # 下载的压缩包；不进入 Git
  source/            # 恢复的对应版本源码包；不进入 Git
```

这次归档保留旧配置、报告和 `logs/` 路径，避免改变已有脚本。小文件是归档时的快照；
原始日志通过 `artifacts/` 下的相对符号链接集中访问。恢复数据包后，这些链接自动生效。
新实验可以直接把输出写到自己的 `artifacts/` 下。已冻结实验的内部结构和 manifest 不改动。
旧实验已经保存在 `analysis/` 或 `report/` 中的最终结果继续沿用原位置，通过本索引访问；
不为统一目录名而移动历史文件。`results/` 是新实验的最终结果入口，未完成时明确标记未产出。

当前批次的进度更新命令（在仓库根目录执行）：

```bash
python experiments/2026-11-29-d41-budget-grid-r3/scripts/refresh_progress.py
```

该命令只读取日志并更新本地表格，不发起模型调用或模拟。不会自动安装定时任务。
可读总表与最新 JSON 可随代码保存；频繁变化的 `progress/history/` 不进入 Git。

## 备份与恢复

文档、配置、结果摘要和图表由 Git 保存。大文件存放在本仓库各实验对应的 Release：
[历史实验归档](https://github.com/XinyuGuan/MarketClash/releases/tag/experiment-archives-20261118) 和
[多资产 v2 归档](https://github.com/XinyuGuan/MarketClash/releases/tag/experiment-multi-v2-20261118)，
与代码版本发布分开；仓库为私有，下载需要访问权限。每项实验的 `archive.json` 列出对应资产及校验值。
数据包保留仓库相对路径，并包含逐文件 SHA-256 清单；容器镜像另外保存为可 `docker load` 的包。
源码包包含当时版本的代码和依赖锁文件，不包含 `.env` 或认证信息。

在仓库根目录运行，例如恢复合作／竞争实验：

```bash
EXP=2026-11-13-cooperation-competition
mkdir -p "experiments/$EXP/archives"
gh release download experiment-archives-20261118 --repo XinyuGuan/MarketClash \
  --pattern "$EXP-*.tar.gz" --dir "experiments/$EXP/archives"
python3 experiments/verify.py "$EXP"
tar -xzf "experiments/$EXP/archives/$EXP-data.tar.gz"
docker load -i "experiments/$EXP/archives/$EXP-images.tar.gz"
```

在干净副本中恢复，避免覆盖正在运行的实验。数据包解压到仓库根目录；镜像包只交给 `docker load`。
运行历史实验前按该实验 README 切换源码版本。记录的模型调用可以检查，重新请求模型属于新运行，
不能保证逐字重现旧输出。C11 即使恢复所有现存备份，仍然缺少其历史原始日志。

## 后续实验归档要求

- 开始前保存问题、配置、种子、代码提交、依赖和镜像版本，以及完整启动命令。
- 运行时保存所有条件和重复，包括失败、拒绝候选、消息、程序版本与用量。
- 结束后保存逐日结果、分析脚本、图表和报告；记录缺失或未执行的检查。
- 上传原始材料备份并验证下载校验值，再标记“已备份”；仅被 Git 忽略的本地目录不算备份。
- 保留旧结果；改变方案或重新运行时使用新的输出目录，不覆盖冻结材料。
