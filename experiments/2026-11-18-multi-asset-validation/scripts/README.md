# 验证命令

完整命令和参数见[验证报告](../report/README.md#commands)。从源码提交 `f54e78a` 的仓库根目录执行。
恢复镜像时使用 `docker load`，或按该提交的 Dockerfile 构建 `codeclash/marketclash:multi-v1`。

```bash
.venv/bin/python -m pytest tests/arenas/test_marketclash*.py tests/experiments -q
.venv/bin/codeclash run configs/test/marketclash_multi.yaml --cleanup   --output-dir logs/market-multi-docker-smoke-replay
.venv/bin/python codeclash/arenas/marketclash/tools/multi_asset_check.py   --market multi-pair-v1 --out logs/market-multi-check-replay/pair
.venv/bin/python codeclash/arenas/marketclash/tools/multi_asset_check.py   --market multi-basket-v1 --out logs/market-multi-check-replay/basket
```

使用新的输出目录保留历史验证结果。以上命令不调用 LLM。
源码包为 `source/source-f54e78a.tar.gz`，其中保留代码、测试和依赖锁文件。
