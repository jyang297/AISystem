"""
Step 1: policy-gradient RL from scratch on an agentic tool-use environment.

Three algorithms, same policy network, same budget of environment episodes:

  reinforce : vanilla REINFORCE, advantage = R (no baseline)
  grpo      : group-relative advantage, as in GRPO (DeepSeekMath / R1):
              sample G rollouts of the SAME task, A_i = (R_i - mean_G) / (std_G + eps)
              single gradient step per batch (on-policy)
  grpo_clip : GRPO advantages + PPO-style clipped importance ratio,
              reusing each batch for several gradient epochs (the variant used
              for LLM training), plus a KL penalty to a frozen reference policy.

Usage:
    python train.py --algo grpo --episodes 60000
    python train.py --all            # runs all three and plots curves
"""
import argparse, copy, json, os, time
import numpy as np
import torch
import torch.nn as nn
from tool_env import ToolCalcEnv, EnvConfig, ACTIONS


class Policy(nn.Module):
    def __init__(self, obs_dim, n_actions, hidden=128):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(obs_dim, hidden), nn.Tanh(),
            nn.Linear(hidden, hidden), nn.Tanh(),
            nn.Linear(hidden, n_actions),
        )

    def forward(self, obs):
        return torch.distributions.Categorical(logits=self.net(obs))


# ---------------------------------------------------------------- rollouts
@torch.no_grad()
def rollout_group(env, policy, G, greedy=False):
    """Run G episodes of ONE freshly sampled task (same target & start)."""
    env.reset()
    target, start = env.target, env.value
    trajs = []
    for _ in range(G):
        obs = env.reset(target=target, start=start)
        o_list, a_list, logp_list = [], [], []
        done, R = False, 0.0
        while not done:
            ot = torch.from_numpy(obs)
            dist = policy(ot)
            a = dist.probs.argmax() if greedy else dist.sample()
            o_list.append(ot); a_list.append(a); logp_list.append(dist.log_prob(a))
            obs, r, done = env.step(int(a))
            R += r
        trajs.append(dict(obs=torch.stack(o_list), act=torch.stack(a_list),
                          old_logp=torch.stack(logp_list), R=R, trace=list(env.trace),
                          start=start, target=target))
    return trajs


@torch.no_grad()
def evaluate(env_cfg, policy, n=500, seed=12345):
    env = ToolCalcEnv(env_cfg, seed=seed)
    succ, lens, peek_first = 0, [], 0
    for _ in range(n):
        tr = rollout_group(env, policy, 1, greedy=True)[0]
        succ += tr["R"]; lens.append(len(tr["trace"]))
        peek_first += tr["trace"][0] == "peek"
    return succ / n, float(np.mean(lens)), peek_first / n


