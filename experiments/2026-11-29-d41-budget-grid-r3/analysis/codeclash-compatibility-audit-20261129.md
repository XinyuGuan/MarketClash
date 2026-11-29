# CodeClash 改动与 R3 执行差异审计

日期：2026-11-29，America/Los_Angeles。任务：核对相对上游究竟改动了什么，以及当前 200 条轨迹实际走了什么流程。本次只读取正式实验、生成本地审计材料；没有改动训练源码、配置、服务，也没有启动重跑。

**结论：当前批次是复用 mini-SWE-agent / ClashAgent 的自定义训练运行器。差异远超过快照格式和并行调度，涉及本地测试能力、可见信息、跨轮状态、终端行为、无效提交处理和错误恢复。此前把它描述成“沿用原生 CodeClash 流程，只增加保存与并行”，不准确。**

## 核对依据

- 上游基线：本地已有 Git 对象 `f0694c64ecf6abfca2bc867bad2de9333fef5be8`。这是本次代码比较的明确基线，不把它等同于已确定的论文全部实验提交。
- 本地 HEAD：`aaafa2cb1af1b5c8f63692bfe16623f644c915bf`，另有未提交改动和未跟踪的新运行器。
- 比较包括已提交差异、工作区修改、新增但未跟踪的代码和配置，不能只看 `git diff HEAD`。
- 对三台服务器实际 `config.json`、初始压缩包、已保存模型对话与容器启动参数进行只读核查；三台各 42 个冻结源文件哈希全部吻合。本地对应文件也全部吻合。
- [文件清单](codeclash-compatibility-inventory.json)、[服务器核查记录](codeclash-compatibility-runtime.json)、[服务器只读检查脚本](inspect_runtime_compatibility.py)。

## 一、直接修改了哪些上游文件

相对上述上游版本，修改了 **9 个原有文件**，其中 **3 个是 Python 源文件**。另有 515 个已经纳入 Git 的新增文件，主要是 MarketClash 引擎、实验、文档、历史结果和测试；新增文件数量不能等同于改动了 515 个原有功能。

| 文件 | 改动 | 影响范围 |
|---|---|---|
| `codeclash/agents/minisweagent.py` | 增加上下文溢出识别、终止模型重试、把溢出转换成结束当前开发轮的消息 | **共享 agent 包装器，其他 arena 使用它也会受影响**。不是只改了独立实验模块 |
| `codeclash/utils/internet_control.py` | 增加 macOS / Colima 的 `colima ssh -- sudo nsenter` 执行路径 | 通用网络控制；Linux 原来的执行路径保持同样含义。R3 使用 Docker `--network none`，没有走这条动态断网路径 |
| `codeclash/arenas/__init__.py` | 导入并注册 `MarketClashArena` | 让原生 CodeClash 可以选择新 arena；没有替换已有 arena |
| `pyproject.toml` | 将冻结的历史参考程序加入格式化工具排除列表 | 不是依赖升级；相对该上游，`uv.lock` 完全相同，mini-SWE-agent 都是 2.4.2 |
| `.pre-commit-config.yaml` | 排除冻结参考程序、允许指定报告文件、保留历史 JSON 字节内容 | 仓库检查规则 |
| `.gitignore` | 忽略大归档、解压源码、原始实验材料与高频进度历史 | 仓库管理 |
| `README.md` | 项目介绍和运行/实验入口 | 文档 |
| `docs/README.md` | 会议笔记入口 | 文档 |
| `mkdocs.yml` | 增加 MarketClash 文档导航 | 文档 |

以下文件与上游逐字节相同：`tournaments/pvp.py`、`tournaments/ladder.py`、`tournaments/tournament.py`、`agents/player.py`、`arenas/arena.py`、`utils/environment.py`、`cli/app.py`、`analysis/matrix.py`、`configs/mini/default.yaml`、`uv.lock`。

**这些文件没改，不代表当前训练使用了它们的原生流程。R3 没有调用 `PvpTournament.run()`，也没有调用 `MarketClashArena.run_round()`；它从独立脚本进入 `Scheduler.run_job()`，自行编辑、保存、评测、生成反馈。**

新增但尚未纳入 Git 的运行器源文件共有 11 个，位于 `codeclash/experiments/market_generalization/`；另有两个专用 mini 配置。全部文件名已列在文件清单中。服务器已有冻结源码包，不能因此将本地 HEAD 或 GitHub 分支称为当前完整运行版本。

## 二、当前运行器改变了哪些实验条件

