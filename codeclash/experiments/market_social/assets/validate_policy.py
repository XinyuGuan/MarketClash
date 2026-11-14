"""One public interface probe, executed in the trusted container as a separate bot UID."""

import json
import sys
import time
from pathlib import Path

from market.sandbox import PolicyController

OBSERVATION = {
    "step": 0,
    "n_steps": 1000,
    "best_bid": 9995,
    "best_ask": 10005,
    "bids": [[9995, 10]],
    "asks": [[10005, 10]],
    "last_price": 10000,
    "trades": [],
    "position": 0,
    "cash": 0,
    "open_orders": [],
    "fills": [],
    "limits": {"max_position": 50, "max_order_qty": 10, "max_orders_per_step": 10, "max_open_orders": 20},
}


def structure(actions):
    if not isinstance(actions, list):
        return False
    for action in actions:
        if not isinstance(action, dict) or action.get("type") not in ("limit", "market", "cancel", "cancel_all"):
            return False
        if action["type"] in ("limit", "market"):
            if action.get("side") not in ("buy", "sell") or type(action.get("qty")) is not int or action["qty"] <= 0:
                return False
        if action["type"] == "limit":
            if type(action.get("price")) is not int or action["price"] <= 0:
                return False
            if "ioc" in action and type(action["ioc"]) is not bool:
                return False
        if action["type"] == "cancel" and type(action.get("order_id")) is not int:
            return False
    return True


def main():
    policy, output, timeout = sys.argv[1:]
    controller = PolicyController("probe", policy, seed=0, timeout=float(timeout), max_errors=1, startup_timeout=20)
    try:
        controller.send(OBSERVATION, 0)
        actions = controller.receive(time.monotonic() + float(timeout), 0)
        valid = not controller.errors and not controller.disabled and structure(actions)
        Path(output).write_text(json.dumps({"invalid": "" if valid else "interface_probe_failed"}))
    finally:
        controller.close()


if __name__ == "__main__":
    main()
