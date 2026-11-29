"""Run one disjoint shard with the already validated native agent protocol."""
import argparse
import os
from pathlib import Path

from codeclash.experiments.market_generalization.train import Scheduler


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--workers', type=int, required=True)
    p.add_argument('--sim-workers', type=int, required=True)
    p.add_argument('--model-concurrency', type=int, required=True)
    args = p.parse_args()
    # Auxiliary nodes use an SSH-encrypted tunnel. The real API key stays on
    # the primary node, and the upstream model/provider payload is unchanged.
    if os.environ.get('MARKETCLASH_LOCAL_RELAY'):
        from minisweagent.models.openrouter_model import OpenRouterModel
        original = OpenRouterModel.__init__

        def initialize(self, **kwargs):
            original(self, **kwargs)
            self._api_url = 'http://127.0.0.1:18089/api/v1/chat/completions'
            self._api_key = 'ssh-tunnel-only'

        OpenRouterModel.__init__ = initialize
    Scheduler(args.root, args.sim_workers, args.model_concurrency).run(args.workers)


if __name__ == '__main__':
    main()
