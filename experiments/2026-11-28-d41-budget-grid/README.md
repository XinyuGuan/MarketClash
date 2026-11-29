# DeepSeek V4.1 原生开发预算网格

**2026-11-28 14:08 PST：用户明确要求停止。训练、校准和自动接续服务均已停止，运行中的实验容器为 0；保留已写入磁盘的代码、结果与日志。下文的运行状态和时间估计为停止前记录。**

2026-11-28 在 `do-cloud`（168.144.61.52，16 vCPU / 64 GB）启动。运行不依赖本机在线。


最新核验：三轮工程试跑于 14:02:17 PST 完成，耗时 28 分 31 秒，358 次模型调用，0 次 HTTP 错误，API 返回费用 $0.4506590032。正式队列于 14:02:38 PST 自动启动，两条轨迹并行；当前状态见 progress.json。训练机剩余约 14 GB，按实测完整日志超过 50 GB，长期归档容量尚待配置。

## 当前运行与自动接续

- 原生工程试跑：4 个独立 D41 agent，S5 市场，3 轮，30 turns / $1 每人每轮；16 个开发种子、每种子两套身份。13:33:46 PST 开始 round 0，13:34:04 开始真实模型编辑。这个试跑独立归档，不计入正式样本。
- 固定策略校准：200 个种子、两套身份；基础组合及两个预先写定的做市修改。检查 16/32/64/200 日的配对误差，不调用模型、不使用 LLM 收益选择设置。
- 正式队列：35 条件 × 12 次＝420 条完整四-agent轨迹。试跑与校准完成后自动接续；两条轨迹同时开发，最多 8 个模型请求、8 个模拟工作进程。工程失败会留下具体错误和现有材料，不自动重跑已经发出的模型编辑。

当前状态以 [progress.json](analysis/progress.json) 的时间戳为准。正式队列在试跑／校准结束前处于等待状态，不能计作已完成正式训练。

## 正式设置

| 项目 | 冻结值 |
|---|---|
| 基础模型 | `deepseek/deepseek-v4.1-flash` |
| 路由 | OpenRouter，`deepinfra/fp8`，禁止回退，要求支持指定参数 |
| 推理 | `effort=low`；接口预检已返回 DeepInfra 响应及推理用量 |
| 框架 | mini-SWE-agent 2.4.2，当前 CodeClash `ClashAgent` 与原生 bash 工具 |
| 人数／市场 | 4 个独立会话与工作区；S5：A/B + C1/C2/C3；105 个背景交易者 |
| 轮数 R | 5、10、15、20、25；另有不调用模型的 round 0 |
| 每人每轮 turns T | 15、20、25、30、35、40、45 |
| 重复 | 每个 R×T 独立运行 12 次；不以长轨迹的前缀代替短轨迹 |
| 费用规则 | 每人每轮保留原有 `$1 cost_limit`，无新增累计费用／token 停止线 |
| 开发日 | 正式每轮 32 个新种子 × 两套身份，每天 1,000 步 |
| 库存估值 | 收盘基本价值；策略不能读取隐藏价值 |
| 随机性 | `keyed_v1`；正式开发日登记去重，排除试跑与校准种子 |
| 重试 | 最多一次服务／网络重试；格式反馈使用同一 T 预算 |

没有添加统一的 `max_tokens=8000`、输入截断阈值或 `temperature=0.7`。
所有轮次保存完整工作区；比赛读取冻结包内的代码与依赖。
每轮新对话，保留自己的代码、笔记以及允许的历史反馈。
4 人统一完成编辑再比赛；得分下降的提交仍保留。

开发日数按已登记的 32 天反馈预算启动。校准在正式模型调用前生成
`data/development-precision.json`：若固定探针不支持 $5 的误差尺度，明确冻结实测的较粗尺度，
不称为 $5 精度达标。最终留出评分的精度另行校准，增加评分日数不需要重新生成训练代码。

本次启动的是训练队列；17 市场的大规模留出评分另行运行，不会在开发时向模型反馈。
完整任务列表见 [grid-queue.json](configs/grid-queue.json)，发送范围见 [outbound-preview.json](configs/outbound-preview.json)。

## 首轮实际记录

