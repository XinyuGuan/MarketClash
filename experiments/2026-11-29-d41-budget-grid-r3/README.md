# D41 预算网格：R3 全新执行

**当前状态：已停止，保存为修改前检查点。** 2026-11-29 08:24 PST 按用户要求停止三台训练服务与模型代理，核查时运行中的实验容器为 0；现有材料保留，不自动重启。此前的工程检查不证明与原生 CodeClash 开发条件等价，已确认的差异见[兼容性审计](analysis/codeclash-compatibility-audit-20261129.md)，停机证据见[操作记录](analysis/operator-stop-20261129.json)。下文保留当时的配置、启动方式和检查记录。

2026-11-29，用户明确同意将 200 条轨迹从头重跑。R2 全部退出本批正式分析，保留为工程记录；不续接旧会话，不复用旧训练程序。

[当前进度](progress/README.md) · [200 条任务](progress/runs.md) · [冻结清单](configs/release-manifest.json) · [所有实验](../README.md)

## 实验设置

| 项目 | 冻结配置 |
|---|---|
| 条件与重复 | R={5,10,15,20,25} × T={20,25,30,35,40} × 8 次，共 200 条 |
| 每条轨迹 | 4 个独立 coding agents，终端式开发；每轮所有人完成后统一比赛 |
| 模型 | `deepseek/deepseek-v4.1-flash`，OpenRouter 固定 `deepinfra/fp8`，禁止回退，reasoning=low |
| 原有限制 | 每人每轮 `$1`；T 为最大模型交互次数，允许提前提交；不增加 token 或累计费用阈值 |
| 框架 | mini-SWE-agent 2.4.2，三台机器使用同一个协调器镜像 |
| 市场 | S5：A/B 1:1 兑换，C1/C2/C3 独立，共 105 个背景交易者 |
| 每轮评分 | 32 个新随机日，每日两套身份安排，64 次模拟；每次 1,000 步 |
| 训练量 | 3,000 个四人开发轮次，12,000 个 agent 开发阶段；另有 200 个第 0 轮 |
| 种子 | 102,400 个不重复开发日种子；排除 317,801 个历史/工程测试种子 |
| 程序保存 | 12,000 份训练后工作区快照，加 800 份初始工作区；同时保留对话、命令、费用和比分 |
| 结果处理 | 负收益、策略退步、程序自身错误均保留；基础设施失败不作为正常零分结果 |

[design.json](configs/design.json) 固定全部条件；[cluster.json](configs/cluster.json) 固定各节点互斥分配。

## 三机执行

| 节点 | CPU / 内存 | 轨迹数 | 扩大后并行轨迹 | 同时运行容器上限 |
|---|---|---:|---:|---:|
| primary，168.144.61.52 | 16 核 / 64 GB | 148 | 12 | 24 |
| fourcore，159.223.134.84 | 4 核 / 16 GB | 34 | 6 | 3 |
| twocore，159.89.236.54 | 2 核 / 2 GB | 18 | 1 | 1 |

按轮数×交互上限的计划工作量、16:4:2 CPU 容量进行任务分配。容器槽控制同时存在的编辑/模拟进程，尤其避免 2 GB 机器同时启动四个编辑容器；等待容器槽不消耗模型交互预算。

每台机器先运行第一条正式轨迹。四个 agent 的第 1 轮均保存成功，且 64 次评分全部完成后，队列才自动扩大并发。该条仍属于正式 200 条，不是额外的模型试跑。

## 已通过的放行检查

- 本地针对上下文、传输、保存、队列、种子与网格的 **35 项测试通过**。
- 三台真实 Docker 环境均通过：普通后台写入、双重 fork、忽略 SIGTERM 的超时任务、9 MB 输出、未登记后台进程阻断保存、低权限账户访问隔离。
- 将 `/bots` 故意设为旧错误的 `0700`：评分前明确报错，没有结果文件；改回 `0755` 后四个程序都执行。
- 主机完整经过第 0 轮、两轮开发与评分：**192 次模拟、8 个 agent 阶段**。实际运行 mini-SWE-agent、编辑容器、Git、保存/还原和交易引擎；仅 API 返回由确定性夹具替代，没有付费调用。四个程序均执行并成交，第二轮正确继承第一轮文件，快照校验通过。
- 三台机器的 runner、editor、coordinator 镜像 ID 一致，初始工作区 SHA-256 一致，启动时验证冻结源码哈希。

**首条正式轨迹也已通过放行（2026-11-29 04:02 PST）：** 四个真实模型会话各完成 25 次交互，四份 `trader.py` 均已保存并通过 SHA-256 核对。64 次比赛中，四个程序每次都执行满 1,000 步、没有被停用且实际成交；主机已经自动扩大为 12 条并行。[真实启动审计](analysis/live-start-audit.json) · [首轮执行结果](analysis/first-formal-round.json)。两个辅助节点仍分别等待各自首轮放行。

