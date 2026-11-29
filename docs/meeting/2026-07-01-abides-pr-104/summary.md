# ABIDES 接入讨论 · 2026-07-01

- 类型：GitHub 公开讨论；不是助教与本项目作者的会议。
- 参与者：John Yang（`john-b-yang`）、提交者 `Muhtasham`。
- 日期依据：GitHub 评论 `created_at`；两条评论均为 2026-07-01，原始 UTC 时间保存在 JSON 中。
- [原始评论 JSON](original.json) · [PR #104](https://github.com/CodeClash-ai/CodeClash/pull/104) · [返回索引](../README.md)
- 获取日期：2026-11-28。JSON 保存此次 API 返回的两条评论记录，包括全文与来源元数据。

## John 的意见

John 建议暂缓合并并保持 PR 开放。当前接法让不同模型的程序分别进入同配置、同种子的独立市场，缺少提交程序之间的同场交互；他询问能否改成多个程序共用一个市场。他还认为计分依赖 ABIDES 内部拼接，不够容易理解。

John 希望引入具有直接竞争的做市类 arena，并提到 Jane Street ETC 更接近其设想。评论针对该 PR 的接入方式，没有要求通过增加资产或延迟机制来解决问题。

来源：[John 的评论](https://github.com/CodeClash-ai/CodeClash/pull/104#issuecomment-4858140961)。

## 提交者的回复

提交者确认当前实现属于相同种子条件下的独立收益比较，不是共享市场中的直接竞争；认可评分解释存在问题。建议未来明确设计共享市场、每个参与者的可信账本与计分，并处理执行顺序和持仓带来的影响，暂不推动现有版本合并。

来源：[提交者回复](https://github.com/CodeClash-ai/CodeClash/pull/104#issuecomment-4858648177)。

## 与本项目的关系

可直接用于解释共享市场和可信计分的重要性；不能把这次外部评论写成 John 已审阅或批准 MarketClash 当前实现。
相关分析见[环境适用性评估](../../../marketclash/doc/environment-readiness-2026-11-28.md)。
