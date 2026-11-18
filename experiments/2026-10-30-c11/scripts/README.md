# 历史复现要求

原始代码提交：`8bbcf3ea5cbcd07e37ad8a89be4e02cbb885c302`。
原始配置在本实验 `configs/`，其 SHA-256 应与 `report/run_manifest.txt` 相符。
旧工具位于归档源码的 `codeclash/arenas/marketclash/tools/`。

C11 的 13 版本重放需要恢复当时的程序版本和逐日数据。目前缺少这些材料，所以不能执行完整历史重放。
历史工具调用形式如下，`<original-progress-directory>` 不是已经恢复的目录：

```text
python codeclash/arenas/marketclash/tools/rankings.py   <original-progress-directory> --out <new-output-directory>
```

运行配置中的 `!include mini/default.yaml` 由原仓库配置加载器解析。
需要启动新实验时使用源码包中的原始 `configs/pvp/` 路径及独立输出目录；新运行不能补回原始轨迹。
源码包为 `source/source-8bbcf3e.tar.gz`。
