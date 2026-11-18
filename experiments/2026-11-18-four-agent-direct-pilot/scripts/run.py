import ast
import hashlib
import json
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
STUDY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "codeclash/arenas/marketclash/tools"))
from evaluate import Scenario

from codeclash.experiments.market_social.budget import BudgetLedger, BudgetLimits
from codeclash.experiments.market_social.editor import OpenRouterClient

ARENA = ROOT / "codeclash/arenas/marketclash"
NAMES = ["v4-1", "v4-2", "v41-1", "v41-2"]
MODELS = {n: "deepseek/deepseek-v4.1-flash" if n.startswith("v41") else "deepseek/deepseek-v4-flash" for n in NAMES}
RULES = (ARENA / "runtime/multi/README.md").read_text()
PARAMS = json.loads((ARENA / "markets/multi-pair-v2.json").read_text())
SYSTEM = """You are an independent coding agent in a competitive trading-program tournament. Return exactly one JSON object with keys code (the complete runnable Python trader.py source) and summary (brief strategy/change explanation). No shell commands, tool calls or Markdown fences. Implement on_step(obs), using Python standard library only. Your objective is to maximize your own mean daily PnL and finish ahead of the other three programs. Use only public observations; do not access files, environment, network, private state or other processes. Each round your code competes against the others, then you receive actual scores and can revise it. Read symbols and conversion contracts from observations so the program supports varying assets. Write a complete program NOW; do not ask for files or tools. The reference strategies are not supplied."""


def save(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, indent=2) + "\n")


def transport(url, **kwargs):
    kwargs["timeout"] = 45
    return requests.post(url, **kwargs)


def edit(name, r, previous, feedback):
    work = STUDY / f"artifacts/model_calls/r{r}/{name}"
    work.mkdir(parents=True, exist_ok=True)
    ledger = BudgetLedger(
        work / "budget.json", BudgetLimits(input_tokens=200000, output_tokens=16000, calls=4, per_call_output=8000)
    )
    client = OpenRouterClient(
        {
            "provider": "openrouter",
            "name": MODELS[name],
            "attempts": 2,
            "kwargs": {
                "temperature": 0.7,
                "reasoning": {"enabled": False},
                "response_format": {"type": "json_object"},
                "provider": {"only": ["deepinfra/fp8"], "allow_fallbacks": False},
            },
        },
        ledger,
        work / "requests",
        transport=transport,
    )
    msgs = [
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "agent": name,
                    "round": r,
                    "rounds": 3,
                    "public_rules": RULES,
                    "development_market": PARAMS,
                    "development_days": 16,
                    "steps": 1000,
                    "current_code": previous,
                    "previous_round_feedback": feedback,
                }
            ),
        },
    ]
    code = previous
    status = "failed"
    summary = ""
    for _attempt in range(2):
        try:
            answer = client.complete(msgs, 8000)
            msgs.append({"role": "assistant", "content": answer["content"]})
            data = json.loads(answer["content"])
            candidate = data["code"]
            tree = ast.parse(candidate)
            if (
                not isinstance(candidate, str)
                or len(candidate) > 60000
                or not any(isinstance(n, ast.FunctionDef) and n.name == "on_step" for n in tree.body)
            ):
                raise ValueError("Need a complete on_step function")
            code = candidate
            summary = str(data.get("summary", ""))
            status = "submitted"
            break
        except Exception as exc:
            msgs.append(
                {
                    "role": "user",
                    "content": f"Submission failed: {type(exc).__name__}: {str(exc)[:500]}. Return valid JSON with complete Python code.",
                }
            )
    cost = 0
    for p in (work / "requests").glob("response-*.json"):
        cost += json.loads(p.read_text()).get("usage", {}).get("cost", 0) or 0
    info = {
        "agent_type": "direct-code-submission",
        "exit_status": status,
        "model": MODELS[name],
        "model_stats": {
            "instance_cost": cost,
            "api_calls": sum(x["status"] == "settled" for x in ledger.data["requests"]),
        },
    }
    save(
        STUDY / f"artifacts/tournament/run/players/{name}/{name}_r{r}.traj.json",
        {"info": info, "messages": msgs, "summary": summary},
    )
    print(f"CODE r{r} {name}: {status}, {len(code)} chars", flush=True)
    return name, code, summary, status


