# 合作与相对竞争实验 · 2026-11-13

问题：相同模型、初始程序、开发预算及修改机会下，相对竞争与合作产生的程序表现有何差异？

## 实际设置与结果

- 合作 / 相对竞争各 6 次完整开发；6 个配对区组；每次 2 个 agents，5 轮。
- 每轮 4 个开发日；最终每阵容 32 个测试日；四路并行。
- 模型 `deepseek/deepseek-v4.1-flash`，OpenRouter 固定 `deepinfra/fp8` 路由。
- 829 次模型调用；主开发及最终评测合计约 68.78 分钟。
- 完成 12 次开发、120 次编辑机会、6,912 个最终评测模拟日。

| 最终指标 | 合作均值 | 相对竞争均值 |
|---|---:|---:|
| G：共同部署总收益 | 11.1845 | 17.8860 |
| I：单独部署平均收益 | 6.4551 | 10.9130 |

相对竞争的两个最终指标均值更高；完整统计、逐区组结果和开发动态见报告。

## 材料入口

- [完整报告](report/MarketClash合作与竞争实验报告.docx)、[图表](report/figures/)、[结构化报告数据](report/experiment-data.json)。
- [原始方案](protocol/cooperation-competition-experiment-plan.md)：包含早期配置和后续扩展设想。
- [正式配置](configs/market_social_parallel.yaml)、[冻结 manifest](analysis/manifest.json)：实际执行以这些记录为准。
- [原始运行材料](artifacts/README.md)、[启动与分析命令](scripts/README.md)。
- [归档及来源清单](archive.json)：现存试跑、正式数据和对应容器镜像均备份。

运行实现对应提交 `92bb46e368ab778fc93c78a6a63f6f4dcf5035c8`；原始 `source-bundle/`
另存冻结时的市场与实验实现。依赖版本、镜像 ID、种子、起始程序和参考程序哈希在 manifest 中。
当前多资产分支改变了 runtime 内容，检查旧实验时使用归档源码；不修改 manifest 来绕过哈希检查。

本目录文档和结果是归档快照；旧 `docs/reports/`、`configs/experiments/` 和 `logs/` 路径保留。
