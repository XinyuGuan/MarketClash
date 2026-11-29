import logging
import os
import traceback
from collections.abc import Callable

from minisweagent.agents.default import AgentConfig, DefaultAgent
from minisweagent.environments.docker import DockerEnvironment
from minisweagent.exceptions import LimitsExceeded
from minisweagent.models import Model, get_model

from codeclash import REPO_DIR
from codeclash.agents.player import Player
from codeclash.agents.utils import GameContext
from codeclash.utils.environment import copy_to_container
from codeclash.utils.internet_control import turn_off_internet, turn_on_internet

os.environ["MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT"] = "90"
os.environ["LITELLM_MODEL_REGISTRY_PATH"] = str(
    (REPO_DIR / "configs" / "mini" / "litellm_custom_model_config.yaml").resolve()
)


class ContextWindowExceeded(Exception):
    """The prompt no longer fits the model's context window, so no retry can succeed."""


def is_context_overflow(e: Exception) -> bool:
    message = str(e).lower()
    return (
        isinstance(e, ContextWindowExceeded)
        or "maximum context length" in message
        or type(e).__name__ == "ContextWindowExceededError"
        or "total text input size exceeds 8 mb" in message
        or ("accepts at most" in message and "combined input and output tokens" in message
            and "please reduce" in message)
    )


def stop_retrying_on_context_overflow(model: Model) -> None:
    """Make a context overflow abort the model's retries (by default 90 attempts, about 85 minutes)."""
    if not hasattr(model, "_query") or not hasattr(model, "abort_exceptions"):
        return
    query = model._query

    def _query(*args, **kwargs):
        try:
            return query(*args, **kwargs)
        except Exception as e:
            if is_context_overflow(e):
                raise ContextWindowExceeded(str(e)) from e
            raise

    model._query = _query
    model.abort_exceptions = [*model.abort_exceptions, ContextWindowExceeded]


class ClashAgent(DefaultAgent):
    """`DefaultAgent` from mini-SWE-agent (https://github.com/SWE-agent/mini-swe-agent)
    with per-player debug logging. A prompt that outgrows the model's context window ends the
    agent's turn, like the step limit, instead of the tournament."""

    def __init__(
        self,
        model: Model,
        env: DockerEnvironment,
        *,
        logger: logging.Logger,
        config_class: Callable = AgentConfig,
        **kwargs,
    ):
        super().__init__(model, env, config_class=config_class, **kwargs)
        self.logger = logger
        stop_retrying_on_context_overflow(model)

    def query(self) -> dict:
        try:
            return super().query()
        except Exception as e:
            if not is_context_overflow(e):
                raise
            self.logger.critical(f"Agent turn ended, the prompt no longer fits the context window: {e}")
            exit_message = {
                "role": "exit",
                "content": "ContextWindowExceeded",
                "extra": {"exit_status": "ContextWindowExceeded", "submission": ""},
            }
            raise LimitsExceeded(exit_message) from e

    def add_messages(self, *messages: dict) -> list[dict]:
        result = super().add_messages(*messages)
        for m in messages:
            self.logger.debug(f"[{m.get('role')}] {m.get('content')}", extra={"highlighter": None})
        return result


class MiniSWEAgent(Player):
    """Player with agentic code editing capabilities"""

    def __init__(self, config: dict, environment: DockerEnvironment, game_context: GameContext):
        super().__init__(config, environment=environment, game_context=game_context)

    def run(self):
        model = get_model(config=self.config["config"]["model"])
        self.agent = ClashAgent(
            model=model,
            env=self.environment,
            logger=self.logger,
            **self.config["config"]["agent"],
        )
        # Disable the container's internet DURING the agent's editing turn so it can't look up
        # solutions online (setup fetch + post-round push happen outside run(), with net on).
        # Composes with Player._isolate_git (which removes opponent branches). Default on.
        no_internet = self.config.get("no_internet", True)
        if no_internet:
            try:
                turn_off_internet(self.environment)
            except Exception as e:
                self.logger.critical(f"FAILED to disable internet — agent runs WITH network: {e}")
                no_internet = False  # nothing to restore later
        exit_status = None
        exc_message = None
        try:
            result = self.agent.run(task="", **self.game_context.to_template_vars())
            exit_status = result.get("exit_status", "")
        except Exception as e:
            exit_status = str(e)
            exc_message = traceback.format_exc()
            self.logger.critical(exc_message)
        finally:
            if no_internet:
                try:
                    turn_on_internet(self.environment)
                except Exception as e:
                    self.logger.error(f"Failed to restore internet after agent turn: {e}")
            traj_path = (
                self.game_context.log_local
                / "players"
                / self.name
                / f"{self.name}_r{self.game_context.round}.traj.json"
            )
            self.agent.save(traj_path)
            copy_to_container(
                self.environment,
                traj_path,
                self.game_context.log_env / "edits" / traj_path.name,
            )
            self._metadata["agent_stats"][self.game_context.round] = {
                "exit_status": exit_status,
                "cost": self.agent.cost,
                "api_calls": self.agent.n_calls,
            }
        if exit_status.lower().strip() not in ["", "submitted", "limitsexceeded"] and exc_message is not None:
            raise RuntimeError(f"Agent {self.name} failed with exit status: {exit_status} and exception: {exc_message}")
