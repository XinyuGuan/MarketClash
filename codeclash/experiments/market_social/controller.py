"""Sequential, one-candidate-per-agent controller, independent of PvP and Player."""

from dataclasses import asdict
from pathlib import Path

from .artifacts import Journal, atomic_json, exclusive, read_json
from .budget import BudgetLedger, BudgetLimits, UsageError
from .protocol import ACTORS, actor_order, decide, feedback


class Controller:
    def __init__(
        self,
        root: Path,
        store,
        runner,
        editor,
        *,
        starter: str,
        condition: str,
        block: int,
        days: dict,
        limits: BudgetLimits,
        experiment_id: str,
    ):
        self.root, self.store, self.runner, self.editor = root, store, runner, editor
        self.starter, self.condition, self.block, self.days, self.limits = starter, condition, block, days, limits
        self.identity = {
            "experiment_id": experiment_id,
            "condition": condition,
            "block": block,
            "starter": starter,
            "days": days,
            "budget": asdict(limits),
        }
        self.journal = Journal(root / "phases")

    def run(self):
        with exclusive(self.root):
            identity = self.root / "identity.json"
            if identity.exists() and read_json(identity) != self.identity:
                raise ValueError("Run configuration differs from checkpoint")
            atomic_json(identity, self.identity)
            complete = self.root / "development.json"
            if complete.exists():
                result = read_json(complete)
                for snapshot in result["final"].values():
                    self.store.path(snapshot)
                return result
            pair = dict.fromkeys(ACTORS, self.starter)
            history, rounds = [], []
            for round_id in range(1, len(self.days) + 1):
                prefix = f"r{round_id}"
                seeds = self.days[str(round_id)]
                initial = self.journal.once(f"{prefix}-baseline", lambda: self.runner.evaluate(pair, seeds))
                budgets = {a: BudgetLedger(self.root / prefix / f"{a}-budget.json", self.limits) for a in ACTORS}
                for ledger in budgets.values():
                    if any(r["status"] in ("invalid_usage", "bound_violation") for r in ledger.data["requests"]):
                        raise UsageError("Cannot resume a run with a provider usage violation")
                context = {
                    "round": round_id,
                    "condition": self.condition,
                    "baseline": feedback(initial),
                    "history": list(history),
                    "budget": asdict(self.limits),
                }
                # Both message contexts use the same round-start pair and history; delivery happens later.
                messages = {}
                for actor in ACTORS:
                    work = self.root / prefix / f"{actor}-message"
                    messages[actor] = self.journal.once(
                        f"{prefix}-{actor}-message",
                        lambda a=actor, w=work: self.editor.message(a, dict(pair), context, budgets[a], w),
                        recover=lambda a=actor, w=work: self.editor.recover_message(w, budgets[a]),
                    )

                def slot_record(name, result, skipped=""):
                    return {
                        "slot": name,
                        "result": result["cache_key"] if result else None,
                        "skipped": skipped,
                        "cache_hit": result.get("cache_hit", False) if result else False,
                        "executed_days": result.get("executed_days", len(seeds)) if result else 0,
                    }

                decisions, slots = [], [slot_record("initial", initial)]
                for turn, actor in enumerate(actor_order(self.block, round_id)):
                    base = dict(pair)
                    old = (
                        initial
                        if turn == 0
                        else self.journal.once(f"{prefix}-second-baseline", lambda: self.runner.evaluate(base, seeds))
                    )
                    if turn:
                        slots.append(slot_record("second_baseline", old))
                    work = self.root / prefix / f"{actor}-edit"
                    edit_context = {
                        **context,
                        "baseline": feedback(old),
                        "messages": messages,
                        "history": list(history),
                    }
                    candidate = self.journal.once(
                        f"{prefix}-{actor}-candidate",
                        lambda: self.editor.propose(actor, base, edit_context, budgets[actor], work),
                        recover=lambda: self.editor.recover_proposal(work, budgets[actor]),
                    )
                    invalid = candidate["invalid"]
                    if not invalid:
                        invalid = self.journal.once(
                            f"{prefix}-{actor}-validate", lambda: self.runner.validate(candidate["snapshot"])
                        )
                    trial = {**base, actor: candidate["snapshot"]}
                    new = (
                        None
                        if invalid
                        else self.journal.once(f"{prefix}-{actor}-trial", lambda: self.runner.evaluate(trial, seeds))
                    )
                    slots.append(slot_record(f"{actor}_trial", new, invalid))
                    decision = {
                        "actor": actor,
                        "candidate": candidate,
                        "base": base,
                        **decide(self.condition, actor, old, new, invalid=invalid),
                    }
                    if decision["accepted"]:
                        pair = trial
                    decision["next"] = dict(pair)
                    atomic_json(self.root / prefix / f"{actor}-decision.json", decision)
                    atomic_json(self.root / "accepted.json", {"round": round_id, "actor": actor, "pair": pair})
                    decisions.append(decision)
                    history.append(
                        {
                            "round": round_id,
                            "actor": actor,
                            "accepted": decision["accepted"],
                            "reason": decision["reason"],
                            "baseline": feedback(old),
                            "candidate": feedback(new) if new else None,
                        }
                    )
                for ledger in budgets.values():
                    ledger.save()
                record = {
                    "round": round_id,
                    "order": list(actor_order(self.block, round_id)),
                    "messages": messages,
                    "decisions": decisions,
                    "slots": slots,
                    "accepted": dict(pair),
                    "budgets": {a: b.totals() for a, b in budgets.items()},
                    "executed_days": sum(s["executed_days"] for s in slots),
                    "cache_hits": sum(s["cache_hit"] for s in slots),
                }
                if len(slots) != 4:
                    raise RuntimeError("Expected exactly four logical evaluation slots")
                atomic_json(self.root / prefix / "round.json", record)
                rounds.append(record)
            result = {
                **self.identity,
                "final": pair,
                "rounds": rounds,
                "submissions": 2 * len(rounds),
                "logical_evaluation_slots": 4 * len(rounds),
            }
            atomic_json(complete, result)
            return result
