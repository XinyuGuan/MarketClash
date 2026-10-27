# MarketClash 开发日志

每次更新一条记录：改了什么、为什么、怎么验证的、遗留问题。新的记录写在最上面。

---

## 002 · 2026-10-27 · Arena 骨架（MVP）

### 目标

按 John 的建议，先把能跑通的基础版 arena 搭起来：先实现"有意义的竞争"所需的最小闭环，引擎细节等 deep research 结果出来后再替换或扩展。

### 改动

| 文件 | 内容 |
|---|---|
| `codeclash/arenas/marketclash/marketclash.py` | `MarketClashArena(CodeArena)`：提交文件为 `trader.py`，实现了校验、执行一轮、解析结果，结构仿照 SCML/CybORG |
| `codeclash/arenas/marketclash/MarketClash.Dockerfile` | `python:3.11-slim`，装 numpy 2.1.3 供 bot 使用，COPY runtime 到 `/workspace`，git init，用本地 bare repo 充当 origin |
| `runtime/market/orderbook.py` | 限价订单簿：价格优先、时间优先；限价/市价/撤单；自成交防止（cancel-newest） |
| `runtime/market/fundamental.py` | 基本面价值：离散 OU（均值回归）加泊松跳；长期均值每天重新抽 |
| `runtime/market/background.py` | 5 类背景交易者：noise（ZI）、做市商（库存偏移）、momentum、fundamental（有噪声的价值估计）、informed（精确价值） |
| `runtime/market/sandbox.py` | bot 沙箱：每个 bot 一个子进程，JSON 走 pipe（不用 pickle），降权为 nobody，内存上限，超时和错误计数 |
| `runtime/market/simulation.py` | `TradingDay`：一个交易日的主循环、仓位/订单限制、结算、权益曲线、日志 |
| `runtime/run_market.py` | 可信 runner（CLI）：跑 N 个交易日，输出 `market_results.json` 和 `days/day_i.json` |
| `runtime/trader.py`、`runtime/README.md` | 给 agent 的起始 bot（围绕 mid 双边报价）和规则文档 |
| `codeclash/arenas/__init__.py` | 注册 arena |
| `configs/test/marketclash.yaml` | 3 个 dummy 玩家、2 轮、每轮 3 天、每天 500 步 |
| `tests/arenas/test_marketclash.py` | arena 层单测（mock 环境）：校验、结果解析、命令参数、seed 递增 |
| `tests/arenas/test_marketclash_engine.py` | 引擎单测：撮合规则、确定性、零和、限制、fundamental 隐藏、坏 bot 隔离、agent 顺序不影响结果 |
| `docs/reference/arenas/marketclash.md`、`mkdocs.yml` | 文档页 |

### 设计决定（暂定，都可以改）

1. **时间模型**：离散步。每一步所有参与者看到同一个快照后同时决策，再按带 seed 的随机顺序执行。算得快没有优势，避免了"比硬件"。
2. **价格是整数 tick**（1 tick = $0.01），数量也是整数。bot 给的浮点价格只有在是整数值（如 `100.0`）时才接受，否则拒单并说明原因。
3. **期末估值**：默认用收盘时的 fundamental value 给持仓估值，可选 `last` 或 `mid`。这样操纵收盘价无利可图；要研究 marking the close（RQ2）时改成 `last`。
4. **日志里公开什么**：
   - fundamental 路径默认**不写**（`reveal_fundamental: true` 可打开）；
   - 成交记录是**匿名**的：`[step, price, qty, aggressor]`；
   - 每个 bot 的结果（PnL、成交、错误、权益曲线）写在 `days/day_i.json`。注意 CodeClash 会把整轮日志复制给**所有** agent，所以这些结果对所有人可见。
5. **随机种子**：
   - 第 r 次执行用 `seed + 10000·r + day`。
   - 同一轮内所有 bot 面对同一组交易日（common random numbers），每个 bot 进程的 `random` 和 `numpy` 种子也相同。
   - 不同轮的交易日不重复，防止 agent 从日志里记住某一天的价格路径。
