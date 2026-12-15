"""
ToolCalc: a tiny but *genuinely agentic* RL environment.

The agent must reach a hidden target number using tools, then submit.

  - It does NOT see the target at the start. It has to call the `peek` tool
    (information gathering) to learn it.
  - It changes its working value with tools: `inc` (+1), `dec` (-1), `dbl` (x2).
  - It must decide *when to stop* by calling `submit`.
  - Reward is binary and verifiable: 1.0 if submitted value == target, else 0.0.
    (Same shape as RLVR rewards for LLMs: a checker, not a learned reward model.)

Episode ends on `submit` or after `max_steps` tool calls (reward 0).

This mirrors the agentic-LLM loop exactly:
    observation -> policy picks a tool call -> environment executes it ->
    tool result is appended to the context -> ... -> final answer -> verifier.
"""
from dataclasses import dataclass
import numpy as np

ACTIONS = ["peek", "inc", "dec", "dbl", "submit"]
PEEK, INC, DEC, DBL, SUBMIT = range(len(ACTIONS))


@dataclass
class EnvConfig:
    max_value: int = 31      # working value is clipped to [0, max_value]
    target_lo: int = 2
    target_hi: int = 24      # inclusive
    start_hi: int = 3        # start value sampled from [0, start_hi]
    max_steps: int = 12


class ToolCalcEnv:
    def __init__(self, cfg: EnvConfig = EnvConfig(), seed: int | None = None):
        self.cfg = cfg
        self.rng = np.random.default_rng(seed)
        self.obs_dim = 2 * (cfg.max_value + 1) + 1 + (cfg.max_steps + 1)
        self.n_actions = len(ACTIONS)

    def reset(self, target: int | None = None, start: int | None = None):
        c = self.cfg
        self.target = int(self.rng.integers(c.target_lo, c.target_hi + 1)) if target is None else target
        self.value = int(self.rng.integers(0, c.start_hi + 1)) if start is None else start
        self.known_target = False
        self.t = 0
        self.trace = []
        return self._obs()

    def _obs(self):
        """What the agent sees: its value, the target ONLY if peeked, and the step count."""
        c = self.cfg
        o = np.zeros(self.obs_dim, dtype=np.float32)
        o[self.value] = 1.0
        if self.known_target:
            o[c.max_value + 1 + self.target] = 1.0
        else:
            o[2 * (c.max_value + 1)] = 1.0          # "target unknown" flag
        o[2 * (c.max_value + 1) + 1 + self.t] = 1.0
        return o

    def step(self, a: int):
        c = self.cfg
        self.t += 1
        self.trace.append(ACTIONS[a])
        reward, done = 0.0, False
        if a == PEEK:
            self.known_target = True
        elif a == INC:
            self.value = min(self.value + 1, c.max_value)
        elif a == DEC:
            self.value = max(self.value - 1, 0)
        elif a == DBL:
            self.value = min(self.value * 2, c.max_value)
        elif a == SUBMIT:
            done = True
            reward = 1.0 if self.value == self.target else 0.0
        if self.t >= c.max_steps and not done:
            done = True                                 # ran out of budget: reward 0
        return self._obs(), reward, done