# ---------------------------------------------------------------- training
def train(algo, episodes, G=16, tasks_per_batch=8, lr=3e-3, epochs=4, clip=0.2,
          kl_coef=0.0, ent_coef=0.01, seed=0, eval_every=20, log=print):
    torch.manual_seed(seed); np.random.seed(seed)
    cfg = EnvConfig()
    env = ToolCalcEnv(cfg, seed=seed)
    policy = Policy(env.obs_dim, env.n_actions)
    ref = copy.deepcopy(policy).eval()            # frozen reference for KL (grpo_clip)
    opt = torch.optim.Adam(policy.parameters(), lr=lr)
    n_iters = episodes // (G * tasks_per_batch)
    curve = []
    t0 = time.time()
    for it in range(n_iters + 1):
        if it % eval_every == 0:
            sr, L, pf = evaluate(cfg, policy)
            ep = it * G * tasks_per_batch
            curve.append(dict(episodes=ep, success=sr, length=L, peek_first=pf))
            log(f"[{algo:9s}] it {it:4d} eps {ep:6d}  greedy-success {sr:.3f}  len {L:.1f}  peek-first {pf:.2f}  ({time.time()-t0:.0f}s)")
        if it == n_iters:
            break

        # ---- 1. collect: G rollouts for each of several tasks
        batch = []
        for _ in range(tasks_per_batch):
            group = rollout_group(env, policy, G)
            Rs = torch.tensor([tr["R"] for tr in group])
            if algo == "reinforce":
                adv = Rs                                         # no baseline
            else:
                adv = (Rs - Rs.mean()) / (Rs.std() + 1e-6)       # group-relative
            for tr, A in zip(group, adv):
                tr["adv"] = A
                batch.append(tr)

        obs = torch.cat([tr["obs"] for tr in batch])
        act = torch.cat([tr["act"] for tr in batch])
        old_logp = torch.cat([tr["old_logp"] for tr in batch])
        # trajectory-level advantage broadcast to every step (outcome reward)
        adv = torch.cat([tr["adv"].expand(len(tr["act"])) for tr in batch])

        # ---- 2. update
        n_epochs = epochs if algo == "grpo_clip" else 1
        for _ in range(n_epochs):
            dist = policy(obs)
            logp = dist.log_prob(act)
            if algo == "grpo_clip":
                ratio = torch.exp(logp - old_logp)
                pg = -torch.min(ratio * adv, torch.clamp(ratio, 1 - clip, 1 + clip) * adv).mean()
                with torch.no_grad():
                    ref_logp = ref(obs).log_prob(act)
                # k3 estimator of KL(pi || ref), as in GRPO
                kl = (torch.exp(ref_logp - logp) - (ref_logp - logp) - 1).mean()
                loss = pg + kl_coef * kl
            else:
                loss = -(logp * adv).mean()
            loss = loss - ent_coef * dist.entropy().mean()
            opt.zero_grad(); loss.backward()
            nn.utils.clip_grad_norm_(policy.parameters(), 1.0)
            opt.step()
    return policy, curve


def show_examples(policy, n=5):
    env = ToolCalcEnv(EnvConfig(), seed=7)
    for _ in range(n):
        tr = rollout_group(env, policy, 1, greedy=True)[0]
        print(f"  start={tr['start']} target={tr['target']:2d}  R={tr['R']:.0f}  {' -> '.join(tr['trace'])}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--algo", default="grpo", choices=["reinforce", "grpo", "grpo_clip"])
    p.add_argument("--episodes", type=int, default=60000)
    p.add_argument("--all", action="store_true")
    p.add_argument("--seeds", type=int, default=1)
    p.add_argument("--out", default="results")
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)
    algos = ["reinforce", "grpo", "grpo_clip"] if a.all else [a.algo]
    results = {}
    for algo in algos:
        results[algo] = []
        for s in range(a.seeds):
            kw = dict(kl_coef=0.01) if algo == "grpo_clip" else {}
            pol, curve = train(algo, a.episodes, seed=s, **kw)
            results[algo].append(curve)
            torch.save(pol.state_dict(), f"{a.out}/{algo}_seed{s}.pt")
            print(f"Greedy rollouts of trained {algo} policy (seed {s}):")
            show_examples(pol)
    with open(f"{a.out}/curves.json", "w") as f:
        json.dump(results, f)
    try:
        import matplotlib; matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7, 4))
        for algo, runs in results.items():
            x = [c["episodes"] for c in runs[0]]
            y = np.array([[c["success"] for c in r] for r in runs])
            ax.plot(x, y.mean(0), label=algo)
            if len(runs) > 1:
                ax.fill_between(x, y.min(0), y.max(0), alpha=0.2)
        ax.set_xlabel("environment episodes"); ax.set_ylabel("greedy success rate")
        ax.set_title("ToolCalc: policy-gradient variants"); ax.legend(); ax.grid(alpha=0.3)
        fig.tight_layout(); fig.savefig(f"{a.out}/curves.png", dpi=150)
        print(f"saved {a.out}/curves.png")
    except ImportError:
        pass