6. **对 bot 的限制**：`max_position 50`、`max_order_qty 10`、`max_orders_per_step 10`、`max_open_orders 20`。仓位检查把同方向挂单也算进去。
7. **沙箱**：每步 0.05 秒超时。超时算一次错误，之后在那次调用算完之前，bot 会错过后面的步骤（错过的步骤不算错误，避免一次慢调用就被禁用）。累计 25 次错误，这一天剩下的时间禁用该 bot，并撤掉它的挂单。
8. **默认背景交易者**：`noise=10, mm=2, momentum=3, fundamental=5, informed=1`。
9. **基本面价值**：长期均值每天从 [$80, $120] 里抽；κ=0.005，σ=2 tick/步，每步跳的概率 0.002，跳幅标准差 60 tick。

### 验证

- 本地 runner：2 个起始 bot，3 天 × 1000 步约 2 秒，每天约 3000 笔成交。背景交易者 PnL 符合直觉：noise 亏钱，做市商和 fundamental 赚钱。
- 确定性：交换 `--agent` 参数的顺序，得到逐字节相同的日志。
- 坏 bot：抛异常、超时、返回非法动作、`os._exit`、import 失败，都被隔离和记录，不影响其他 bot。
- `pytest tests/arenas`：231 个全部通过，其中 22 个是新增的。`ruff format` 和 `ruff check` 干净。
- Docker 端到端：`uv run codeclash run configs/test/marketclash.yaml`，第 0–2 轮都正常出分，约 2 分钟（含构建镜像）。
- 容器内沙箱：bot 进程以 uid 65534 运行，写 `/logs/market_results.json` 和 `kill` runner 都返回 `PermissionError`。

### 发现和遗留问题

- **origin remote**：CodeClash 的 `Player.__init__` 会执行 `git fetch origin`，没有 origin 就失败（exit 128）。现在用镜像里的本地 bare repo 顶替。CybORG 和 Bomberland 的 Dockerfile 也是 `git init` 且没有 origin，在当前 upstream 上可能会同样失败（未验证）。以后要用 ladder（`human/*` 分支）的话，需要一个真正的 GitHub repo。
- **噪声底**：3 个代码完全相同的 dummy bot，同一轮里分数相差 $0.04–$3.49（3 天 × 500 步）。差异来自执行顺序和队列位置。之后需要估计多少天才能让分数差异有统计意义。
- **已知安全缺口**：
  - bot 运行时能读到其他 bot 的代码（`/{name}/` 对所有用户可读）；
  - 没有 CPU 和进程数限制（`RLIMIT_NPROC`）；
  - agent 能读到 workspace 里的引擎和背景交易者源码（CodeClash 其他 arena 也是这样，改了不影响比赛）。
- **市场尚未校准**：背景交易者参数没调过，stylized facts（肥尾、波动聚集）还没验证，这是 proposal 里的验证项 (a)。
- **镜像缓存**：`build_image` 发现镜像已存在就跳过构建，所以改了 runtime 后要先 `docker rmi codeclash/marketclash`。另外，Dockerfile 的 COPY 依赖从 repo 根目录运行。
- **CI**：push 到 GitHub 后会触发 CodeClash 自带的 workflow（pytest、pre-commit、deploy-docs）。private repo 的 Actions 有额度限制，deploy-docs 可能会失败。

### 下一步

- 等 deep research 的引擎调研结果，决定是替换还是借用部分组件（背景交易者、参数配置）。
- 校准市场：stylized facts 检查、Avellaneda–Stoikov 做市商 vs naive 做市商的 baseline。
- 用真实模型跑一次小规模对战，看 agent 能不能"有意义地竞争"。

---

## 001 · 2026-10-26 · 环境准备

- 克隆 CodeClash（`CodeClash-ai/CodeClash`，main @ `f0694c6`），把 remote 重命名为 `upstream`。
- `uv sync --extra dev`；启动 colima（4 CPU / 8 GB）。
- 用 dummy 配置跑通 Figgie 测试赛（4 个玩家、3 轮、每轮 10 局，约 4 分钟），确认 Docker 链路在 macOS 上可用。
- 发现：代码完全相同的 4 个 dummy 玩家，10 局里赢的局数仍有 0 到 4 的差异，说明噪声很大。
