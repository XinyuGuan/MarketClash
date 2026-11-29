# 2026-11-29：保存一致性与完成结果有效性审计

**结论：已完成轨迹中确有保存流程期间文件继续变化的证据；另发现 9 条“完成”轨迹的交易程序从未成功启动，其训练反馈无效。此前将 27 条完成标记解释为有效完成是不成立的。**

本次以洛杉矶时间 02:12 采集到的 27 条完成轨迹为固定清单。审计只读已有数据，不执行 agent 代码，
不删除或改写原始快照。后续复现使用独立测试容器，模型调用为 0。

## 检查范围与结果

| 检查 | 结果 |
|---|---:|
| 完成轨迹 | 27 |
| 完整工作区快照（含第 0 轮） | 1,788 |
| agent 开发会话 | 1,680 |
| 完整主机归档 SHA-256 | 20 / 20 一致 |
| 快照哈希、压缩完整性 | 1,788 / 1,788 通过 |
| Git 已提交树可解析 | 1,788 / 1,788 |
| trader.py 可解析且与已提交版本一致 | 1,788 / 1,788 |
| Git 已提交文件与快照内容不同 | 6 条轨迹、13 个 agent 阶段、14 个文件 |
| 实际启动/决策记录检查 | 447 轮 × 64 次模拟 |
| 确认权限故障导致训练反馈无效 | 9 条完成轨迹 |

语法检查不等于策略正确；Git 与快照一致也不能证明所有后台任务完成。
没有历史进程清单，不能凭本次审计给全部后台任务补出可靠的结束时间。

## 已确认的保存期间内容变化

保存流程先执行 `git add` / `git commit`，再创建工作区压缩包。
以下文件的 Git blob 与包内文件不同，且逐字节比较表明：13 个日志/分析输出文件发生追加，1 个笔记文件插入新内容。
这证明内容在 Git 收录之后、快照读取之前发生了变化；不能把 tar 成功解释为整个保存阶段无人写文件。

下表重复编号从 1 开始，p0–p3 沿用原始 agent 标识。

| 设置 | agent／轮次 | 文件 |
|---|---|---|
| R25-T35-rep01 | p1：10、11、16、22 | sweep11.out、sweep12.out、tune16.out、tune22b.out |
| R20-T30-rep01 | p1：16 | grid17.out |
| R20-T35-rep01 | p1：5、20；p2：11 | run2.log、sweep_mm3.log、sweep11.out |
| R25-T25-rep02 | p0：7、8、20 | run_bt2.log、run_bt2.out、bt_adapt.out、cmp.out |
| R25-T20-rep02 | p0：8 | README_agent.md |
| R05-T25-rep01 | p2：2 | mm_results_R1.txt |

例如 R25-T35-rep01 第 10 轮 p1 的 `analysis/sweep11.out`，Git 版本为 **732 字节**，
快照中为 **792 字节**，多了两行新计算结果。最后一次终端观察只看到前面的结果。

R25-T20-rep02 第 8 轮 p0 的笔记从 **10,261 字节**变成 **13,487 字节**。
写笔记的命令和随后检查笔记的命令都记录了 30 秒超时，但命令没有因此被证明已在容器内终止。
第 9 轮继承了该快照，并在会话中读取了新增笔记。该轨迹同时属于下述权限失效的 9 条。

13 个阶段中，12 个有下一轮；逐一核对 `previous_workspace_sha256`，下一轮均继承了这些实际保存的快照。
剩余一个位于轨迹最后一轮。受影响文件本身没有在对应 trader.py 中被引用；但是分析结果和笔记可影响后续开发，
因此不能由 trader.py 没有保存差异推出整条训练未受影响。此处不擅自删除这 6 条轨迹。

## “后台尚未完成”与“压缩包损坏”是不同检查

R15-T30-rep01 第 10 轮 p1，最后一次命令后台启动 `tools/evalall.py`，返回 `started`。
从最后一次模型回答到快照完成约 **0.91 秒**；快照中的 `tools/out_evalall.txt` 为 **0 字节**，
脚本正常完成时必然输出计算结果。第 3 轮 p3 的后台 `run_compare2.py` 也在没有等待完成的情况下保存了空输出。
现有记录能证明系统没有等待这些任务完成，不能还原当时每个进程的瞬时状态。

独立容器复现进一步证明：让后台程序先写半个 Python 文件、等待继续信号，
此时旧 tar 能以 **0** 退出、没有警告；“暂停容器再复制”也会完整复制这个尚未写完的文件。
发出继续信号后才得到完整、语法正确的文件。

因此，先前的暂停复制修复解决的是复制期间的变化，**没有保证后台程序已经完成工作**。
修复后的正式运行也不能据此得到“所有文件都写完”的保证。历史快照本次未发现 trader.py 语法截断，
但这不构成对任意后台写入的普遍保证。

