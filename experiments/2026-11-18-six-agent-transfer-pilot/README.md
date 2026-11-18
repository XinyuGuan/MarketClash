# 六 agent 终端式开发：未完成的启动尝试

此目录保存四 agent 直接代码提交实验之前的两次启动记录，**不作为有效竞争训练结果**。

1. `artifacts/attempt-1/`：原生终端接口未限制工具返回；一名 agent 读取过大日志，发生上下文溢出。
2. `artifacts/tournament/`：统一限制返回长度并缩小查询预算；已检查的提交没有修改交易程序。
   在完成有效竞争轮前中止。

所有现存配置、轨迹和日志均保留。当前有效实验是
[四 agent 直接代码提交实验](../2026-11-18-four-agent-direct-pilot/README.md)。

原始记录备份在[实验 Release](https://github.com/XinyuGuan/MarketClash/releases/tag/experiment-four-agent-pilot-20261118)，
文件名、大小和校验值见 `archive.json`。解压数据包后恢复 `artifacts/`；这些失败尝试没有有效的最终评分。
