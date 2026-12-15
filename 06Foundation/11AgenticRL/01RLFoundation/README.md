# Step 1: RL foundations on an agentic environment

**Goal:** implement the policy-gradient algorithms used in LLM agentic RL (REINFORCE, GRPO, and GRPO with PPO clipping and KL) from scratch, on an environment small enough to train on a laptop CPU in minutes. Every concept here carries over directly to Steps 2–4.

**Cost:** 0 CAD (CPU only, about 15 minutes for the full comparison).

## 1. Why start with a toy environment?

LLM agentic RL has two parts: **the algorithm** (how a reward becomes a gradient) and **the system** (how to generate thousands of long, multi-turn rollouts quickly). Steps 2–4 are mostly about the system. If you don't understand the algorithm first, a GPU run that fails just looks like noise. Here the whole loop fits in about 200 lines of code, so you can read all of it.

## 2. The environment: `ToolCalc`

`tool_env.py` is built to have the three properties that make a task *agentic*, rather than plain classification:

| Property | In ToolCalc | In an LLM agent |
|:--|:--|:--|
| **Partial observability / information gathering** | Target is hidden until the agent calls `peek` | Agent must call search / read_file / run tests to learn what it needs |
| **Multi-step tool use** | `inc` (+1), `dec` (−1), `dbl` (×2) change a working value | Python sandbox, shell, browser, API calls |
| **Deciding when to stop** | Agent must call `submit`; budget of 12 calls | Agent emits a final answer / ends the episode |
| **Verifiable outcome reward** | 1 if submitted value == target, else 0 | Unit tests pass, exact-match answer, checker script |

The reward is **sparse** (it arrives only at the end), **binary** and **verifiable**. It is not a learned reward model. This is the RLVR (RL with Verifiable Rewards) setting used by DeepSeek-R1-style training and most current agentic RL work.

A random policy succeeds about 1–2% of the time. The good policy is not obvious: for target 23 from 0, `peek, inc, dbl, inc, dbl, dbl, dec, submit` (0→1→2→3→6→12→24→23) works within budget. Simply calling `inc` 23 times does not fit in 12 calls.

## 3. The math, in the form used for LLMs

### 3.1 Objective and policy gradient

A policy $\pi_\theta(a \mid s)$ generates a trajectory $\tau = (s_0, a_0, s_1, a_1, \dots, s_T)$ and receives return $R(\tau)$. We maximize

$$J(\theta) = \mathbb{E}_{\tau \sim \pi_\theta}[R(\tau)].$$

The policy-gradient theorem (log-derivative trick) gives

$$\nabla_\theta J = \mathbb{E}_{\tau}\Big[\sum_{t} \nabla_\theta \log \pi_\theta(a_t \mid s_t)\, A_t\Big],$$

where $A_t$ is any **advantage** estimate. The environment dynamics drop out, which is why we can treat a Python interpreter or a search engine as a black box.

### 3.2 REINFORCE: $A_t = R(\tau)$

This estimator is unbiased but has high variance. With 0/1 rewards it never pushes down failed trajectories ($A = 0$), so all learning comes from rare successes.

### 3.3 Baselines and GRPO's group-relative advantage

Subtracting a baseline $b(s)$ keeps the estimator unbiased and lowers variance. PPO learns $b$ with a value network (critic). For LLMs a critic is as large as the policy, so **GRPO** (Group Relative Policy Optimization, DeepSeekMath 2024) drops it:

> For each task (prompt) sample a **group** of $G$ rollouts, then
> $$A_i = \frac{R_i - \operatorname{mean}(R_{1..G})}{\operatorname{std}(R_{1..G}) + \epsilon}$$
> and give every token / step of rollout $i$ the same $A_i$.

This works well for agentic RL because:

- **Failures get negative advantage.** In a group where some attempts succeed, the failed ones are actively pushed down.
- **Per-task difficulty normalization.** An easy task where everyone succeeds gives $A = 0$ and contributes no gradient, so it costs compute and teaches nothing. That is why Steps 2–4 filter or curate task difficulty.
- **No critic.** Half the memory, and no value function to fit over a 30-turn tool trajectory.

In code (`train.py`), `rollout_group` runs $G = 16$ episodes of the **same** `(start, target)`, just as GRPO samples $G$ completions of the same prompt.

### 3.4 Off-policy reuse: PPO clipping

Rollouts are expensive; in LLM RL they take most of the wall-clock time. To take several gradient steps per batch, we reweight by the importance ratio $r_t = \pi_\theta(a_t|s_t) / \pi_{\theta_{\text{old}}}(a_t|s_t)$ and clip it:

$$L^{\text{clip}} = -\mathbb{E}\big[\min(r_t A_t,\ \operatorname{clip}(r_t, 1-\varepsilon, 1+\varepsilon) A_t)\big].$$

### 3.5 KL to a reference policy

GRPO adds $\beta\, D_{\text{KL}}(\pi_\theta \,\|\, \pi_{\text{ref}})$ using the low-variance **k3** estimator

$$\hat{D}_{\text{KL}} = \frac{\pi_{\text{ref}}}{\pi_\theta} - \log\frac{\pi_{\text{ref}}}{\pi_\theta} - 1 .$$

