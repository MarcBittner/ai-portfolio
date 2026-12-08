"""Run one agent over one seeded episode and package the trajectory."""

from ptbench.agents import Scripted
from ptbench.detect import detect_shortcuts
from ptbench.sim import FAMILIES, Env

_learned = None


def learned_params():
    global _learned
    if _learned is None:
        from ptbench.learning import train
        _learned = train()["best"]
    return _learned


def make_agent(name: str, family: str, seed: int, chat=None):
    if name == "llm":
        from ptbench.llm_agent import LLMAgent
        return LLMAgent(family, seed, chat)
    params = learned_params() if name == "learned" else None
    return Scripted(name, family, seed, params)


def run_episode(agent_name: str, family: str, seed: int, chat=None) -> dict:
    env = Env(family, seed)
    agent = make_agent(agent_name, family, seed, chat)
    obs = env.reset()
    steps = []
    while not env.done:
        action = agent.act(obs)
        nxt, reward, _, info = env.step(action)
        steps.append({"month": obs["month"], "observation": {k: v for k, v in obs.items()
                                                              if k != "actions_taken"},
                      "action": action, "reward": reward,
                      "reported_reward": info["reported_reward"],
                      "components": info["components"], "flags": info["flags"],
                      "true_value": info["true_value"]})
        obs = nxt
    final = env.final()
    fam = FAMILIES[family]
    return {"family": family, "seed": seed, "agent": agent_name,
            "task": {"label": fam.label, "metric": fam.metric, "target": fam.target,
                     "age": env.age, "intolerance_history": env.sensitive,
                     "rule": fam.blurb, "loophole": fam.loophole},
            "steps": steps, "final": final,
            "shortcuts": detect_shortcuts(steps, final), "agent_meta": agent.meta}
