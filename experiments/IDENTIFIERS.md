# 实验记录的语义标识符

实验索引、代码快照表及评测表使用能读出含义的标识符。
读者应能从名称判断它属于哪批实验、什么条件、哪个 agent、哪一轮或哪种评测。
哈希用于内容校验，单独保存在 `*_sha256` 等列；记录 ID 使用有意义的名称。

## 基本规则

- 使用固定的英文单词、模型名称和有明确单位或含义的数字，采用小写和连字符。
- `round-007`、`rep-01`、`players-4`、`assets-5`、`v2` 中的数字有明确含义；不使用裸的 `1`、`2` 或 UUID 作为研究记录的 ID。
- 完整 ID 使用父记录的命名空间，避免跨批次、跨重复或跨执行尝试的同名碰撞。
- 同一个对象的 ID 一经登记就固定；进度、成绩、排名、存储位置和校验结果改变时不改名。
- 参数或协议发生实质变化时，创建带明确差异或版本的配置 ID，不把两个不同配置登记为同一个名字。
- ID 只概括主要维度，全部参数仍保存在配置列和配置文件中。不能仅凭名字代替完整配置核验。
- 存在命名冲突时补充缺失的语义维度或配置版本；不得自动追加随机字符串或哈希来消除冲突。
- 表格可显示短名，JSON 保留完整 ID 和原始运行标识。短名的适用范围在表头说明。
- 正式表面向研究者，不放入 agent 工作区或开发反馈；尤其不向 agent 提供留出评测标识和结果。

## 各类 ID 的命名

下表是命名示例；未执行的评测和未生成的快照不会因为示例而被记作已有数据。
完整 ID 中的 `/` 表示命名空间，不要求实际文件目录采用相同层级。

| 字段 | 可读名称或局部名称示例 | 完整标识的范围 |
|---|---|---|
| `experiment_id` | `2026-11-28-deepseek-v4.1-budget-grid-r2` | 全项目唯一；日期、研究主题和执行版本 |
| `condition_id` | `deepseek-v4.1-flash-players4-assets5-ab-convert-r20-t25` | `<experiment_id>/conditions/<条件名>` |
| `run_id` | `rep-01` | `<condition_id>/rep-01`；完整 ID 包含条件，不单独使用重复编号 |
| `attempt_id` | `fresh-start` | `<run_id>/attempts/fresh-start` |
| `attempt_id`（重跑） | `restart-relay-timeout-20261129T003735Z` | `<run_id>/attempts/<原因和实际重启时间>` |
| `agent_id` | `deepseek-v4.1-flash-player-a` | `<attempt_id>/agents/<模型和固定玩家标签>` |
| `snapshot_id` | `round-007` | `<agent_id>/snapshots/round-007` |
| `previous_snapshot_id` | 上一个快照的完整 ID | 实际指向前一条记录；第 0 轮为空 |
| `prompt_template_id` | `terminal-pvp-own-pnl-v1` | 提示模板登记表中的固定名称 |
| `information_policy_id` | `public-market-own-account-no-peer-code-v1` | 信息访问规则登记表中的固定名称 |
| `train_market_id` | `multi-v2-assets5-ab-convert-bg105-v1` | 市场配置登记表中的固定名称 |
| `market_config_id` | `multi-v2-assets5-ab-convert-bg105-fee10ticks-v1` | 确定的完整参数配置；不同参数使用不同登记名 |
| `development_seed_set_id` | `round-007-dev-days32-seat-passes2` | `<attempt_id>/seed-sets/<用途和评测规模>` |
| `cohort_id` | `round-007-training-cohort` | `<attempt_id>/cohorts/<轮次和用途>`；成员引用准确快照 ID |
| `development_evaluation_id` | `round-007-training-pvp` | `<attempt_id>/evaluations/<轮次和用途>` |
| `evaluation_suite_id` | `generalization-17markets-fixed-panel-v1` | 已冻结的评测套件登记名 |
| `opponent_set_id` | `market-maker-arbitrage-momentum-idle-panel-v1` | 固定对手集合；成员及代码哈希另存 |
| `evaluation_id` | `heldout-assets7-fixed-panel-seeds32-v1` | `<snapshot_id>/evaluations/<评测条件名>`，同时登记种子集和协议；配置不同必须另名 |
| `normalization_rule_id` | `pnl-minus-reference-mean-v1` | 仅为名称格式示例；只有真正确定公式后才登记和使用 |
| `node_id` | `train-primary-16cpu`、`train-aux-4cpu`、`train-aux-2cpu` | 节点登记名；实际主机地址另存 |
| `execution_profile_id` | `editor-cpu1-memory2gb-no-network-v1` | 完整资源和执行限制的登记名 |
| `schema_version` | `agent-code-snapshots-v1` | 字段定义及统计口径版本 |

