"""Latent fundamental value of the traded asset.

Mean-reverting (discrete Ornstein-Uhlenbeck) process with Poisson-arriving jumps.
Values are floats in ticks; the long-run mean is drawn per trading day so that it
cannot be memorized across days.
"""

import random


class FundamentalValue:
    def __init__(
        self,
        rng: random.Random,
        *,
        mean_range: tuple[float, float] = (8_000.0, 12_000.0),
        kappa: float = 0.005,
        sigma: float = 2.0,
        jump_prob: float = 0.002,
        jump_sd: float = 60.0,
    ) -> None:
        self._rng = rng
        self.mean = rng.uniform(*mean_range)
        self.kappa = kappa
        self.sigma = sigma
        self.jump_prob = jump_prob
        """Per-step jump probability (Bernoulli approximation of a Poisson process)."""
        self.jump_sd = jump_sd
        self.value = self.mean
        self.n_jumps = 0

    def step(self) -> float:
        rng = self._rng
        self.value += self.kappa * (self.mean - self.value) + self.sigma * rng.gauss(0.0, 1.0)
        if rng.random() < self.jump_prob:
            self.value += rng.gauss(0.0, self.jump_sd)
            self.n_jumps += 1
        self.value = max(self.value, 1.0)
        return self.value
