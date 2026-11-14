# MarketClash 合作与相对竞争实验

独立入口比较 cooperative 与 relative 两组，采用逐次提交、严格改善才接受的流程。默认 6 个配对区组、每次开发 5 轮，最终分别报告组合表现 G 和单体表现 I。预算、消息机会和候选数量在两组相同。自利组、同时更新和机制分解不在当前实现范围。

代码依赖现有市场引擎，原 PvP、Player、共享 MiniSWEAgent、主实验配置和镜像标签均保留。引擎默认使用 `legacy` 随机方式；本实验显式启用 `keyed_v1`、整数账本审计及日期列表。新随机模式的结果应与历史成绩分开报告。

## 安装与工程验证

在仓库根目录执行，使用 Python 3.11 及仓库锁定依赖：

```sh
uv sync --extra dev
.venv/bin/python -m codeclash.experiments.market_social build-images
.venv/bin/python -m codeclash.experiments.market_social smoke --out logs/market-social-smoke
```

Docker 服务需要已经启动。`build-images` 仅发送引擎和实验资源的构建上下文，生成独立的 `codeclash/market-social-editor:v1` 与 `codeclash/market-social-runner:v1`。冻结时记录不可变 image ID，并核对 runner 中的引擎文件。macOS / Colima 用户应把输出放在共享目录，例如仓库内的 `logs/`。

可信评测在 Docker 内部卷中执行。输入在启动前复制进去，策略退出后才取回可信输出，随后删除容器和卷。这样种子、参考程序和日志的 UID 权限由 Linux 文件系统执行，避免宿主共享目录的权限语义差异。编辑 agent 仅挂载自身工作目录、自己的笔记、只读的对方已接受代码及公开规则。

`smoke` 使用固定程序和无操作编辑器，贯穿两组开发与 G/I 评测，消耗零 LLM 调用。`smoke --local` 可以只在本机运行这些固定工程程序。真实模型生成的程序始终经 Docker 执行。工程输出标记为 `engineering`，不作为研究结果。

## 模型试跑和正式运行

复制 `configs/experiments/market_social.yaml`，填写 `model.name` 的固定版本标识、所用 provider 路由及推理设置。当前适配器支持 OpenRouter chat 接口，密钥由 `OPENROUTER_API_KEY` 提供，不能写入配置或提交到仓库。

先用小配置，例如 1 个区组、1 轮、4 个开发日，检查模型能否正常修改代码、usage 字段是否正确以及预算是否适合任务：

```sh
.venv/bin/python -m codeclash.experiments.market_social freeze --pilot --config /path/to/pilot.yaml --out logs/market-social-pilot
.venv/bin/python -m codeclash.experiments.market_social develop --out logs/market-social-pilot
.venv/bin/python -m codeclash.experiments.market_social evaluate --out logs/market-social-pilot
```

工程、试跑、正式开发与最终测试使用分开的种子域，并检查注册表内的实际集合。试跑的开发和评测均使用试跑日，不使用正式测试日。按资源与执行诊断统一确定设置后，用正式配置重新 `freeze`，省略 `--pilot`，并选择新的输出目录。冻结包含模型设置、依赖版本、完整源码哈希、参考程序、日程、角色顺序与镜像 ID。

`develop` 会完成区组内两组的独立运行，按预定顺序交错条件。全部开发结束后生成 `final_submissions.json`。`evaluate` 只评测最后接受的程序；不根据测试表现选轮次。正式默认每次开发运行的最终评测为 G 的 192 个三方市场日、I 的 384 个双方市场日。区间在完整开发区组层面计算，不能用更多模拟日代替更多开发重复。

配置 `workers` 可设置并行数，默认 `1`，冻结后保持不变。开发阶段并行独立配对区组，区组内的条件顺序、每轮 A/B 更新顺序均不变；最终评测并行独立运行。每个运行仍有自己的消息、笔记、预算、日志和编辑容器。共享内容快照采用原子发布，验证和市场缓存按键加锁，相同任务只计算一次。分析输出按固定区组顺序汇总，与任务完成先后无关。

每个市场容器仍限制为 1 CPU、2 GiB；每个编辑容器为 1 CPU、1 GiB。并发数须结合 Docker 虚拟机的实际 CPU、内存决定，不能仅看宿主核数。提高并发前，用固定程序核对串并行的逐日结果和错误/超时计数；不改变策略超时阈值来掩盖机器负载。

## 预算和恢复

每 agent 每轮的消息和编辑共享同一本预算账本。每次实际 HTTP 请求在发送前持久化预留，显式重试也消耗调用额度。输入预留采用 UTF-8 字节数加保守消息开销，返回后按服务端 `prompt_tokens` 和 `completion_tokens` 结算；缓存输入和 reasoning 细分不重复相加。真实模型试跑仍需核对这些字段与所选模型的对应关系。缺失 usage 或超过预留边界会停止运行，不能把这样的运行当作已验证的严格 token 控制。

超时等未知用量请求保留全部预留，并在结果中标记不确定用量；已知响应在恢复时先结算。记录请求和响应时不保存认证请求头。每轮不转移剩余额度。shell 记录预留扣减与实际 wall time，后者包含 Docker 控制和清理开销。编辑容器在模型等待期间暂停，命令超时会终止容器及其子进程。

编辑响应可以在唯一的 JSON 动作前后包含说明文字或代码围栏。解析器读取完整 JSON 对象，命令字符串内的花括号不会变成额外动作；多个动作、有歧义的提交、损坏的 JSON 仍记为格式错误。修改解析器后应重新冻结后续运行，保留旧版本的试跑记录。

重新执行同一目录的 `develop` 会使用阶段日志恢复：已经保存的候选不会重新生成。若编辑阶段中断，归档当时保留下来的工作目录，停止遗留编辑容器，结束这次机会；消息有已保存响应则恢复，否则记为空。拒绝仅恢复接受的程序，保留私有笔记和失败记录。可信模拟器失败时保留中断目录，重跑同一评测，不改变候选。

源码、依赖或 manifest 改变后不能继续同一冻结实验；需要新目录重新冻结。`development.json`、逐轮决策、预算账本、原始模拟日志、完整代码快照和最终评测均可追溯。`analysis.json` 包含各运行 G/I、失败数、实际用量、缓存信息及配对区组差值。

## 测试

```sh
.venv/bin/python -m pytest -q tests/experiments
MARKET_SOCIAL_DOCKER_TEST=1 .venv/bin/python -m pytest -q tests/experiments/test_market_social_docker.py
.venv/bin/python -m pytest -q tests/arenas/test_marketclash*.py tests/test_context_overflow.py
```

普通测试覆盖整数验收、预算与重试、恢复、完整文件快照、缓存身份、种子隔离、G/I 阵容及区组统计。`fixtures/market_legacy.json` 保存修改前 3 个种子、2 种阵容的完整结果哈希，用于核对旧路径的成交与收益轨迹。Docker 测试使用模拟 HTTP 响应运行真实 mini-SWE 编辑循环，并检查只读挂载、断网、资源上限和超时清理；另用策略程序主动读取种子、其他策略及往日日志、尝试写入可信输出，核对内部卷的 UID 隔离；不调用付费模型。
