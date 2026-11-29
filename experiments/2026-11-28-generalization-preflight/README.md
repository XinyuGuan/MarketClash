# 泛化实验启动前检查

日期：2026-11-28。完成本机和两台服务器的 MarketClash 并行能力测试，没有调用模型或启动 LLM 开发实验。

- [服务器容量与排期](report/server-capacity.md)：新增 572 日、1,944,000 次决策，全部通过；服务器 16＋3 槽，17 市场混合吞吐合计 6.989 日／秒。
- [另外两台服务器 SSH 恢复后的读取记录](analysis/servers-recovered.json)：均已从本机成功登录；实际 4 核和 2 核。4 核机繁忙，2 核机空闲但无 Docker，尚未计入实测吞吐。
- [容量结果与复现命令](report/capacity.md)：48 个完整交易日，216,000 次程序决策；1/2/4 路结果一致，无错误或超时，推荐两个全局模拟槽。
- [原始计时与健康检查](analysis/capacity.json)、[硬件与 Docker 资源](analysis/host.json)。
- [实验执行列表](../../docs/plans/code-generalization-experiment-list.md)：GLM 替换 Gemini，新增 MiMo-V2.6-Flash；首批五模型四人组。
- `configs/design-current.json` 是当前快照：用户接受 mini-SWE-agent 2.x，主矩阵保留论文 15 轮／30 turns／$1 设置；新增 D41/K4/S5 的 R×T 网格，35 设置各 12 次。[当前预算校验](analysis/current-budget.json)核对网格 420 次及共享 12 次，全部正式研究去重后 816 次。`design-before-budget-grid.json`、`design-before-duration.json`、`design.json`、`design-native-standard.json`、`design-paper-standard.json` 及其预算记录保留为历史修订；CPU 测量没有重写。`artifacts/capacity/` 保存逐日原始模拟日志。
- [旧 mini 配置](configs/codeclash-paper-compatible-mini.yaml)及[来源记录](configs/codeclash-paper-compatible-mini.source.json)仅用于历史核查。当前执行使用[2.x 实验配置](../../configs/mini/market_generalization.yaml)，无需 1.x 兼容适配。
- `archive.json` 记录小文件的 SHA-256；这些是容量与工程证据，不是 LLM 泛化实验结果。

总计本机及服务器 620 个模拟日、2,160,000 次决策，全部通过。新建测试容器及服务器临时目录已清理，日志已取回本地。未修改 Colima 资源，未停止原有服务或用户应用。