## 独立发现：9 条完成轨迹实际没有进行 agent 交易

不是根据 agent 的抱怨直接判定，而是检查完整归档中的每轮 `private_metrics.json.gz`。
以下 9 条的所有轮次、所有 bot 均出现 `/bots/seatN/trader.py` 的启动 `PermissionError`，
`decisions=0`、`disabled=true`、PnL=0；共 48,384 个 bot-day 记录。它们不能作为有效训练结果。

| 设置 | 发生故障的评测轮数（含第 0 轮） |
|---|---:|
| R20-T40-rep01 | 21 |
| R25-T30-rep01 | 26 |
| R25-T40-rep01 | 26 |
| R10-T40-rep02 | 11 |
| R20-T25-rep02 | 21 |
| R10-T25-rep02 | 11 |
| R25-T20-rep02 | 26 |
| R20-T30-rep02 | 21 |
| R25-T30-rep02 | 26 |

原因是迁移到数据盘时，主机 `Scheduler.batch()` 创建的宿主 `bots` 目录为 `0700`，并挂载成容器 `/bots`。
引擎会将每个 seat 子目录交给相应的低权限用户，但这些用户仍无法穿过 root 独占的父目录。
初始化失败会使 bot 被禁用，但数值 `errors` 仍可为 0；只看零分、errors 或完成文件就会漏检。

使用同一冻结镜像、初始程序、市场和种子的 CPU 对照结果：

| 部署方式 | 每个 bot 决策数 | disabled |
|---|---:|---|
| 原始无 bind 方式 | 1,000 | false |
| 数据盘 bind，父目录 0700 | 0 | true |
| 数据盘 bind，父目录 0755 | 1,000 | false |

原始方式与修正权限后的完整评测记录相同。没有更改市场或 agent 策略。
本地已修正父目录权限，并增加第 0 轮必须真实执行的检查；零收益仍允许，零决策或禁用的固定初始程序不允许进入 LLM 开发。
相关测试 **22 passed**。这不代表受污染的旧训练已经修好：它们接收过错误反馈，必须从头重跑，不能只重测最终程序。

其余 18 条完成轨迹未发现上述启动权限故障；其中 5 条仍有前述保存期间文件变化的记录。

## 已采取的处置与当前边界

- **02:23:03 PST** 停止主机恢复队列。其 12 条在途轨迹已逐条确认第 0 轮同样存在权限故障。
- 39 个当时仍存活的实验容器已暂停保留现场；没有删除代码、旧归档或评分。
- 4 核、2 核的健康队列继续；不将主机的无效尝试继续当作正常训练。
- 本地进度增加有效性审计标记，9 条旧完成及 12 条在途尝试单列无效；原始执行状态仍保留。
- 没有恢复主机、没有启动新的付费重跑。本地权限修复已验证，但历史结果处置与后台任务截止规则不能由“打包成功”代替。

## 证据

- [审计汇总](snapshot-consistency-audit-summary-20261129.json)
- [逐阶段文件差异](snapshot-audit-differences-20261129.json)
- [Git／快照逐字差异与下一轮继承](snapshot-audit-difference-contents-20261129.json)
- [笔记写入与下一轮读取](snapshot-audit-notes-next-round-evidence.json)
- [未完成后台分析的文件证据](snapshot-audit-targeted-fourcore-evidence.json)
- [未写完文件仍可成功打包的独立复现](snapshot-incomplete-writer-probe-20261129.json)
- [主机每轮启动审计](completed-startup-audit-primary-20261129.json)
- [权限问题三组对照](permission-probe-20261129.json)
- [停止无效训练的现场保留回执](permission-incident-containment-20261129.json)
- [进度有效性标记](run-validity-20261129.json)

## 后续核查：CodeClash 上游已有的保护与本批新增流程

用户询问上游是否已有 8 MB 和等待写入完成的防护。对本地 Git 历史、公开上游源码、
已安装 mini-SWE-agent 2.4.2 及本批配置的核查结果如下；本节核查没有更改训练配置或恢复队列。

- **旧版有终端输出裁剪。** 迁移前提交 `87053b20b03c640846ba1f33c5a22fa1effcab77` 的
  `configs/mini/default.yaml`，`action_observation_template` 在输出达到 10,000 字符时保留头尾各 5,000 字符，
  并提示模型用更小范围读取。此配置已在 preflight 原样归档。它符合论文的旧版配置特征，
  但不能据此确定论文全部实验的精确提交号。
