# 原始验证材料

- `market-check` → `logs/market-multi-check`：两个市场各 8 个模拟日、逐日结果和检查摘要。
- `tournament-smoke` → `logs/market-multi-docker-smoke`：真实 Docker 中的 dummy tournament。
- `verification/`：从临时目录保存的测试、镜像构建、容器验证和单资产逐日回归材料。

前两个入口为相对符号链接；数据包保留旧路径，恢复后链接自动生效。
`verification/` 不进入 Git，但包含在数据备份及逐文件校验清单中。
