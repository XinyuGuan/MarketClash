# MarketClash 合作与竞争实验方案

版本 0.1，2026 年 11 月 13 日。本文规定研究问题、实验流程、评测和代码修改范围。数值配置是供实现与小规模试跑使用的初始方案，正式实验前统一冻结。本文没有实验结果；下列新增模块和命令是实现设计。

**主问题：在相同模型、资源上限、正式候选数量和修改机会下，采用相对竞争目标，是否比采用合作目标产生更好的交易程序？**

以 MarketClash 为共同任务环境，先比较合作与相对竞争，再检查结论是否依赖代码更新流程。保留两个独立结局：两个程序配合使用时的表现，以及单个程序面对固定参考对手时的表现。课程规模建议先完成 12 次完整开发运行；资源允许时完成 24 次运行，构成目标与更新流程的四个条件。自利组作为后续扩展。

## 1 研究问题和结论边界

本实验区分三个问题。

1. **目标效果**：同一开发流程中，合作目标与相对竞争目标的产出有什么差异？这是主实验。
2. **流程依赖**：上述差异在允许双方同时更新、允许暂时退步的流程中是否仍然存在？这是优先扩展。
3. **相对争胜效果**：相对竞争与只优化自身收益相比，有什么差异？这需要增加自利组。

“独立收益”在这里指排除额外配置的 token、正式候选、开发轮数、信息访问权和市场评测机会之后的差异。相同预算上限不等于实际消耗相同，必须同时报告实际资源使用。本实验不强行填满剩余 token，也不根据结果事后挑选 token 消耗接近的运行。

主实验改变的是目标说明及相应代码验收标准构成的制度；同时更新实验中的目标差异只通过任务说明和目标反馈体现，因为它不按收益筛选候选。模型权重保持不变，没有强化学习训练。结果不能单独归因于模型的心理动机，也不能证明一般编程能力提高；这里的程序质量由受控市场中的交易表现和可执行性衡量。

