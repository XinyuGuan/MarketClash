"""Persist reservations before HTTP requests; never hide retries or unknown usage."""

from dataclasses import asdict, dataclass
from pathlib import Path

from .artifacts import atomic_json, read_json


class BudgetExhausted(Exception):
    pass


class UsageError(RuntimeError):
    pass


@dataclass(frozen=True)
class BudgetLimits:
    input_tokens: int = 100_000
    output_tokens: int = 8_000
    calls: int = 8
    per_call_output: int = 2048
    message_output: int = 512
    shell_seconds: float = 120
    command_seconds: float = 30

    def __post_init__(self):
        if any(v <= 0 for v in asdict(self).values()):
            raise ValueError("All budgets must be positive")
        if self.message_output > self.per_call_output:
            raise ValueError("Message budget cannot exceed per-call output")


class BudgetLedger:
    def __init__(self, path: Path, limits: BudgetLimits):
        self.path, self.limits = path, limits
        self.data = read_json(path) if path.exists() else {"limits": asdict(limits), "requests": [], "shell": []}
        if self.data["limits"] != asdict(limits):
            raise ValueError("Cannot change a running budget")

    def save(self):
        atomic_json(self.path, self.data)

    def totals(self):
        return {
            "input_tokens": sum(r["charged_input"] for r in self.data["requests"]),
            "output_tokens": sum(r["charged_output"] for r in self.data["requests"]),
            "calls": len(self.data["requests"]),
            "shell_seconds": sum(r["charged_seconds"] for r in self.data["shell"]),
            "shell_wall_seconds": sum(r.get("elapsed_seconds", r["charged_seconds"]) for r in self.data["shell"]),
            "uncertain_requests": sum(r["status"] != "settled" for r in self.data["requests"]),
        }

    def reserve(self, input_upper_bound: int, max_output: int) -> tuple[int, int]:
        total = self.totals()
        output = min(max_output, self.limits.per_call_output, self.limits.output_tokens - total["output_tokens"])
        if (
            input_upper_bound <= 0
            or output <= 0
            or total["calls"] >= self.limits.calls
            or total["input_tokens"] + input_upper_bound > self.limits.input_tokens
        ):
            raise BudgetExhausted("Round model budget exhausted")
        index = len(self.data["requests"])
        self.data["requests"].append(
            {
                "status": "reserved",
                "charged_input": input_upper_bound,
                "charged_output": output,
                "input_bound": input_upper_bound,
                "output_cap": output,
            }
        )
        self.save()
        return index, output

    def settle(self, index: int, usage: dict):
        row = self.data["requests"][index]
        if row["status"] != "reserved":
            raise UsageError("Request already reconciled")
        row["raw_usage"] = usage
        # OpenRouter chat usage includes cached input and reasoning in these totals.
        inp, out = usage.get("prompt_tokens"), usage.get("completion_tokens")
        if type(inp) is not int or type(out) is not int or min(inp, out) < 0:
            row["status"] = "invalid_usage"
            self.save()
            raise UsageError("Missing integer prompt_tokens / completion_tokens")
        row.update(status="settled", charged_input=inp, charged_output=out)
        if inp > row["input_bound"] or out > row["output_cap"]:
            row["status"] = "bound_violation"
            self.save()
            raise UsageError("Provider usage exceeded reservation; stop and calibrate before continuing")
        self.save()

    def fail(self, index: int, reason: str):
        self.data["requests"][index].update(status="unknown_usage", error=reason)
        self.save()  # Conservatively retain the full reservation, including output.

    def reserve_shell(self) -> tuple[int, float]:
        seconds = min(self.limits.command_seconds, self.limits.shell_seconds - self.totals()["shell_seconds"])
        if seconds <= 0:
            raise BudgetExhausted("Round shell budget exhausted")
        index = len(self.data["shell"])
        self.data["shell"].append({"charged_seconds": seconds, "status": "reserved"})
        self.save()
        return index, seconds

    def settle_shell(self, index: int, elapsed: float, returncode: int):
        row = self.data["shell"][index]
        row.update(
            charged_seconds=min(row["charged_seconds"], elapsed),
            elapsed_seconds=elapsed,
            status="settled",
            returncode=returncode,
        )
        self.save()
