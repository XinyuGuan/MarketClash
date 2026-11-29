# DeepSeek V4.1 开发预算实验

**已退役（2026-11-29）：** 用户同意 200 条全部重新运行。三台旧队列均已停止，现场和已有归档保留；本批全部作为工程材料，不进入 R3 正式分析。[新的 R3 批次](../2026-11-29-d41-budget-grid-r3/README.md)。

这批实验比较总开发轮数和每轮模型交互上限对程序开发及后续泛化表现的影响。
正式清单是 **25 种设置 × 8 次独立重复，共 200 条四 agent 训练轨迹**。
训练在三台服务器上运行，本机保留实验说明、配置、进度表、分析及归档记录。

[当前进度](progress/README.md) · [全部 200 条任务](progress/runs.md) · [最终结果](results/README.md) · [所有实验](../README.md)

**2026-11-29 有效性纠正：** 对此前 27 条完成轨迹的完整审计发现，9 条因主机评测目录权限错误没有启动交易程序，
另有保存期间后台写入的证据。主机无效队列已停止并保留现场；原来的完成数量不能当作有效训练数量。
见[保存一致性与结果有效性审计](analysis/snapshot-consistency-audit-20261129.md)。

代码快照研究表的标识符遵循[语义命名规则](../IDENTIFIERS.md)。
短名如 `R20-T25-rep01`；完整快照 ID 包含实验、条件、执行尝试、模型与玩家、产生轮次。
原始运行键与可读名称保留显式映射。

## 固定设置

| 项目 | 配置 |
|---|---|
| 模型 | `deepseek/deepseek-v4.1-flash` |
| 调用路由 | OpenRouter，固定 `deepinfra/fp8`，不允许回退 |
| 推理 | `effort=low` |
| 开发框架 | mini-SWE-agent 2.4.2，CodeClash 原生终端式开发 |
| 每条轨迹 | 4 个同模型 agent，独立会话与工作区，共同竞争 |
| 总轮数 R | 5、10、15、20、25 |
| 每人每轮交互上限 T | 20、25、30、35、40；允许提前提交 |
| 重复 | 每个 R×T 设置独立运行 8 次 |
| 费用限制 | 每人每轮沿用 `$1 cost_limit`，不另加累计 token 或费用停止线 |
| 训练市场 | S5：A/B 可 1:1 兑换，C1/C2/C3 为独立资产，105 个背景交易者 |
| 每轮评分 | 32 个新随机日 × 2 套身份安排，共 64 次模拟；每天 1,000 步 |
| 初始评测 | 第 0 轮，不调用模型；不计入 R |
| 完整训练量 | 3,000 个四人开发轮次，即 12,000 个 agent 开发阶段；另有 800 份第 0 轮初始快照 |
| 模型交互上限合计 | 360,000 次原生交互；HTTP 重试单独记录 |

开发反馈只包含允许的公开行情、自身执行信息及匿名比分，不包含隐藏基本价值、对手代码或留出测试结果。
完整清单和节点分配见 [cluster.json](configs/cluster.json)，当前网格定义见 [design.json](configs/design.json)。
完整研究方案见[代码适应与泛化计划](../../docs/plans/code-adaptation-generalization-experiment-plan.md)。
本批是其中的 D41 预算网格；其他模型和其他训练模块另行登记。

## 本地文件位置

| 位置 | 保存内容 |
|---|---|
| `configs/` | 正式设置、200 条任务和节点分配 |
| `scripts/` | 部署、启动、进度采集、转发、归档与故障处置脚本 |
| `progress/README.md` | 最新汇总和当前正在运行的任务 |
| `progress/runs.md` | 全部 200 条任务，包括尚未开始的任务 |
| `progress/latest.json` | 逐任务状态、轮数、费用、时间、材料路径和重跑标记 |
| `progress/history/` | 每次采集的历史快照；只在本地保存 |
| `analysis/` | 预算估算、故障审计、检查记录等分析材料 |
| `results/` | 最终评分和统计结果；当前只登记产出状态 |

`analysis/progress.json` 保留为旧链接的兼容副本，由同一次采集生成。
现有的其他分析文件保留原位置。进度表不保存 API 密钥、原始提示词或隐藏种子。

## 查看和更新

在仓库根目录运行：

```bash
python experiments/2026-11-28-d41-budget-grid-r2/scripts/progress_cluster.py
```

采集程序通过已配置的 SSH 连接读取服务器日志，生成当前概览、全部任务表及 JSON，另存历史快照。
采集不会启动训练或消耗模型调用；读取失败时不把旧记录标成新进度。
本地表格是带时间戳的快照，不是自动后台监控。