下表中“原生 MarketClash”指已有 `MarketClashArena` 经 CodeClash 的 PvP 流程运行；MarketClash 本身是用户要求添加的新环境，不是上游原有 arena。

| 编号 | 事项 | 原生流程 | 当前 R3 | 实际影响 |
|---|---|---|---|---|
| A1 | 调度和编辑入口 | `PvpTournament → Player.pre_run_hook → MiniSWEAgent.run → Player.post_run_hook` | `run_release → Scheduler.run_job → Scheduler.edit → ClashAgent.run` | 原生 Player 的提交、标签、对话复制、验证等钩子不会自动执行；必须逐项自行实现 |
| A2 | 开发容器生命周期 | 每个 agent 的开发容器跨轮复用 | 每轮新建、解压工作区、开发、压缩、删除 | `/workspace` 外的临时文件、缓存和环境修改不跨轮保留；额外引入压缩/还原开销和失败点 |
| A3 | 本地市场测试 | MarketClash 镜像把整个 runtime 放在 `/workspace`，包含 `run_market.py` 和引擎，agent 能运行自己的本地测试 | 初始工作区只有 `README.md`、`docs/rules.md`、`example_observation.json`、`market_params.json`、`trader.py`；没有引擎或测试服务 | **agent 不能直接在真实 MarketClash 模拟器中试验自己的修改**，只能分析此前反馈、用合成观察或自行写测试。隐藏未来评测种子并不要求移除模拟器 |
| A4 | 市场参数可见性 | agent 工作区写入该场市场的完整参数 | 只公开品种名称列表、兑换规则、持仓/订单限制、步数 | 不提供每个品种的背景交易者配置、行为参数、基本价值过程参数；任务从实现可查看转为更多依赖规则与反馈推断 |
| A5 | 上轮自身对话 | 原生 `MiniSWEAgent.run()` 将逐轮轨迹 JSON 复制到 agent 容器的 `/logs/edits/` | 完整对话留在主机；只挂载历史比赛反馈 | 下一轮不能直接重读完整旧对话，只能依赖代码、笔记及比赛日志。**两种流程每轮都新建模型会话**，差别是可主动读取的历史文件 |
| A6 | 比赛反馈 | 原生 PvP 把 arena 提供的整轮日志复制给每个 agent；原生 MarketClash 日志包含各 bot 状态、成交、过去种子、结算估值等 | `project_day/public_day` 白名单过滤：公开价格/成交、自身统计与成交、匿名比分；去除对手私有记录、过去日种子、估值曲线及结算价等直接字段 | 改变可用于诊断、回放、分析对手的证据；不是仅仅换日志存放位置。匿名比分仍包含对手分数，并非完全不提供对手反馈 |
| A7 | 终端后台任务 | mini 的普通终端执行没有统一回收全部后代的步骤；后台任务可能跨命令存在 | subreaper 等待所有后代，30 秒覆盖命令及后台子进程；超时结束后代 | 阻止保存时继续写入，但也限制原先可跨命令运行的长分析程序。该策略可独立于容器复用实现 |
| A8 | 写权限、计算资源 | 通用 arena 创建环境时没有 R3 这组统一限制 | 根文件系统只读，`/workspace` 可写，`/tmp` 256 MiB、`/root` 64 MiB 临时目录；每编辑/模拟容器 1 CPU、2 GiB、256 PID、无网络、禁止提权 | 改变可安装工具、临时存储、并行进程和运算空间。程序单次交易决策仍有独立的 0.5 秒限制；它不是 30 秒终端限制 |
| A9 | 命令输出 | 当前上游 2.x 配置缺少旧的截断模板；已核查的迁移前配置有 10,000 字符截断 | 用专用 `model.observation_template` 恢复头尾各 5,000 字符，并保留原始输出在主机 | 这是对迁移缺口的修复，但确实改变模型收到的文本；不能说与当前上游未修复配置完全相同 |
| A10 | 无效提交处理 | `CodeArena.run_round` 先调用 `MarketClashArena.validate_code`，检查文件、语法、导入、一次 `on_step`；无效者被排除。仅一个有效者时自动获胜，没有有效者时特殊平局 | 不调用这些检查，将四份提交直接交给引擎；生成程序失败由引擎记录、停用，再按账户收益计分。独立的基础设施访问探针不检查策略正确性 | **改变无效程序的参赛和计分语义。** 例如从未运行/交易的坏程序可能留下零收益，和正常但亏损的程序一起比较；不是原生的有效提交规则 |
| A11 | 评测身份和随机日 | 原生每轮打乱 agent 顺序，MarketClash 使用逐日种子序列 | 32 个独立新种子，每个种子两套身份绑定，四个程序在 32 天中平衡座位，再按日配对平均 | 自定义采样与公平性设计；64 次模拟对应 32 个随机日样本，不是 64 个独立样本。按原始日收益平均，不走原生摘要中两位小数的均值舍入 |
| A12 | Git 和提交材料 | 每轮提交、打轮次标签，保存 diff/修改文件；Git 提交排除二进制文件 | 没变化时不提交；通用 `Round update` 提交；不创建原生轮次标签，完整工作区含 Git、二进制/被忽略文件都进压缩包 | 历史材料更完整，但保存接口/版本索引不同；没有必要为此销毁容器 |
| A13 | 异常与重试 | 共享 wrapper 默认将请求尝试上限设为 90；原生 PvP 的 agent 异常会向上抛出 | 总共最多 2 次请求尝试；HTTP 200 内嵌错误也被识别；本节点任一轨迹异常后停止派发，其他在途轨迹可完成；不自动恢复中断轨迹 | 更敏感地把短暂服务错误转成整条轨迹失败，并停止该节点后续派发；本次已实际发生，见后文 |
| A14 | $1 费用限额的记账 | 原生通过成功返回的模型消息更新 agent.cost；格式解析报错的调用可能未进入该累加 | 包装 `_query/query`，累计 API 返回的 usage.cost，包括格式解析失败的请求，再用于同一个 $1 检查 | 费用统计更完整，也可能改变达到费用限额的时点。没有增加总 token/总费用停止线；单次调用仍可能跨过软限额 |
| A15 | 阶段并行和容器存活期 | 原生一轮通过线程池并行启动所有 agent；开发容器设置 10h 存活期 | 主机/4核/2核最多 24/3/1 个编辑或模拟容器共享槽，轨迹并行上限 12/6/1；容器存活期 infinity、每轮结束主动删除 | **轨迹并发不等于同时有 48/24/4 个 coding agents 在工作**。4 核每轮第四个 agent 可能等待，2 核实际逐个编辑；影响吞吐和时序。它们仍使用同一轮旧反馈，全部编辑完成才比赛 |