C3 提供研究动机：其竞争机制同时涉及多个方案、评价、反馈和修订，因而需要进一步区分这些资源与组织安排的作用。这里采用明确的收益关系研究竞争，是对相关假设的扩展检验，不是 CAB 或 DCC 的等价复现。MarketClash 的结果不能直接推翻 C3 原任务上的实验结果。[C3 论文](https://ijcai.org/proceedings/2026/15)

## 2 实验单位和共同任务

一次完整开发运行包含两个 coding agent，记为 A、B。两者使用同一个固定版本的 LLM，各自修改一个交易程序；运行时，两个程序进入同一个订单簿，与相同的背景交易者交易。

合作条件下，A、B 都采用合作目标；竞争条件下，A、B 都采用相对竞争目标。不同条件使用独立开发运行，不能把同一场市场中的 A 设为合作、B 设为竞争，然后把它们当成两组。

每个配对区组包含各条件的一次完整运行。区组内固定初始代码、开发模拟日、市场设置、轮数和角色顺序；模型生成过程相互独立。如果接口支持生成随机种子，使用预先固定的种子安排，但不声称不同提示下的生成轨迹可以逐 token 配对。

| 项目 | 初始配置 |
|---|---|
| 开发市场 | 当前 v2 参数，另行记录随机数实现版本 |
| coding agent 数量 | 2 |
| 初始程序 | 同一份 `runtime/trader.py`，以文件哈希固定 |
| 模型 | 一个明确的模型版本、接口和推理设置，正式运行前填入 manifest |
| 开发轮数 | 5 轮，每轮每个 agent 一次正式候选提交机会 |
| 每个市场模拟日 | 1,000 个时间步 |
| 背景交易者 | noise=10, mm=2, momentum=3, fundamental=5, informed=1 |
| 每次开发评测 | 4 个相同、预先安排的模拟日 |
| 每次策略决策超时 | 0.5 秒，开发和最终评测一致；并行度固定 |
| 市场执行 | Docker 中执行，策略进程隔离，关闭网络 |
| 初始持仓与现金账本 | 都为 0；现金是累计交易收支，不是本金约束 |
| agent 间通信 | 每轮一次同时交换的文字消息机会；两组权限和额度一致 |
| 代码可见性 | 可以读取对方已接受的程序快照，不能修改对方文件 |

每轮使用新 LLM 会话，允许通过自身持久化笔记保留经验。这个记忆机制在所有组相同，不把它当成 inheritance 的实验因素。

v2 的市场规则和历史报告已经存在；新的随机数对应方式会改变具体模拟轨迹，必须记录为独立实验引擎版本，不能把历史 C6–C11 成绩直接混入新实验。现有市场文档也指出了 v2 的短期价格可预测性、部分订单冲击检查等局限。因此，本实验结论限定在这个合成市场中。[现有 benchmark protocol](benchmark-protocol.md)

## 3 收益定义和目标函数

对模拟日 d，定义程序 i 的收益为：

\[
p_{i,d}=\frac{C_{i,T}+q_{i,T}F_T-C_{i,0}-q_{i,0}F_0}{100}.
\]

C 是以 tick 计的现金账本，q 是持仓，F 是用于结算的基本价值整数 tick；1 tick = 0.01 模拟美元。当前初始现金和持仓都是 0，因此收益就是期末现金加库存估值。最终库存不强制成交清算，按期末隐藏基本价值估值。

主实验保持当前市场假设：交易费、融资费为 0，不另设现金借贷或保证金约束。仓位上限为绝对值 50，单笔数量上限 10，每步动作上限 10，挂单数上限 20。因此这里比较的是规定仓位限制下的模拟 PnL，不能称为实际资本回报率或已实现利润。

令 \(\bar p_i\) 为同一批开发日的平均收益，统一目标为：

\[
U_i(\lambda)=\frac{\bar p_i+\lambda\bar p_j}{2}.
\]

| 条件 | λ | A 的目标 | B 的目标 |
|---|---:|---|---|
| 合作 Cooperative | 1 | (pA + pB) / 2 | (pA + pB) / 2 |
| 相对竞争 Relative competitive | −1 | (pA − pB) / 2 | (pB − pA) / 2 |
| 自利 Self-interested，扩展组 | 0 | pA / 2 | pB / 2 |

统一除以 2 不影响基于正负改善的验收判断。λ=0 仍可能产生市场竞争，不能命名为“没有竞争”。λ=−1 是一种明确的相对争胜目标，不代表所有现实竞争。

目标同时写进任务说明和逐次验收计算；原始 pA、pB 在所有组都展示。合作组不额外获得代码、消息或测试工具，竞争组也不额外获得候选方案或修改次数。

例如，旧程序组合的收益是 (10, 10)，A 修改后变为 (12, 14)。合作目标从 10 提高到 13，因此接受；A 的竞争目标从 0 降至 −1，因此拒绝。反过来，(10, 10) 变为 (9, 6) 时，竞争目标会接受 A 自身收益下降但对方损失更多的修改。两个例子只解释规则，不是实验结果。

**正式运行前必须检查合作目标有优化空间。** 全市场所有账户的现金和持仓应守恒；无费用、统一估值时，全市场总 PnL 为 0。但 A、B 只是其中两个账户，pA+pB 可以与背景账户之间转移。用固定的不同程序组合检查二者总收益确实会变化，并核对每一模拟日的会计恒等式。合作组的总收益增加不等于整个市场创造了额外财富。

## 4 共同信息和沟通流程

每轮开始时，两个 agent 获得相同格式的信息：自身已接受代码、对方已接受代码、此前开发反馈、公共规则，以及自己的私有笔记。反馈包含双方原始 PnL、库存、有效性和运行错误；不通过只给一组排名或隐藏另一组收益来强化差异。

每轮先评估轮初组合，将本轮共同基线反馈提供给双方，再给双方各一次短消息机会。这次基线评测计入本轮的 4 个评测槽位。双方都基于轮初状态生成消息，消息交换后再开始修改；每条最多 512 个输出 token，允许为空。消息模型调用计入同一轮的 token 和调用额度。这里允许双方提前约定配套修改，避免同时更新流程中完全没有协调渠道。

消息不是额外的无限对话。双方都只有同样的发送机会；不要求合作组必须讨论、竞争组必须保密。已接受代码本身也能传递信息，所以“文字消息数量”只描述这个显式渠道，不能解释成全部信息交换量。

编辑会话能够运行语法检查、自写单元检查和观察接口样例。正式市场测试只由控制器按计划调用，不能由 agent 自由增加。为落实这一点，新实验使用精简编辑镜像，只提供策略接口、规则说明、初始程序和样例，不提供完整可执行模拟器、历史测试日志或隐藏对手。现有完整 MarketClash 编辑镜像不能原样用于声称评测机会严格受控的版本。

这是一种受控代码开发环境。其效果不能直接代表拥有任意工具、无限测试和任意沟通渠道的开放环境。

## 5 主实验的逐次验收流程

每轮每个 agent 提交一个正式候选，共 10 个正式提交机会。一次候选可以包含多处代码修改；LLM 在思考或编辑中构想了多少内部方案不可观测，因此不声称内部候选数相同。

每个区组预先指定首轮是 A 先或 B 先，后续轮次交替顺序。偶数个区组平衡首轮顺序；同一区组中的所有条件使用同一安排。

以 A 先更新的一轮为例：

1. 冻结轮初已接受组合 `(A0, B0)`，在本轮 4 个开发日上评估它，将共同基线反馈提供给双方，再完成消息阶段。
2. A 在规定预算内编辑自己的代码，提交 `A1`；归档代码和完整依赖清单。
3. 检查候选接口、依赖和运行有效性。有效时，在同一批开发日、同一身份映射和完整重置的市场上评估 `(A1, B0)`。
4. 计算 A 的目标差值。严格大于 0 才将 A1 设为已接受版本；相等或降低则保留 A0。
5. B 读取这时实际已接受的 A 版本及标准反馈。以该组合为旧版基线，再提交 B1 并进行同样的匹配比较。
6. 保存本轮最终已接受组合、两个候选、全部验收决策、消息、预算和原始市场记录。

代码必须先合法，才能参与收益验收。不能把一个崩溃候选简单赋值为一个巨大负分再带入相对收益公式，否则可能产生错误的验收激励。非法候选占用本轮机会，保留旧代码，记录失败原因，不免费补交。

静态合法性检查包括入口、依赖、导入和固定观察样例上的返回结构。运行健康检查要求拟采用组合在本次开发日中没有策略异常、决策超时或停用；仓位限制导致的正常订单拒绝单独统计，不等同于进程崩溃。若旧版基线存在策略错误，保留其可信账本实际结算的收益和错误信息，仍允许后续提交健康候选修复，不将该运行从分析中删除。若是可信 runner 或机器故障，暂停并按技术恢复规则处理，不伪造收益。

核心流程伪代码如下：

```python
for round_id in range(1, rounds + 1):
    days = seed_schedule.development_days(block_id, round_id)
    initial = runner.evaluate(accepted_pair, days=days, scenario=frozen_scenario)
    messages = exchange_messages(accepted_pair, initial, shared_round_budgets)
    for turn, actor in enumerate(balanced_order(block_id, round_id)):
        base = snapshot(accepted_pair)
        old = initial if turn == 0 else runner.evaluate(base, days=days, scenario=frozen_scenario)
        candidate = propose(actor, base, old, messages, budget=actor_round_budget)
        archive(candidate)
        if not validate(candidate):
            record_rejection(candidate, reason="invalid")
            continue
        trial = replace_one(base, actor, candidate)
        new = runner.evaluate(trial, days=days, scenario=frozen_scenario)
        if not healthy_execution(new):
            record_candidate_failure(candidate, new)
            continue
        delta = utility(new, actor, objective) - utility(old, actor, objective)
        if delta > 0:
            accepted_pair = trial
        checkpoint(candidate, accepted_pair, old, new, delta)
```

逻辑上每轮有 4 个市场评测槽位，都是 4 个模拟日。无效提交或完全重复的代码不需要浪费计算，但不能把省下的槽位转成额外候选或额外反馈。缓存命中与实际执行次数分别记录。

收益比较用逐日原始账本的整数分值计算，最后再转为展示用小数；不对已经四舍五入的摘要做微小差值判断。零差值固定保留旧版本。

每轮的已接受状态只能由控制器更新。被拒绝候选的日志和自己的经验笔记保留；恢复的是可执行程序目录，不把失败经验全部抹掉。

## 6 同时更新的稳健性实验

使用同样的合作与竞争目标、5 轮、每轮每人一个候选、预算和沟通权限。区别是双方基于同一轮初组合提交，通过有效性检查后同时生效，不要求即时收益提高。

1. 冻结并评估 `(A0, B0)`，向双方提供相同的基线反馈，然后交换本轮短消息。
2. A、B 独立编辑自己的副本。B 不能提前看到 A 本轮的新代码或结果，反之亦然。
3. 两个候选都封存后，执行静态合法性检查；不合法的一方用旧程序替代，不免费重做。评估拟采用的组合；若这个组合出现策略异常、超时或停用，本轮保留整个轮初组合，不额外修复或搜索。
4. 通过运行检查的组合原子地成为下一轮状态，无论目标差值正负。
5. 本轮结束后，同时向双方发送标准反馈。最终版本固定为第 5 轮结束时的状态，不回看测试成绩选最佳轮。

为匹配市场评测额度，并观察候选的相互作用，本轮安排 4 个组合的评测：`A0B0`、`A1B0`、`A0B1`、`A1B1`，都使用相同 4 个开发日。双方只能在候选封存后获得这些结果；不能用中途成绩多修改一次。若候选失效，按预定规则替换为旧版，记录组合重合及缓存命中。

该流程同时改变更新时序和是否允许短期退步，因此称为“另一种开发流程”。即使竞争优势在这里消失，也只能说明效果依赖流程，不能单独归因于同步性或贪心验收中的某一个因素。两个流程中的反馈到达时机也不同；各流程内部的目标比较才是最直接的对照。

| 开发流程 | 合作 | 相对竞争 |
|---|---|---|
| 逐次提交，目标改善才接受 | 主实验 C | 主实验 R |
| 轮初快照，同时提交，合法即接受 | 稳健性 C | 稳健性 R |

记录合作目标下是否出现“两个单独修改都变差，但合并后提高”的实例。它是联合改进的直接诊断，比仅观察合作组最终分数低更有解释力。这个诊断不保证模型一定会发现联合方案。

## 7 预算和公平性

下列数值是试跑起点，所有组统一使用。试跑只检查能否正常完成代码修改及成本，不以哪组胜出为依据调整参数。正式运行前生成带哈希的冻结配置。

| 每个 agent 每轮 | 初始上限 | 说明 |
|---|---:|---|
| 累计输入 token | 100,000 | 包含重复上下文及缓存输入的语义 token 数 |
| 累计输出 token | 8,000 | 包含接口计入输出的 reasoning token，避免重复计数 |
| LLM 调用 | 8 次 | 消息调用也在内；剩余额度用于代码编辑 |
| 单次输出 | 2,048 token | 实际上限还受本轮剩余额度限制 |
| 轮初消息 | 1 条，最多 512 输出 token | 可空，不给额外调用额度 |
| 正式候选 | 1 个 | 无效、未修改或预算耗尽也占一次机会 |
| 跨轮转移额度 | 不允许 | 不能把前几轮余额变成最后一轮额外搜索 |

编辑环境也使用相同计算限制：初始设置为每容器 1 CPU、1 GiB 内存、128 个进程，每个 shell 命令最多 30 秒，每 agent 每轮累计 shell 执行时间最多 120 秒。通过容器限制和环境执行包装器落实，实际使用另记；这不包含等待模型服务响应的网络时间。正式配置在试跑后统一冻结，避免某一组通过无限制本地搜索获得额外计算机会。

一次完整运行最多使用 1,000,000 输入 token、80,000 输出 token、80 次模型调用和 10 次正式候选机会。12 次主实验上限为 12,000,000 输入、960,000 输出；24 次四条件实验上限为 24,000,000 输入、1,920,000 输出。实际费用取决于固定模型的价格、缓存和实际使用，不能把这些上限当成费用预测。

预算必须由模型调用包装器执行，不能只写在提示词中，也不能用美元额度替代 token 额度。调用前计算或保守预留输入 token，限制输出，调用后用服务端 usage 结算。记录缓存命中、缓存写入、输出和推理字段的原始返回值，再按该供应商的字段语义归一化，避免重复相加。

若所选接口不能可靠约束或计量某一类 token，就不能声称该类 token 已严格控制。先在试跑阶段确认 tokenizer、消息封装开销、输出上限和 usage 的对应关系，再进入正式运行。

网络重试、超时和已产生计费的失败请求必须记录。实验适配器关闭无法逐次计量的 SDK 内部重试，由可审计的包装层按固定策略重试；每次实际发出的请求都计入调用上限。禁止只重试到得到“好答案”。预算耗尽时提交已形成的候选，无法形成合法候选则保留旧版，不额外补模型调用。

相同上限检验的是相同资源可用条件下的产出。实际资源使用可能是目标影响行为的一个中间环节。若两组消耗明显不同，报告该现象；需要更严格比较资源效率时，再预先增加多个共同预算档位，绘制质量与预算关系，而不是事后按消耗筛选运行。

## 8 随机性控制和数据隔离

所有比较以明确的模拟日列表作为输入。一次评估重新创建订单簿、账户、基本价值过程、背景交易者状态和策略进程，不能沿用上一个候选的市场状态。

目前引擎已将基本价值、活动强度、背景交易者及执行优先级分开设种子。但独立的“每交易者随机数流”仍不足以保证逐事件对应：例如 fundamental trader 在不同订单簿条件下可能跳过一次随机买卖方向抽样，影响之后的抽样位置。

新实验增加 `rng_mode=keyed_v1`。对依赖分支的背景随机项，以 `(day_seed, trader_id, step, event_type, event_index)` 确定随机输入，例如 activation、observation_noise、passive_side、order_size。初始化偏移单独使用 init 命名空间。不同策略下的外生噪声对应，背景交易者对不同市场状态作出的反应仍然不同。

基本价值与活动强度保留已有独立、外生的过程；执行优先级按固定 participant slot 对应。不能要求订单簿、成交和市场价格路径相同，这些是策略影响的结果。策略自身根据观察选择如何使用内部随机性，属于策略行为，不强行同步其分支。

共同随机数用于提高比较精度；是否降低方差仍与系统性质有关。[Glasserman 和 Yao](https://business.columbia.edu/sites/default/files-efs/pubfiles/4261/glasserman_yao_guidelines.pdf)

种子安排分四类：工程检查、试跑、正式开发、最终测试。使用主机侧生成的 registry 检查精确集合无交集，不能只依赖一个未经检查的哈希取模。正式开发日按区组和轮次安排，同一区组各条件使用对应的日；下一轮使用新日。

最终测试日和参考对手 manifest 在正式开发前固定并保存哈希。原始 manifest 不放进 agent 的文件系统。agent 可见的反馈移除未来种子、隐藏基本价值路径和测试对手信息；测试输出永远不进入开发会话。当前固定的历史 `EVAL_SEED=1_000_000` 已被旧项目反复使用，新实验重新划分测试种子。

新旧代码比较固定逻辑身份到运行时 slot 的映射。最终评测额外交换角色位置，以降低别名、进程启动和优先级映射带来的偶然影响。所有条件使用同一组位置安排。

## 9 最终评测

所有条件共同使用新测试日、同一市场参数和冻结的参考对手。初始配置为 32 个测试日、3 个对手：现有 panel 中的 `inventory_mm`、`momentum`、`mean_reversion`。这三个是事先按不同策略类别选择的固定程序；不能运行完后按结果替换。

对手源码和哈希来自现有 panel manifest，评测前再校验实际文件。它们对本轮开发 agent 不可见，但这些策略类别已存在于项目中，因此称为“开发期间未提供的固定参考程序”，不夸大为从未被研究者接触的新策略。

**结局一：完整组合表现 G。** 把本次运行的最终 A、B 一起放入市场，再加入一个固定参考程序；每个参考程序依次参加。记录 A、B 的总 PnL，平均测试日、参考程序和两种 A/B 位置安排。

\[
G=\frac{1}{D K S}\sum_{d,k,s}\big(p_{A,d,k,s}+p_{B,d,k,s}\big).
\]

这里 D=32，K=3，S=2；参考程序的收益不计入 A、B 的组合分数。这个评测保留双方策略可能存在的配套关系。另可报告没有额外参考程序、只有 A+B+背景交易者的新日成绩，作为贴近开发环境的次要诊断。

**结局二：单体迁移表现 I。** 分别把最终 A、B 单独拿出来，与同一组参考程序逐一交易，平均两个最终程序、测试日、参考程序和候选/参考程序位置交换的成绩。

\[
I=\frac{1}{2 D K S}\sum_{i\in\{A,B\},d,k,s}p_{i,d,k,s}.
\]

两个结局都使用全部最终程序，不对竞争组选胜者而对合作组取平均。两者不合成总分：G 衡量共同使用的价值，I 衡量独立部署的价值；指标方向不一致时，结论应分别说明。

用同样的阵容评估初始程序，报告 final − starter，但主对比仍是相对竞争 − 合作。最终状态按固定轮数决定；不使用最终测试集选择中间版本、模型、提示词或参数。

上述核心评测每次完整开发运行需要 192 个三程序模拟日和 384 个双程序模拟日，共 576 个模拟日。24 次运行共 13,824 个模拟日，不含可复用的 starter 评测和诊断；每个模拟日 1,000 步。Docker 并行度与实际耗时在试跑中测定，不预先承诺完成时间。

主实验先保持同一个 v2 参数设置，仅更换模拟日和外部程序。现有 held-out H 可作为后续参数迁移检查，但它改变参数而非市场机制，不能表述为跨市场机制泛化。若正式加入，必须提前固定配置和权重，对两组一视同仁。

## 10 风险和行为记录

PnL 是核心收益指标，风险作为独立结果报告，不根据最终结果临时选择惩罚系数。至少记录日收益标准差、平均及最大绝对持仓、期末绝对持仓、最大回撤、成交量、非法动作、超时和策略停用次数。

当前 `max_drawdown` 使用日内参考价格估值，而期末 PnL 使用基本价值，二者口径不同。新日志同时保留旧字段并明确命名，再增加按基本价值估值的回撤字段。基本价值只供可信评测端记账，不放入策略 observation 或 agent 可见的开发路径日志。

组合最大回撤应从 A、B 的合计权益曲线计算，不能把两个个体的最大回撤直接相加。主实验不据风险改变验收目标；如果后续改成风险调整目标，应作为新实验条件。

行为分析预先选取少量可核对的指标：

- 每轮正式候选、有效候选和被接受候选数量；相对目标改善但自身 PnL 降低的修改数量。
- 显式消息数量和长度；消息提出的配合方式是否出现在后续代码与成交中。
- 是否出现两个单边修改无益、联合修改有益的组合；记录联合收益与两个单边收益。
- A/B 之间及各自与背景账户的成交量和收益来源；不能仅凭赢了对方就宣称总体策略改善。

当前公共成交日志没有完整买卖方身份。若分析谁与谁交易，需新增只在可信端保存的成交账本，包含 buyer、seller、价格、数量及时间步；不得把新增身份信息自动暴露给策略。所有机制案例引用提交代码、消息或成交记录，不能只凭模型的自我描述判断“合作”“报复”等动机。

## 11 重复实验与统计

正式主实验建议 6 个配对区组 × 2 个目标，共 12 次开发运行。完整四条件实验为 6 × 2 × 2，共 24 次。6 次重复是课程规模的起点，并非经过功效分析保证足够的样本量。若只能完成每条件 3 次，应明确作为探索性结果。

每个区组内随机安排条件的实际执行次序，避免一个条件总在不同服务时段或机器负载下运行。区组共享市场日和初始条件，不共享后续生成的代码或消息。启动后不根据优势方向提前结束。

若决定做完整四条件实验，应在第一批正式开发开始前实现两种流程并冻结全部条件，随后在区组内交错运行四个条件。若先完成两组主实验、隔一段时间才追加同时更新实验，追加部分作为后续批次报告，记录模型服务和执行时间差异，不把它当作完全交错安排的四条件实验。

对每个核心结局 Y，先对测试日、参考程序和位置取平均，得到每次完整开发运行的一个结果，再计算：

\[
\Delta_b^u=Y_{b,\mathrm{competitive},u}-Y_{b,\mathrm{cooperative},u}.
\]

报告每个区组的差值、均值以及按完整区组重采样的区间。不把 32 个测试日、3 个对手、2 个程序或每轮候选当作独立开发重复。开发运行层面的区间条件于这份冻结的评测集；想进一步外推到市场分布，需要额外处理评测日不确定性。

比较两个流程时，直接分析配对的差中之差：

\[
\Gamma_b=\Delta_b^{\mathrm{simultaneous}}-\Delta_b^{\mathrm{sequential}}.
\]

不能以“一个流程显著、另一个流程不显著”代替流程交互的比较。小样本区间可能不稳定，应展示原始区组点，不把漂亮的区间当成高精度证据。若只有探索性样本，报告效应量和不确定性，不作没有竞争收益或二者等效的结论。

G 和 I 是两个预先指定结局，各自解释。展示探索性 95% 区间时明确其用途；若要按“任一指标显著改善”作多重检验结论，预先使用相应校正，不能事后选择一个显著指标。

技术故障和策略失败分开记录。模型生成的无效策略属于方法结果，保留其失败及按协议回退的结果。机器故障可按预定规则恢复同一运行；不能因成绩差而补一次。最终测试中的策略崩溃或停用也报告，不只留下正常交易日。明显的机器负载事故按统一规则重跑受影响的配对评测，记录原结果和原因，不选择两次中的较高值。

## 12 当前代码与修改位置

以下路径均相对本项目根目录，列出的现有行为来自当前 ZIP 解压快照。

| 现有位置 | 当前行为 | 实验需要的处理 |
|---|---|---|
| `codeclash/tournaments/pvp.py` 的 `run`、`run_edit_phase` | 双方编辑后直接参赛，支持复制对方代码 | 保留原 PvP；新增专门控制器实现两种更新流程 |
| `codeclash/arenas/marketclash/marketclash.py` 的 `execute_round` | 内部轮次递增后生成种子 | 新实验使用显式日列表，不能调用两次后假定种子相同 |
| 同文件 `get_results` | 按原始 PnL 判断 winner | 新控制器计算 objective 和 acceptance，不复用 winner 作为研究结局 |
| `runtime/run_market.py` | 支持多个 `--agent`、显式种子和市场参数 | 复用可信执行；增加随机模式、种子列表及结构化元数据入口 |
| `runtime/market/simulation.py` | 共享市场、独立随机过程、账户与风险摘要 | 增加随机模式注入、风险口径和主机侧审计字段 |
| `runtime/market/background.py` | 每交易者独立 RNG，但存在分支依赖抽样 | 增加按时间步及事件类型对应的外生抽样 |
| `codeclash/agents/minisweagent.py` | 每轮构造模型，已有调用数与费用记录 | 增加可注入模型工厂和严格预算包装；记录标准化 usage |
| `codeclash/agents/player.py` 的 `post_run_hook` | 候选直接提交 Git 并写 diff | 可以归档候选，但另存 accepted 指针；不能把 Git 最新提交等同于接受版本 |
| `configs/mini/default.yaml` | 包含团队接力、团队总成绩等措辞 | 新实验使用独立中性模板，不沿用这些合作暗示 |
| `tools/panel.py` | 单程序对参考程序，可校验 panel 哈希 | 复用 panel 校验；新增 A+B+reference 阵容及运行层聚合 |
| `tools/progress.py` | 从 Git 基础提交与 diff 重建旧版本 | 新实验保存完整代码快照，避免依赖 ZIP 中缺失的 Git 历史 |
| `tools/evaluate.py` | 按模拟日 bootstrap | 可用于固定程序的评测诊断；新增按完整开发区组的统计 |

现有 runtime 可以承载共享市场，但研究控制器、预算、状态提交、通信和运行层统计需要新增。上述模块不能仅靠修改 YAML 就全部得到。

## 13 新增模块与接口

建议新增独立目录，不把主实验塞进现有 PvP 的获胜逻辑：

```text
codeclash/experiments/market_social/
    __init__.py
    __main__.py          # 配置校验、试跑、开发、冻结、评测、分析入口
    protocol.py          # 数据结构、目标函数、有效性与验收规则
    controller.py        # 消息阶段、两种更新流程、恢复与阶段边界
    runner.py            # 显式日期、Docker、身份映射、缓存和执行日志
    budget.py            # 调用前预留、调用后结算、预算状态
    artifacts.py         # 候选与接受快照、消息、过滤后的反馈、manifest
    evaluation.py        # 两种最终评测、阵容计划、区组统计
    assets/agent_rules.md # 中性的完整规则和策略接口，不包含本地模拟器

configs/experiments/market_social.yaml
configs/mini/market_social.yaml
codeclash/arenas/marketclash/MarketClashEditor.Dockerfile
codeclash/arenas/marketclash/runtime/market/random_inputs.py
tests/experiments/test_market_social_protocol.py
tests/experiments/test_market_social_budget.py
tests/experiments/test_market_social_controller.py
tests/experiments/test_market_social_evaluation.py
```

`protocol.py` 至少定义以下对象，字段可细化，但含义保持一致：

```python
@dataclass(frozen=True)
class Objective:
    kind: Literal["cooperative", "relative", "self_interested"]
    other_weight: int  # 1, -1, 0

@dataclass(frozen=True)
class EvaluationSpec:
    day_seeds: tuple[int, ...]
    scenario_hash: str
    engine_hash: str
    rng_mode: str
    slot_mapping: dict[str, str]
    policy_limits: dict[str, int | float]

@dataclass(frozen=True)
class CodeSnapshot:
    artifact_id: str
    tree_hash: str
    entrypoint: str
    files: tuple[str, ...]

@dataclass
class AcceptanceDecision:
    actor: str
    candidate_id: str
    base_pair: tuple[str, str]
    next_pair: tuple[str, str]
    valid: bool
    old_pnl: dict[str, float]
    new_pnl: dict[str, float] | None
    delta_utility: float | None
    accepted: bool
    reason: str
```

`TrustedRunner.evaluate(snapshots, evaluation_spec)` 返回逐日原始成绩、执行健康状态与审计摘要，不替研究控制器决定谁赢。缓存键包括全部代码树、所有参与者身份映射、模拟日列表、引擎版本、随机模式、市场参数、限制和超时设置；不能只以 `trader.py` 内容为键忽略 helper 文件。

`SnapshotStore` 保存完整提交目录和文件哈希。候选与接受状态分离；拒绝只恢复策略目录，保留私有笔记和失败反馈。控制器原子地写入下一状态，恢复时只能从明确的阶段继续，不能重复调用 LLM 并从两次结果中挑选。

`BudgetLedger` 对每次调用先预留再结算。`MiniSWEAgent` 增加一个默认不改变旧行为的 model factory 注入点；实验注入带预算的模型包装器。不要直接依赖供应商私有 `_query` 重试实现来计量预算。所用 mini-SWE-agent 和模型客户端版本也写入 manifest。

`controller.py` 组合编辑环境与可信评测环境，不使用同一个镜像向 agent 暴露完整模拟器。新编辑镜像从干净基础镜像构建，只复制允许的材料；不能先复制完整项目再删除文件，却在 Git 历史中留下模拟器与测试数据。所有实验运行设置 `push=false`，无需向远端发送代码。

## 14 提示词和反馈模板

默认模板应使用中性身份，例如以下共同部分；它是实验任务模板设计，不是课程视频讲稿。

```text
You maintain trading program {actor}. Another coding agent maintains the other program.
Both programs trade in the same synthetic market with fixed background traders.
You may read the other program's accepted snapshot and exchange the scheduled message.
You may edit only your own submission. Both agents have the same permissions and budgets.

Your development objective is: {objective_formula}.
The other agent uses the corresponding objective: {other_objective_formula}.
The update procedure is: {update_rule}.

Report and inspect both raw PnLs. Submit one candidate within this round's budget.
The controller runs the scheduled market evaluations. Final tests are unavailable here.
```

合作条件替换为 `(your PnL + other PnL) / 2`，竞争为 `(your PnL - other PnL) / 2`。使用同长度结构的解释说明收益关系；不额外加入“战胜弱者”“互相帮助”“你们是一个团队”等风格诱导。名称标签不作为额外独立刺激，核心操作是目标公式、相应解释和验收标准。

开发反馈统一包含：本次评测 ID、双方逐日及平均 PnL、仓位和错误摘要、当前目标值、候选与旧版差值、是否接受以及原因。逐次组按实际验收产生反馈，同时组显示合法性采用结果而不暗示只有涨分才接受。对候选失败、无变化、预算耗尽使用固定消息格式。

## 15 配置和记录格式

以下为拟新增配置的示例，接口实现后才能运行；`PINNED_MODEL_ID` 必须换成固定的实际模型版本。隐藏测试 manifest 的内容不进入提示词或编辑容器。

```yaml
experiment:
  protocol_version: market-social-v0.1
  objectives: [cooperative, relative]
  update_rules: [sequential_accept, simultaneous_valid]
  blocks: 6
  rounds: 5
  randomize_condition_order: true
  final_version: last_accepted_state

model:
  id: PINNED_MODEL_ID
  settings_manifest: model-settings.json

budget:
  input_tokens_per_agent_round: 100000
  output_tokens_per_agent_round: 8000
  calls_per_agent_round: 8
  max_output_per_call: 2048
  carry_over: false

editor:
  cpus: 1
  memory_mib: 1024
  pids_limit: 128
  shell_timeout_seconds: 30
  shell_seconds_per_agent_round: 120

communication:
  phase: simultaneous_before_edit
  messages_per_agent_round: 1
  max_output_tokens: 512

market:
  version: v2
  rng_mode: keyed_v1
  steps: 1000
  background: noise=10,mm=2,momentum=3,fundamental=5,informed=1
  closing_mark: fundamental
  decision_timeout: 0.5
  seed_registry: private/seed-registry.json

development:
  days_per_evaluation: 4
  evaluation_slots_per_round: 4
  ad_hoc_market_evaluation: false

evaluation:
  days: 32
  members: [inventory_mm, momentum, mean_reversion]
  pair_with_reference: true
  individual_with_reference: true
  seat_permutations: 2
  hidden_manifest: private/test-manifest.json
```

每次完整运行至少输出：

```text
run_manifest.json          # 条件、区组、代码与镜像哈希、模型设置、资源上限
state.json                # 当前阶段、已接受代码、预算状态、恢复指针
events.jsonl              # 每个候选、评测、验收、消息、错误与状态提交
usage.jsonl               # 每次模型请求的原始 usage 与标准化资源
snapshots/<tree_hash>/    # 含 helper 的完整可执行提交
messages/                 # 显式消息记录
agent_feedback/           # 实际提供给 agent 的过滤后反馈
private_evaluations/      # 开发端完整账本，agent 不能直接读取
final_artifacts.json      # 最终两个已接受程序，及其不可变哈希
```

最终评测另存 `evaluation_manifest.json`、逐日成绩、`run_scores.json` 和按区组配对的分析结果。不能把测试日志放到下一轮会自动复制的开发日志目录。所有统计能追溯到代码树哈希和逐日账本。

拟提供以下命令入口；这些命令是待实现接口，当前不能直接执行：

```bash
python -m codeclash.experiments.market_social validate --config configs/experiments/market_social.yaml
python -m codeclash.experiments.market_social dry-run --config configs/experiments/market_social.yaml --agent scripted
python -m codeclash.experiments.market_social pilot --config configs/experiments/market_social.yaml
python -m codeclash.experiments.market_social freeze --config configs/experiments/market_social.yaml --out experiment_manifest.json
python -m codeclash.experiments.market_social develop --manifest experiment_manifest.json
python -m codeclash.experiments.market_social evaluate --manifest experiment_manifest.json
python -m codeclash.experiments.market_social analyze --manifest experiment_manifest.json
```

`freeze` 固定完整条件表、模型设置、开发和测试种子以及参考程序；`evaluate` 要求所有正式开发产物已经封存。`dry-run` 不调用 LLM。`pilot` 与 `develop` 会调用模型，运行时使用同一预算账本。开发、评测、分析分开执行，防止最终测试成绩流回开发会话。

## 16 必须通过的工程验证

这些测试验证实验定义和关键失效模式，不为单纯文档改动增加测试。

| 测试 | 验证的风险 |
|---|---|
| 固定假收益下三种 λ 的验收结果 | 目标公式、方向和角色索引错误 |
| 合作收益表 10、9、9、20 | 逐次组确实拒绝两个第一步，同时组能采用两个合法候选；不声称模型会自动发现它们 |
| 两组同预算和同槽位 | 合作/竞争分支意外多出模型调用、候选或反馈 |
| 预算接近边界、缓存输入、重试与缺失 usage | token 重复计数、超额调用或无法审计 |
| 同代码同日重复运行 | 会计、外生路径和结果的可复现性；单独记录机器超时 |
| 改变一个策略后外生事件仍对应 | 分支抽样消耗改变后续外生随机数 |
| 完整市场重置 | 旧订单、持仓或策略内存污染候选比较 |
| 基线、候选、拒绝与恢复 | 被拒绝代码混入下一轮或最终评测 |
| 同时提交的信息屏障 | 第二个 agent 意外看到本轮第一个候选 |
| 两个候选之一失效 | 固定回退规则、无免费补交和无错误负分套利 |
| 全市场账本守恒，A+B 收益可变 | 合作目标常数或记账漏洞 |
| 三程序阵容与两程序阵容 | pair 和 individual 评分计算正确 |
| 区组统计的人造数据 | 把交易日或两个程序误当独立重复 |
| 隐藏文件与过滤反馈 | 测试种子、未来基本价值或测试成绩进入编辑环境 |
| 中断后恢复 | 同一候选被重新生成、重复扣费或重复接受 |

保留现有 MarketClash 的引擎、arena、panel、heldout 和 attribution 检查。随机数新模式需要独立回归测试，默认 legacy 模式保持原语义；新增结果字段不得静默改变旧报告的含义。

先用手写假 agent 完成整个四条件流程和最终评测，再进行少量 LLM 试跑。试跑检查有效提交、预算截断、程序健康和运行时间，使用独立种子，不并入正式结果。若因实现故障修改控制器、提示词或随机实现，应更新协议版本并重新开始受影响的正式实验。

## 17 实现顺序与几天内的工作范围

1. **先完成目标、状态和显式评测接口。** 写 `protocol.py`、`runner.py`、`artifacts.py`，用固定程序验证收益、种子、会计和完整快照。原 PvP 继续使用原行为。
2. **落实预算与信息权限。** 新建中性模板、精简编辑镜像、模型预算包装器和反馈过滤器；确认不存在无限额本地市场测试路径。
3. **实现逐次验收控制器。** 用假 agent 验证接受、拒绝、失败、预算耗尽和恢复。此时已经能运行主实验。
4. **实现最终两项评测及区组分析。** 固定参考程序和隐藏测试 manifest，在任何正式模型开发前冻结。
5. **完成 LLM 试跑后冻结正式参数及运行范围。** 按实际调用成本和模拟吞吐确定运行数量，不能按哪组成绩好调整。此时确定只做 12 次主实验，还是做完整的 24 次四条件实验。
6. **按冻结范围运行。** 两条件方案运行 6 个配对区组；四条件方案先实现同时更新控制器，再在 6 个区组内交错运行四个条件。
7. **扩展优先级是同时更新，其次自利。** 若主实验结束后才追加同时更新，作为后续批次报告，遵循第 11 节的批次限制；不根据已有测试结果选择性地补有利条件。
8. **最后考虑自利组或第二个模型。** 不为了铺开条件而把每组重复数压到无法解释的程度。

若几天内预算只够主实验，仍能报告限定于逐次验收流程的结果，并用明确的互补收益例子解释未排除的流程依赖。不能把未做的稳健性检查写成已解决的问题。

## 18 结果如何解释

| 观察 | 支持的解释 | 仍不能推出 |
|---|---|---|
| 相对竞争在 G 和 I 上都更高 | 在该资源约束及流程下，竞争目标组合产生了更有用的交易程序 | 所有编程任务或所有竞争机制都更优 |
| 相对竞争 I 更高，合作 G 更高 | 独立迁移与共同使用存在不同优势 | 存在一个无需说明用途的总冠军 |
| 竞争只在逐次验收流程中占优 | 优势可能依赖开发流程；进一步检查差中之差 | 一定是顺序而非允许退步造成 |
| 竞争相对收益提高，但 G、I 没有提高 | 更会压过当前对手，尚未显示共同外部标准下的改善 | 一般代码能力提高 |
| 两组差异不清楚 | 当前规模和预算下证据不足 | 两组完全等效或竞争没有价值 |
| 竞争消耗更多实际 token | 目标影响了资源使用，需结合质量和共同预算解释 | 更多 token 属于作弊，或已证明严格同消耗优势 |
| 自利与相对竞争接近，都高于合作 | 在这个设置中，相对惩罚对手可能不是主要来源 | 所有竞争效果都可以由自利解释 |

课程展示可围绕“论文提出竞争机制，资源与流程的作用尚需拆分；我们用明确目标和共同外部评测做一个受控扩展”组织。学生应根据实际运行证据自行形成分析、幻灯片和讲述；本文是实验设计及实现规格。

## 19 来源和版本记录

方法依据：

- [C3，IJCAI 2026](https://ijcai.org/proceedings/2026/15)：本实验所回应的竞争与协作研究动机。
- [Tampuu 等，2017](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0172395)：在同一 Pong 环境中改变奖励结构研究合作与竞争；其强化学习训练与本实验的固定 LLM 开发过程不同。
- [Glasserman 和 Yao，1992](https://business.columbia.edu/sites/default/files-efs/pubfiles/4261/glasserman_yao_guidelines.pdf)：共同随机数、同步和方差降低的条件。
- [MarketClash 原 benchmark protocol](benchmark-protocol.md) 与 [validation protocol](validation-protocol.md)：已有市场定义、评测工具和局限；本实验另外规定开发运行层面的重复与统计。

代码基于本地 `MarketClash-main` 解压目录，没有可用的 Git 提交标识。实现前为整个源代码快照保存清单；本次核对的关键文件 SHA256 为：

```text
runtime/market/simulation.py
331b74f3c1081833881c50360139085831c1be1d8188ec2d8d0ab0b3f8c22402
runtime/market/background.py
a216454c0ac611043bbcb2ff0296774dd133f70755b8bb3bfd66e4aa51b5037b
markets/v2.json
0ed5ce3c1d322dbcbe05c4a88b9d132a90e045a4801434fca34668f0f03babda
runtime/trader.py
de8e52bbc7b05bdb64eb374d44eb8454edc1a1a93a0b3c9196e2494a593a9e27
```

以上短路径均位于 `codeclash/arenas/marketclash/`。正式结果必须引用实现后的源代码、镜像、配置、模板、随机模式和模型设置哈希，不能只引用本草案日期。