三台服务器另有每 30 秒采样的磁盘监控：`storage/samples.jsonl` 保存容量与 inode 历史，
`storage/latest.json` 保存 5/15/60 分钟净增长率和近期高写入速率下的耗尽时间预测。
预测保留最近 6 小时的增长情景，不因故障后释放临时文件就判断容量安全。
16 核机的数据盘另存于 `storage-data/`。主机恢复调度器在系统盘低于 6 GiB、数据盘低于 20 GiB，
或 `/data` 不再是独立挂载时暂停领取新轨迹；在途模型调用继续完成。
本地进度更新会一并读取这些记录。[磁盘故障记录](analysis/disk-incident-20261128.md)。

查看表格时，“当前第 14 / 20 轮”表示第 14 轮正在开发或评分；“完成轮数”才是已经评分结束的轮数。
一个 agent 完成代码开发只算一个开发阶段，四个 agent 完成代码开发并完成当轮对局后才算一个完整开发轮次。

## 服务器和原始材料

| 节点 | 并行轨迹 | 服务器工作目录 |
|---|---:|---|
| 16 核 `168.144.61.52` | 12 | `/opt/marketclash-generalization/grid-r2-primary` |
| 4 核 `159.223.134.84` | 6 | `/opt/marketclash-generalization/grid-r2-fourcore` |
| 2 核 `159.89.236.54` | 1 | `/opt/marketclash-generalization/grid-r2-twocore` |

每条轨迹保存于 `runs/<run_id>/`。每名 agent 每轮的完整工作区保存在
`rounds/<轮号>/players/<agent>/workspace.tar.gz`，相邻文件记录会话、用量及完成状态。
轮级目录保存比分和逐日材料。

16 核机另有一块 **500 GiB 数据盘，已挂载到 `/data`**。此前只监控了 80 GiB 系统盘，
遗漏了这块盘；2026-11-28 的修正将本批任务数据写到
`/data/marketclash-generalization/grid-r2-primary/runs/`。
`/opt/.../runs/<run_id>` 保留为对应目录的链接，原始路径继续有效。
迁移逐文件校验后才清理系统盘冗余副本；正在运行的旧任务跳过，结束后自动迁移。
本机保留每轮完整代码快照，没有减少保存轮数。

恢复任务使用 `TMPDIR=/data/marketclash-generalization/tmp`，并将编辑容器的 `/workspace`
和评测容器的 `/bots` 挂载到该盘。归档暂存使用 `/data/marketclash-generalization/archive-staging`。
市场引擎、镜像、初始代码、种子注册表、提示和 R/T/$1 设置保持不变。
[迁移校验](analysis/data-volume-migration-validation.json)与[同种子评测对照](analysis/data-volume-container-validation.json)均通过；
冻结文件哈希与恢复服务记录见[启动回执](analysis/data-volume-recovery-started.json)。

16 核机完成的完整日志上传到 4 核机的
`/opt/marketclash-generalization/archives-r2-primary/`，校验后才清理主机冗余副本。
所有代码快照、比分和用量元数据继续留在主机；归档回执记录备份位置及校验值。

训练启动入口为 [run_shard.py](scripts/run_shard.py)。4 核机在原协调器结束已有任务的同时，
使用 [resume_queue.py](scripts/resume_queue.py) 填补空出的运行槽位；其作用是调度队列，合计仍以 6 条并行为上限。
16 核机的恢复服务同样使用该调度器，与未中断的旧任务合计仍以 12 条并行为上限。
模型密钥只存放在 16 核机，辅助节点经受限 SSH 转发调用。

2026-11-29 01:54 已修复两台协调器的后续故障并恢复 12+6 路；旧协调器均已退出，
2 核原有 1 路继续运行。恢复调度器将失败限制在对应任务内，继续处理其他等待任务；
失败轨迹需明确重置后才能从头重跑。新增五条重跑及验证记录见[队列故障与恢复](analysis/queue-incident-20261129.md)。

## 废弃尝试和重跑

旧的 [420 条实验队列](../2026-11-28-d41-budget-grid/README.md) 已停止，不进入本批正式样本。

本批以下三条轨迹曾因转发超时中断并尝试续跑；用户随后明确要求删除后从头重跑。
旧运行目录已经删除，当前正式任务重新从第 0 轮、相同初始代码和原定种子开始。
旧会话、代码及评分不进入新轨迹，也不增加正式重复次数。

| 任务 | 总轮数 R | 交互上限 T | 重复 |
|---|---:|---:|---:|
| `budget-D41-k4-r20-t20-rep00` | 20 | 20 | 1 |
| `budget-D41-k4-r10-t20-rep00` | 10 | 20 | 1 |
| `budget-D41-k4-r5-t25-rep00` | 5 | 25 | 1 |

保留[4 核重跑回执](analysis/fresh-restart-fourcore.json)、[2 核重跑回执](analysis/fresh-restart-twocore.json)
和[初始快照核验](analysis/fresh-restart-validation.json)。故障和删除记录保留作审计，废弃尝试费用单独统计。

## 最终分析

训练完成后，冻结程序的跨市场评分和统计表放入 `results/`，分析过程放入 `analysis/`，面向汇报的图表和文稿放入 `report/`。
17 市场留出评测尚未执行，不能把开发评分或运行进度当作最终泛化结果。
