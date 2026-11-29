# 会议与反馈记录

统一保存与助教／项目相关的会议、书面反馈和外部讨论。整理日期：2026-11-28。
每项记录单独存放原始材料与中文摘要；以下先按已确认日期排序，再列日期待确认的记录。

| 日期 | 记录 | 原始材料 | 摘要 | 完整程度 |
|---|---|---|---|---|
| 2026-07-01 | John 与提交者讨论 ABIDES PR #104 | [GitHub 原始 JSON](2026-07-01-abides-pr-104/original.json) | [摘要](2026-07-01-abides-pr-104/summary.md) | 两条公开评论的全文、作者、时间和链接；属于外部讨论，不是与我们的会议 |
| 2026-10-26 | Office hour：项目选题与合成市场 | [原始笔记](2026-10-26-office-hour/original-notes.md) | [摘要](2026-10-26-office-hour/summary.md) | 只有当时的英文摘要笔记，没有逐字转录 |
| 2026-11-11 | 中期报告后的项目跟进 | [原文](2026-11-11-project-follow-up/original.md) | [摘要](2026-11-11-project-follow-up/summary.md) | 完整保存用户提供的转录片段，含测验结尾；日期由用户确认 |
| 待确认；2026-10-27 已入库 | John 对 proposal 的书面反馈 | [原始反馈记录](undated-proposal-feedback/original.md) | [摘要](undated-proposal-feedback/summary.md) | 包含完整反馈原文与当时摘要；发送日期未记录 |
| 待确认；涉及 2026-11-18 实验 | Office hour：四 agent 实验、适应与泛化 | [完整转录](undated-office-hour-adaptation/original.txt) | [摘要与时间戳](undated-office-hour-adaptation/summary.md) | 用户附件逐字节复制入库，保留听不清及音频截断标记；会议日期未确认 |

## 保存约定

- 确认发生日期的记录使用 `YYYY-MM-DD-topic/`；日期不确定时使用 `undated-topic/`，不把上传、文件修改或 Git 提交日期当作会议发生日期。
- `original.*` 保存原始材料，`summary.md` 保存摘要、来源、日期状态和相关材料。只有摘要笔记时使用 `original-notes.md`，不冒充逐字转录。
- 保留说话人、时间戳、重复、口误和缺失标记。摘要中的解释与原文分开；不在原始转录中修正实验事实或模型名称。
- 来源与原始文件 SHA-256 记录在 [sources.json](sources.json)。这份清单只校验原始材料，不限制后续补充摘要。
- 日期确认后，重命名对应目录并同步更新本索引、来源清单和引用。
- 汇报幻灯片和 `TA-BRIEF.md` 继续归属各自的 `experiments/…/report/`；会议摘要链接到相应实验，不重复保存实验产物。

原先 `marketclash/doc/` 下的三个会议／反馈文件已迁入本目录，仓库内引用同步更新。
后续适应性讨论的转录已进入仓库，不再依赖 Codex 附件路径。
原记录提及的 `cs329z_proposal_v2.pdf` 在当前仓库和用户附件中未找到，已将失效链接改为文件名并标明缺失；反馈消息与会议记录本身保留。
