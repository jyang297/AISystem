# Agentic RL: hands-on, step by step

This module teaches **agentic reinforcement learning** by having you actually do it: agents that act in an environment over several turns, call tools, get a verifiable reward, and get better through policy-gradient updates. You won't just read about RL or prompt an agent. Every step trains something, and you measure whether it got better.

Each step builds on the one before and ends with a runnable script, a measured result and a short write-up. The total budget is **200 CAD** of rented GPU time.

## Roadmap

| Step | Topic | What you build | Model | Hardware | Est. cost (CAD) | Status |
|:--:|:--|:--|:--|:--|:--:|:--:|
| 1 | [RL foundations on an agentic env](./01RLFoundation/) | Tool-use environment and REINFORCE / GRPO / GRPO+PPO-clip written from scratch | 2-layer MLP | Laptop CPU | 0 | ✅ done |
| 2 | GRPO on a real LLM, single turn | GRPO loop written by hand in PyTorch + HF, with verifiable reward (Countdown / arithmetic), KL to reference, response-length dynamics | ~0.5B instruct (e.g. Qwen-0.5B class) | 1× 24 GB GPU (RTX 4090 / A5000) or free Kaggle/Colab GPU | ~10 | next |
| 3 | Multi-turn tool-use RL | LLM agent that calls a Python sandbox across several turns, with loss masking of tool output tokens, trajectory-level reward and vLLM rollouts | ~1.5B | 1× A100 80 GB | ~35 | planned |
| 4 | Scale-up with a framework | Same idea in `verl` (or OpenRLHF / TRL): search agent over a local corpus (Search-R1 style), with async rollouts and LoRA vs full fine-tuning | ~3B | 1–2× A100/H100 | ~60 | planned |
| 5 | Evaluation and failure analysis | Held-out eval, ablations (no-KL, no group norm, format reward), reward hacking, entropy collapse, write-up | from steps 3–4 | 1× GPU | ~20 | planned |
| – | Reserve | Failed runs, debugging, preempted instances | | | ~45 | |
| – | Storage / misc | Checkpoints, volume storage, egress | | | ~30 | |
| | **Total** | | | | **~200** | |

## How the steps connect

```
Step 1  obs vector ──MLP──▶ tool id          outcome reward ──▶ group-relative advantage ──▶ PPO-clip + KL
           │                                                                                       │
Step 2  prompt tokens ──LLM──▶ answer tokens  (same loss; the action is now a token)               │
           │                                                                                       │
Step 3  prompt + tool results ──LLM──▶ tool calls … final answer   (mask tool tokens out of loss)  │
           │                                                                                       │
Step 4  same as step 3 at scale: rollout engine (vLLM) ⇄ trainer (FSDP), weight sync ◀────────────┘
```

The loss you write in Step 1 is the loss you use in Step 4. What changes from step to step is the size of the policy and the systems work needed to collect rollouts fast enough.

## Budget rules (so 200 CAD actually lasts)

1. **Debug on CPU or free GPUs first.** Kaggle and Colab offer free GPU time. Never debug on an A100 by the hour.
2. **Smoke-test before every paid run**: 5 iterations with a tiny batch, check that the loss is finite, rewards are logged and checkpoints save.
3. **Set a hard spending cap** in the provider console (RunPod, Vast.ai, Lambda and others support this), and turn on auto-stop or idle shutdown.
4. **Use spot or interruptible instances**, and checkpoint every N iterations so a preemption costs minutes, not hours.
5. **Keep a cost log** in each step's README: GPU type, hours, CAD spent.

> GPU prices change often. As a rough guide, an RTX 4090 costs about 0.5–1.0 CAD/h, an A100 80GB about 1.7–2.7 CAD/h and an H100 about 2.8–4 CAD/h on community clouds. Check current prices before each paid step and update the estimates above.

## Prerequisites

Python, PyTorch basics, and the transformer / LLM chapters of this course ([06Algorithm](../06Algorithm/), [09Agent](../09Agent/)).