证据入口（相对仓库根目录）：

- 原生路径：`codeclash/tournaments/pvp.py:94,129,168`；`codeclash/agents/player.py:145,244`；`codeclash/agents/minisweagent.py:102,135`。
- 当前路径：`codeclash/experiments/market_generalization/train.py:207,246,274,372,452,493,525,595,623,698`。
- 模拟器原本可见：`codeclash/arenas/marketclash/MarketClash.Dockerfile`；`marketclash.py:157`；`images.py:13`。
- 反馈、采样：`codeclash/experiments/market_generalization/protocol.py:18,48,70,92,96`。
- 提交验证：`codeclash/arenas/arena.py:259`；`codeclash/arenas/marketclash/marketclash.py:183`；当前 `evaluate_batch.py:46` 和 `train.py:37`。
- 终端与调度：`command_supervisor.py`、`supervised_environment.py`；`experiments/2026-11-29-d41-budget-grid-r3/scripts/run_release.py`、`deploy_release.py`。

## 三、确认存在的提示词与环境不一致

不是只凭模板推断：从三台服务器各读取了一份已完成阶段的实际模型轨迹，均同时包含以下说法。

| 实际提示词内容 | 实际提供的环境 |
|---|---|
| 旧 agent 运行记录位于 `/logs/edits/` | 当前只挂载 `/logs/rounds/` 的比赛反馈，完整对话在主机 |
| 可以查看游戏逻辑 | 当前工作区没有 MarketClash 引擎，自定义任务描述又明确说没有 engine source |
| 命令缺失时可以安装 | 当前没有外网、系统根目录只读；并非原生完整 Linux 环境中的一般安装权限。工作区内放依赖仍可行，但需要已有可用文件 |
| 可以测试此前版本的程序 | 可以编写合成测试和读取自身 Git 历史，但没有现成市场模拟器进行原生市场回放 |

这些矛盾来自沿用了上游 `configs/mini/default.yaml` 的文字，却改变了对应能力；不能因为模板文件本身没改就称为完整保留原生开发条件。真实模型轨迹中的布尔核查结果在运行核查 JSON 的 `example_actual_prompt`。

## 四、共享改动的特殊影响

`codeclash/agents/minisweagent.py` 是真正会影响其他 CodeClash arena 的共享逻辑改动：