- **迁移后本批没有保留这项保护。** `d77984c` 的 v2 迁移删除了上述模板；本批使用的
  OpenRouter model 默认 `observation_template` 原样插入 `output.output`，本批没有覆盖它。
  离线将同一份 20,000 字符输出分别渲染：旧模板保留 10,000 字符并警告，新模板保留全部 20,000 字符。
  此检查没有调用 API。单次输出裁剪也不等于整个请求必然小于 8 MB。
- **这不是 mini-SWE-agent v2 取消裁剪功能。** [官方迁移说明](https://mini-swe-agent.com/latest/advanced/v2_migration/)
  要求将 `agent.action_observation_template` 改名并移动到 `model.observation_template`，因为 v2 由 model 层格式化观察。
  [v2.4.2 自带 mini.yaml](https://github.com/SWE-agent/mini-swe-agent/blob/v2.4.2/src/minisweagent/config/mini.yaml)
  仍保留头尾各 5,000 字符的裁剪；已安装版本的 mini.yaml 和 swebench.yaml 也都如此。
  CodeClash 及本批直接创建 model，没有自动加载该 CLI 配置，也没有迁入旧模板。
  通过 GitHub API 阅读了 [PR #109](https://github.com/CodeClash-ai/CodeClash/pull/109) 的正文、2 条会话评论和全部审查记录，
  没有找到针对取消输出裁剪的解释。代码显示该功能没有完整迁移；“迁移遗漏”是据此作出的判断，不能冒充作者陈述的动机。
- **已用干净上游独立复现。** 2026-11-29 通过 GitHub API 确认上游 main 为
  `f0694c64ecf6abfca2bc867bad2de9333fef5be8`；从该提交导出独立临时目录，导入该目录的原始 `ClashAgent`
  和 `resolve_includes`，没有导入 MarketClash 的修改。使用 mini-SWE-agent 2.4.2，读取上游的
  BattleSnake PvP Qwen 配置和 BattleSnake ladder Claude 配置，保留它们各自的实际 LiteLLM model 配置。
  通过 `ClashAgent.execute_actions()` 执行只输出字符的本地命令，检查 model 的
  `_prepare_messages_for_api()` 之后的消息，而不只检查原始日志或配置文本。
  两种配置均将 20,000 字符完整保留为 20,000；9 MiB 字符完整保留为 9,437,184。
  对照组只显式补入 mini-SWE-agent 自带的 `model.observation_template`，两种配置都把 20,000 缩为 10,000。
  六个检查全部通过；无 Docker、无 LLM/API 调用，模型构造和输出处理期间禁止网络连接。
  这里复现的是输出未裁剪进入待发送消息，不是一次真实的服务端 8 MB 拒绝响应。
  [脚本](../scripts/reproduce_upstream_output_truncation.py)及[原始结果](upstream-output-truncation-reproduction-20261129.json)已保存。
  检索公开 issue 的 `truncation`、`observation_template`、`context` 未找到同类报告；没有发布 issue。
- **8 MB 的现有补丁是出错后的处理。** 本地 `is_context_overflow()` 将服务端的
  `total text input size exceeds 8 mb` 识别为不可通过原样重试解决的错误，结束当轮模型交互并保存现状；
  这没有恢复旧版输出裁剪，也不是让模型在缩短上下文后继续开发。
- **上游等待 agent 调用，不保证容器后台任务完成。** 上游 `PvpTournament.run_edit_phase()`
  等待各个 `run_agent()` future；`run_agent()` 依次调用 `agent.run()` 与提交 hook。
  `Player.post_run_hook()` 提交 Git，`copy_between_containers()` 直接 `docker cp`，所核查路径没有后台进程收尾屏障。
  mini-SWE-agent 2.4.2 根据提交标记结束对话；Docker 命令的宿主超时处理也没有显式清理容器中的整棵子进程树。
- **本批完整工作区快照是新增实现。** 上游 PvP 复用 agent 容器并记录 Git，日志压缩不是本批的
  `workspace.tar.gz` 每轮保存／下一轮还原机制。该机制及数据盘挂载由本批的 `market_generalization/train.py`
  实现，因此打包一致性、后台生命周期和目录权限的正确性都需要我们负责验证。

参考：[旧配置及来源](../../2026-11-28-generalization-preflight/configs/codeclash-paper-compatible-mini.source.json)、
[上游 agent](https://github.com/CodeClash-ai/CodeClash/blob/main/codeclash/agents/minisweagent.py)、
[上游提交 hook](https://github.com/CodeClash-ai/CodeClash/blob/main/codeclash/agents/player.py)、
[上游复制工具](https://github.com/CodeClash-ai/CodeClash/blob/main/codeclash/utils/environment.py)、
[mini-SWE-agent 2.4.2 Docker 环境](https://github.com/SWE-agent/mini-swe-agent/blob/v2.4.2/src/minisweagent/environments/docker.py)。
