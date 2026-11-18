# 多资产实现与工程验证 · 2026-11-18

这是多资产功能的工程验证档案，没有运行新的 LLM 对照实验。
实现提交：`f54e78a9ec0243238fccc42e8da8da42e2f0955f`。

- 两个市场：`multi-pair-v1`（A ↔ B）、`multi-basket-v1`（A + B ↔ F）。
- 177 项相关测试通过，6 项原有可选 Docker 测试跳过；另行完成真实 Docker 验证。
- 三个单资产模拟日与旧实现的逐日 JSON 完全相同。
- 两个市场各 8 天 × 1,000 步，4 个固定参考程序共同运行；共 16 天账本守恒。
- 两个市场分别观察到 810 / 8,000 和 1,002 / 8,000 个存在可执行机会的时间步。
- C11 历史 13 版本重放未执行，原因是缺少其原始日志。

材料：[实施方案](protocol/marketclash-multi-asset-checklist-v2.1.md)、
[验收标准](protocol/multi-asset-validation-v1.md)、[详细结果](report/README.md)、
[启动命令](scripts/README.md)、[原始数据](artifacts/README.md)、[备份清单](archive.json)。

`configs/marketclash_multi.yaml` 是已经执行的 dummy 配置。
`configs/MarketClashMulti__deepseek.NOT-RUN.yaml` 是为后续实验准备的双模型配置，尚未执行。
现有原始日志、临时验证材料、实现源码和 `multi-v1` 容器镜像一同备份。