原始证据：[主机完整流程](analysis/gate-primary-third.json)、[4 核故障检查](analysis/gate-fourcore-release.json)、[2 核故障检查](analysis/gate-twocore-release.json)。检查程序是 [release_gate.py](scripts/release_gate.py)。前两次工程验证分别暴露了协调器没有 Git、测试夹具费用为零会被严格费用检查拒绝；前者已改为用冻结编辑器创建初始 Git，后者修正夹具。这些尝试没有调用 API，也不是训练样本；原日志保留。

## 本次明确修复的运行规则

1. **模型输出截断。** 通过 mini 2.x 的 `model.observation_template` 恢复终端观测 10,000 字符上限，保留头尾各 5,000 字符；原始输出另存到主机压缩日志。每轮仍使用原费用/交互上限。
2. **命令子进程必须结束。** Linux subreaper 等待包括双重 fork 的后代。原 30 秒终端超时覆盖整条命令及其后代；超时会杀死后代并明确告知模型检查部分文件。超时后留下的部分程序属于模型应处理的工作状态，不能把它误称为“代码一定已经写完”。提交前再次检查容器没有其他活进程，随后暂停、复制并读取完整 gzip 校验尾部。
3. **受信任代码只读。** 编辑器根文件系统只读，工作区及临时目录可写；引擎、对手代码、种子、真实 API 密钥不进入编辑器。监督程序不能被普通工作区写操作替换。
4. **每批评分实际测权限。** 在交易程序使用的 UID 下读取自身目录的随机探针，验证其他玩家、引擎、输入和输出目录不可读。检查完整的天数、身份对应和有限数值；第 0 轮确认全部程序执行满 1,000 步。
5. **失败不默默继续铺开。** API 错误、保存失败、监督/权限错误等未处理异常使该轨迹失败，并停止本节点接收新轨迹；不自动续跑或重复付费调用。已运行的其他独立轨迹可完成。
6. **磁盘提前预警。** 每 60 秒记录磁盘容量及近期增长速度。主机/4 核剩余低于 45 GiB、2 核低于 8 GiB，或系统盘低于 4 GiB 时停止接收新轨迹；每个新阶段还有 30/30/6 GiB 的第二层检查。主机日志及临时文件在 500 GB 数据盘。未启用 R3 自动删除或归档；目前容量预留充分，监控会在继续写入前阻断空间不足。

这些规则在 R3 开始前统一冻结。R2 的输出截断和进程生命周期不同，因此整个旧批次单独归档，不与 R3 合并。新批次不会为了提高分数筛掉失败策略。

## 路径、密钥与恢复原则

- 冻结源码：三台的 `/opt/marketclash-generalization/releases/r3-20261129/source`；`FROZEN` 文件禁止部署脚本再次覆盖。
- 主机完整数据：`/data/marketclash-generalization/grid-r3-primary`；全体配置/种子与源码包：同级 `grid-r3-all`。
- 辅助机数据：`/opt/marketclash-generalization/grid-r3-fourcore`、`grid-r3-twocore`。
- API 密钥仍只在主机原有 root 可读环境文件。模型代理固定为 `marketclash-r3-relay`；辅助机继续使用已授权的 SSH 隧道，授权到期日为 2026-12-02。
- 没有设置开机自启或失败后自动重启。出现中断时保留现场，不能把不完整轨迹标成完成或自动续接。
- 旧容器现场保留收据：[primary](analysis/retired-primary.json)、[fourcore](analysis/retired-fourcore.json)、[twocore](analysis/retired-twocore.json)。旧目录及已有归档均保留。

## 命令

以下记录实际执行方式；已冻结初始化与启动不能重复执行。

```bash
.venv/bin/python -m pytest tests/test_context_overflow.py tests/experiments/test_generalization_infrastructure.py tests/experiments/test_market_generalization.py tests/experiments/test_generalization_resume.py tests/experiments/test_generalization_release.py -q

.venv/bin/python experiments/2026-11-29-d41-budget-grid-r3/scripts/deploy_release.py gate --host primary --attempt third --days 32
.venv/bin/python experiments/2026-11-29-d41-budget-grid-r3/scripts/deploy_release.py gate --host fourcore --attempt release
.venv/bin/python experiments/2026-11-29-d41-budget-grid-r3/scripts/deploy_release.py gate --host twocore --attempt release

.venv/bin/python experiments/2026-11-29-d41-budget-grid-r3/scripts/launch_release.py initialize
.venv/bin/python experiments/2026-11-29-d41-budget-grid-r3/scripts/launch_release.py start

# 可重复执行：更新本地进度表
.venv/bin/python experiments/2026-11-29-d41-budget-grid-r3/scripts/refresh_progress.py
```

正式训练入口为 `run_release.py --root <节点目录> --workers <12/6/1> --sim-workers <8/2/1>`。系统服务 `marketclash-r3-{primary,fourcore,twocore}` 管理各自队列，`marketclash-r3-monitor-*` 每分钟记录状态。最终迁移评测、曲线和统计结果尚未生成。