工程试跑 round 1 于 13:41:53 PST 完成，并自动开始 round 2。

| 项目 | 数值 |
|---|---:|
| 4 人并发编辑，直到最后一人结束 | 445.5 秒 |
| 当轮 32 个模拟日 | 22.8 秒 |
| 编辑开始至比赛结束 | 468.5 秒，约 7 分 49 秒 |
| 模型调用 | 118；无 HTTP 错误 |
| API 返回费用之和 | $0.1927361744 |
| 输入 token（含缓存） | 9,252,342 |
| 输出 token（已含推理） | 265,392 |
| 结束方式 | 1 人主动提交，3 人到达 30-turn 限制；均未触及 $1 |

这是速度与流程记录，不是泛化实验的最终结果。首轮表现已写回各自日志目录，四个 agent 均已进入下一轮。

用首轮速度外推，标准 R=15/T=30 的一条四人轨迹约 2 小时；420 条网格采用两组并行约两到三周。
这个估计只涵盖训练。不同 T、后续轮的响应长度及主动提交次数都会影响实测总时间。
以首轮费用线性外推约 $1,200；实际用量和缓存费用逐请求记录，最终以返回账单数据汇总。

## 权限、验证与实现

新调度器位于 `codeclash/experiments/market_generalization/`，没有修改原 PvP、market_social 或市场引擎。
编辑器镜像中没有引擎、参考策略、其他代码库或仓库历史；只有公开规则、初始空策略与合成观察样例。
编辑容器网络为 `none`，无 API 密钥，无特权模式，反馈为只读挂载。
正式编辑器的挂载源路径使用随机名称，避免 `/proc/self/mountinfo` 暴露条件／模型标识。
市场执行在另一个可信镜像内；交易程序按独立 UID 运行，种子目录和其他 bot 目录不可读。

反馈按白名单提供公开价格／成交、自身执行统计和匿名得分；去除种子、隐藏估值、
隐藏估值计算出的盘中 equity curve／drawdown、其他账户和内部审计数据。

验证记录：原多资产测试加最初的 5 项调度器检查共 58 项通过；随后补充断点重复计费保护、
全网格种子登记测试，新模块共 7 项通过。服务器原生首轮也已验证实际模型编辑、冻结代码比赛和跨轮反馈。
单次源码编译／单元测试不替代实测，原生试跑单独保存。

## 运行命令与查看进度

服务器根目录：`/opt/marketclash-generalization/`。

```bash
# 本机：拉取含正在进行的请求用量的进度快照
.venv/bin/python experiments/2026-11-28-d41-budget-grid/scripts/progress.py

# 服务器：查看三个后台服务
systemctl status marketclash-d41-timing
systemctl status marketclash-d41-calibration
systemctl status marketclash-d41-grid

# 服务器：查看自动接续状态
cat /opt/marketclash-generalization/launch-status.json
tail -n 20 /opt/marketclash-generalization/marketclash-d41-grid.log
```

实际启动入口：

```bash
# 3 轮原生工程试跑（配置预先冻结到 timing-pilot/config.json）
python -m codeclash.experiments.market_generalization.train run \
  --root /opt/marketclash-generalization/timing-pilot \
  --workers 1 --sim-workers 8 --model-concurrency 4

# 固定参考程序校准，无模型调用
python -m codeclash.experiments.market_generalization.calibrate \
  --source /opt/marketclash-generalization/timing-pilot \
  --root /opt/marketclash-generalization/calibration --days 200 --workers 4

# 等工程试跑／校准结束后，初始化并运行 420 条队列
python -m codeclash.experiments.market_generalization.launch_queue \
  --base /opt/marketclash-generalization
```

`scripts/deploy.py` 保存了部署与 systemd 服务创建方式。密钥在服务器单独的 root-only 环境文件中，
不放入以上配置、源码归档、模型提示或日志。三个服务在 SSH 断开后继续运行。

服务器材料分为 `timing-pilot/`、`calibration/`、`data/`；每条轨迹逐轮保存
`workspace.tar.gz`、原生会话、逐请求 usage、身份绑定和私有逐日指标、投影反馈、阶段完成记录。
有完成记录的编辑会被复用；有开始记录却没有完成记录的编辑不会自动再次付费调用。