1. 上下文溢出立即中止重试；不继续尝试注定过大的请求。
2. 把这个异常转成 `LimitsExceeded` 控制流，但退出状态文本为 `ContextWindowExceeded`。
3. 普通 `MiniSWEAgent.run()` 路径可据此结束本轮、保留代码，继续后续流程。
4. **R3 又检查退出状态，只接收 Submitted、LimitsExceeded、RepeatedFormatError，因此 ContextWindowExceeded 在 R3 会使轨迹失败。** 两条路径在同一个共享修改之上仍然采用了不同的处理。

上游 mini 2.x 自带的连续 3 次格式错误退出机制并不是本次新增；R3 接受该退出状态。网络禁用也不是全新要求：上游开发时已有断网逻辑，R3 改成整个编辑容器固定 `--network none`。

## 五、用户明确选择的研究因素与继承项

不能将用户要求的研究扩展混同于擅自改动运行器：

- 用户明确选择了 DeepSeek V4.1、4 人组、五资产市场、R={5,10,15,20,25}、T={20,25,30,35,40}、每格 8 次、三台服务器，并接受 mini-SWE-agent 2.x。
- 使用 2.x 不是本次改了上游依赖：当前上游锁文件已经是 2.4.2，本地锁文件与它相同。
- 每人每轮 $1 沿用用户确认的论文费用限额；T 是最多模型调用次数，不是必须调用到上限，不是最多 shell 命令条数。一次模型返回可能含多条工具调用。
- 第 0 轮只评测；以后每轮重新开始模型会话，继续使用已有代码/笔记；当轮所有人编辑完后才比赛。
- 无“分数提高才接受代码”的筛选；程序退步也保留。旧合作/竞争实验的 candidate acceptance 逻辑没有用于 R3。
- 不提供对手源码符合非透明 PvP 模式；CodeClash 的 `transparent` 是可选设置，并非所有原生实验都能看到对手代码。
- S5 参数、成交与结算规则、四程序同场、32 天×两种绑定等是当前市场实验的具体协议，不能冒充跨所有 CodeClash arena 通用的默认值。模拟器仍是 MarketClash 原引擎；本次讨论的主要差异在开发和评测编排层。

原来 `docs/plans/codeclash-standard-settings-audit-2026-11-28.md` 所说“复用现有运行器”“没有实现新的执行器”“允许日志”等，不能作为当前 R3 已完整对齐原生流程的证明。那份文件记录的是当时计划，此后的自定义实现必须单独列明。

## 六、已经观察到的运行后果

服务器在 2026-11-29 06:12–06:17 PST 的相关日志记录 DeepInfra 502/503 错误。R3 的两次尝试和停止派发策略被触发：

- 主机协调器已退出；该节点不再启动等待中的任务。
- 2 核协调器已退出。
- 4 核已停止接收新任务，仍在完成已启动任务。

08:14:13 PST 采集的 200 条状态为：**5 条完成、17 条错误、2 条仍运行、176 条未启动**。精确采集时间和逐条状态见[进度 JSON](../progress/latest.json)及[任务表](../progress/runs.md)。这不是 200 条已经跑完，也不能将“已完成的 agent 阶段数”当成完成轨迹数。这里没有自动删除、重跑或把错误轨迹改成成功。

来源是实际 `queue-halted.json`、systemd/Docker 状态与各阶段记录；不是将一条网络报错推断成全体失败。重试策略的变化确实影响整批能否持续推进，不能仅称为无关实验的部署细节。

## 七、审计判断

最需要正面说明的偏离是：**移除真实市场的本地测试能力、缩减历史/参数/反馈访问、改变终端后台执行条件、绕过原生有效提交处理。** 这些会改变 agent 的开发机会。原生流程完全可以保留，并独立添加完整快照、队列和服务器分配；没有必要为保存和并行把上述能力一起替换。

当前只确认了实际差异、文件来源和已有运行后果，没有做原生/自定义运行器的训练效果对照。此前的 35 项测试、192 次工程模拟验证了这套实现能运行并拦截指定故障，**没有验证它与原生 CodeClash 在研究条件上等价**。

本报告不将所有新增代码都判为错误：MarketClash 新环境、用户指定的实验因素、输出截断修复、权限探针和记录校验各有明确用途。问题是把这些内容连同未充分说明的开发条件改动，一起描述成“原生流程加工程支持”。后续任何修订都应以本清单为依据逐项决定，不能继续用“改了很少几个文件”替代行为核对。