def simulate(out, jobs, versions):
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(versions, out / "versions", dirs_exist_ok=True)
    save(out / "jobs.json", jobs)
    subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "-v",
            f"{ARENA}:/root/marketclash:ro",
            "-v",
            f"{STUDY}:/root/experiment",
            "codeclash/marketclash:multi-v2",
            "python",
            "/root/experiment/scripts/worker.py",
            f"/root/experiment/{out.relative_to(STUDY)}",
        ],
        check=True,
    )
    return list(json.loads((out / "results.json").read_text()).values())


def main():
    if (STUDY / "artifacts/start.json").exists():
        raise SystemExit(
            "This study already contains a run. Use a fresh study directory; do not overwrite frozen results."
        )
    load_dotenv(ROOT / ".env", override=True)
    started = time.time()
    core = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    save(STUDY / "artifacts/start.json", {"started_epoch": started, "source_commit": core})
    current = {n: (ARENA / "runtime/multi/trader.py").read_text() for n in NAMES}
    feedback = {}
    versions = []
    sources = STUDY / "artifacts/programs"
    metadata = {"round_stats": {}, "models": MODELS, "method": "direct code submission"}
    for n in NAMES:
        p = sources / n / "r0/trader.py"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(current[n])
        versions.append({"player": n, "round": 0, "fingerprint": hashlib.sha256(current[n].encode()).hexdigest()})
    for r in range(1, 4):
        with ThreadPoolExecutor(4) as pool:
            outputs = list(pool.map(lambda n: edit(n, r, current[n], feedback), NAMES))
        for n, code, summary, _status in outputs:
            current[n] = code
            p = sources / n / f"r{r}/trader.py"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(code)
            (p.parent / "strategy.txt").write_text(summary)
            versions.append({"player": n, "round": r, "fingerprint": hashlib.sha256(code.encode()).hexdigest()})
        scenario = asdict(Scenario(steps=1000, market_params=json.dumps(PARAMS), rng_mode="keyed_v1"))
        job = {
            "kind": "development",
            "player": "all",
            "round": r,
            "market": "multi-pair-v2-1000",
            "days": 16,
            "seed": 73000000 + r * 1000,
            "scenario": scenario,
            "agents": {n: f"versions/{n}/r{r}/trader.py" for n in NAMES},
        }
        results = simulate(STUDY / f"artifacts/development/r{r}", [job], sources)[0]["days"]
        feedback = {
            n: {
                "mean_pnl": sum(d["bots"][n]["pnl"] for d in results) / len(results),
                **{
                    k: sum(d["bots"][n][k] for d in results)
                    for k in ["errors", "timeouts", "orders", "fills", "conversions", "rejected", "decisions"]
                },
            }
            for n in NAMES
        }
        metadata["round_stats"][str(r)] = {"details": [json.dumps({"player": n, **feedback[n]}) for n in NAMES]}
        save(STUDY / "artifacts/tournament/run/metadata.json", metadata)
        save(STUDY / f"analysis/round-{r}.json", feedback)
        print("SCORES", r, json.dumps(feedback), flush=True)
    save(STUDY / "artifacts/training-finished.json", {"elapsed_seconds": time.time() - started})
    save(STUDY / "artifacts/evaluation/versions.json", versions)
    jobs = []
    for market, steps in [
        ("multi-pair-v2", 1000),
        ("multi-basket-v2", 1000),
        ("multi-pair-v2", 500),
        ("multi-basket-v2", 500),
    ]:
        params = json.loads((ARENA / f"markets/{market}.json").read_text())
        scenario = asdict(Scenario(steps=steps, market_params=json.dumps(params), rng_mode="keyed_v1"))
        for n in NAMES:
            jobs.append(
                {
                    "kind": "transfer",
                    "player": n,
                    "round": 3,
                    "market": f"{market}-{steps}",
                    "days": 32,
                    "seed": 74000000,
                    "scenario": scenario,
                    "agents": {"bot": f"versions/{n}/r3/trader.py"},
                }
            )
    simulate(STUDY / "artifacts/evaluation", jobs, sources)
    save(STUDY / "artifacts/evaluation-finished.json", {"elapsed_total_seconds": time.time() - started})
    print("COMPLETE", time.time() - started, flush=True)


if __name__ == "__main__":
    main()