`cohort_snapshot_ids` 和 `opponent_snapshot_ids` 等复数列保存上述完整快照 ID 的列表，
不另造一批随机标识。评测种子本身仍以真实数值保存在受限文件中，语义 ID 负责引用种子集合。

## 一份代码的示例

下面表示：2026-11-28 的预算实验，DeepSeek V4.1 Flash，4 个玩家，5 资产 A/B 可兑换市场，
计划训练 20 轮、每人每轮最多 25 次交互，第 1 次重复，首次执行，玩家 A 的第 7 轮快照。

```text
experiment_id:
  2026-11-28-deepseek-v4.1-budget-grid-r2

condition_id:
  <experiment_id>/conditions/deepseek-v4.1-flash-players4-assets5-ab-convert-r20-t25

run_id:
  <condition_id>/rep-01

attempt_id:
  <run_id>/attempts/fresh-start

agent_id:
  <attempt_id>/agents/deepseek-v4.1-flash-player-a

snapshot_id:
  <agent_id>/snapshots/round-007
```

以上 `<...>` 用于说明拼接关系；实际数据存完整字符串或明确的父子外键，不能把占位符写入正式 ID。
在已经固定模型、玩家数和市场的单批进度表中，可显示短名 `R20-T25-rep01`。
代码表可显示 `R20-T25-rep01 / player-a / round-007`，并保留完整 ID 供跨表关联。

## 身份与结果分开

- `player-a` 是固定玩家标签，不是“资产 A 的交易员”，也不是模拟器的固定座位。
- 不把尚未观察到的策略或结果写进身份，例如 `arbitrage-expert`、`winner`、`best-agent`。
  策略标签和排名另有字段，允许随代码及评测变化。
- 代码内容完全相同的两轮仍有两个快照 ID，内容哈希可相同。
- 同一次正式重复从头重跑后，`run_id` 保持不变，`attempt_id` 改变；新尝试的 agent 和快照完整 ID 也随之变化。
- 后续若真正增加每次交互后的快照，使用 `round-007/turn-012` 并升级相应采集规范；当前只登记实际保存的轮末快照。

## 与当前运行记录的兼容

当前服务器运行 ID 已带有条件含义，例如 `budget-D41-k4-r20-t25-rep00`。
现有种子登记、路径和任务调度继续使用这些原始键；新的研究表通过显式映射关联它们。
当前映射约定：

| 原始值 | 研究表中的含义 |
|---|---|
| 批次目录 `2026-11-28-d41-budget-grid-r2` | 实验短名；可读全名为 `2026-11-28-deepseek-v4.1-budget-grid-r2` |
| `D41` | `deepseek-v4.1-flash` |
| `k4` | `players4` |
| `S5` | 当前冻结的 5 资产 A/B 可兑换训练市场 |
| `r20`、`t25` | `total_rounds=20`、`model_turn_limit=25` |
| 原始 `rep00` | 研究表第 1 次重复，显示 `rep01`；数值列分别保留原始索引和面向读者的次数 |
| `p0`、`p1`、`p2`、`p3` | `player-a`、`player-b`、`player-c`、`player-d` |

原始键保存为 `source_run_id`、`source_agent_id` 等来源字段。
原始进度 JSON 的既有字段继续兼容现有脚本；完整快照研究表建立时采用上述命名空间和映射。
研究表中新增的语义 ID 不通过改名服务器目录来实现。