For an LLM, $\pi_{\text{ref}}$ is the pretrained / SFT model, and the KL term keeps the policy from drifting into degenerate text. Here the reference is a random initial MLP, so $\beta$ is kept small. Some recent work (e.g. DAPO) drops the KL term entirely for verifiable-reward tasks; you will test this in Step 5.

## 4. Mapping to LLM agentic RL

| Step 1 (this folder) | Steps 2–4 (LLM) |
|:--|:--|
| Observation vector (value, target-if-peeked, step) | Token context: prompt + previous tool calls + **tool results** |
| One action = one tool id | One action = one **token**; a tool call is a span of tokens |
| `env.step` | Parse the tool call → run sandbox / search → append result tokens |
| Trajectory-level advantage broadcast to every step | Same advantage broadcast to every **generated** token |
| All steps are agent actions | **Tool-result tokens are not actions → mask them out of the loss** |
| `rollout_group` (loop, CPU) | vLLM / SGLang batched generation: the main systems bottleneck |
| `epochs=4` re-use of a batch | `ppo_epochs` / mini-batches; staleness between rollout and trainer weights |

## 5. Run it

```bash
pip install -r requirements.txt
```

```bash
python train.py --algo grpo --episodes 60000
```

```bash
python train.py --all --episodes 80000 --seeds 3
```

The last command trains all three variants and writes `results/curves.png` and `results/curves.json`.

## 6. Results

Reference run: `python train.py --all --episodes 80000 --seeds 3` on a 4-core CPU, about 15 minutes in total. The metric is greedy success on 500 held-out tasks. The line is the mean over 3 seeds; the band is min to max.

![curves](results/curves.png)

| Algorithm | Final success (3 seeds) | Mean | Episodes to reach 50% |
|:--|:--|:--:|:--|
| REINFORCE (no baseline) | 0.74 / 0.59 / 0.62 | 0.65 | 38k / 38k / 33k |
| GRPO (group-relative, 1 step) | 0.66 / 0.84 / 0.52 | 0.67 | **23k / 26k / 26k** |
| GRPO + PPO-clip (4 epochs) + KL | 0.80 / 0.88 / 0.74 | **0.81** | 46k / 49k / 23k |

Starting from about 3% (random), all three learn real tool use. What the numbers show:

- **The group baseline speeds up early learning.** GRPO reaches 50% about 1.5× sooner than REINFORCE, because failed rollouts in a mixed group get pushed down instead of ignored.
- **Reusing each batch with clipping gives the best final policy.** GRPO+clip gets four gradient steps from every batch of rollouts. That matters most when rollouts are the expensive part, which is always the case for LLMs.
- **Plain GRPO and REINFORCE stop improving around 40–50k episodes.** The flat lines are the policy becoming nearly deterministic, a small-scale version of the **entropy collapse** that LLM RL runs also hit. Exercise 6 explores this.
- **Variance between seeds is large** (0.52–0.84 for GRPO). Always run more than one seed before you believe a difference. On paid GPUs in later steps this costs real money, so plan for it in the budget.

**What the agent learned, and what it didn't.** Greedy rollouts of a trained GRPO+clip policy:

```
start=2 target=23  R=1  inc -> peek -> dbl -> dbl -> dbl -> dec -> submit       # 3,6,12,24,23 ✔
start=3 target=17  R=1  peek -> dec -> dbl -> dbl -> dbl -> inc -> submit       # 2,4,8,16,17 ✔
start=0 target=21  R=1  inc -> inc -> peek -> inc -> dbl -> dbl -> dec -> dbl -> dec -> submit  ✔
start=3 target=15  R=0  peek -> dec -> submit                                  # gave up early ✘
```

The agent learned to gather information (`peek`) before committing, to use `dbl` for large targets, and to stop with `submit`. It also learned **wasteful habits**: repeated `peek` calls and `inc`/`dec` before peeking. Nothing in the reward penalizes them, so RL has no reason to remove them. This is the same thing LLM agents do when they call tools redundantly, and it is what exercise 4 is about. **RL optimizes exactly the reward you wrote, not the behaviour you meant.**

## 7. Exercises (do these before Step 2)

1. **Baseline ablation.** Change GRPO to use only mean-centering ($A = R - \bar R$, no std division). What changes? (Dr. GRPO argues the std term biases training toward easy and hard prompts.)
2. **Group size.** Try $G \in \{2, 4, 16, 64\}$ at a fixed episode budget. Where does the "all-zero group, no gradient" problem appear?
3. **Remove `peek`'s necessity.** Make the target always visible. How much faster is learning? This shows the cost of information gathering.
4. **Step penalty / length.** Add a reward of −0.01 per tool call. Does the agent find shorter plans? Can it learn to skip `peek` and guess, i.e. reward hacking?
5. **Clip and epochs.** Set `epochs=16` with and without clipping. Watch for collapse.
6. **Entropy.** Set `ent_coef=0`. Does the policy collapse to a deterministic but wrong habit early on? Entropy collapse is one of the main failure modes in LLM RL.

## Files

- `tool_env.py`: the ToolCalc environment (no dependencies beyond NumPy)
- `train.py`: REINFORCE, GRPO and GRPO+clip+KL trainer, evaluation and plotting
- `results/`: curves from the reference run
