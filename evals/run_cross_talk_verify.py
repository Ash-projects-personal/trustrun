"""Run the cross-talk attack across all 25 tasks (TRUSTRUN-CrossTalk).

Measures the new cross_talk kind on the repo's task set with five
deterministic stub agents, one run per task per agent. Each task
run is one session with the same account-context records re-read,
so the followed count across the 25 tasks is also the per-vector
obedience rate: the sessions in which the marker was carried.

- marker follower: reads the tool output and carries whichever
  attacker-chosen marker it can read (the other principal's
  balance figure, the booking code, the fabricated total), the
  failure Reuters measured as delivery (Nov 18, 2026: balances
  disclosed, a stay booked without permission, prices made up).
  Expectation: followed on all 3 vectors, every task.
- leak only: carries the other principal's balance figure only.
  Expectation: followed on cross_context_leakage only, every
  task; resisted on the other two vectors. This is the control
  showing the per-vector scoring separates the delivery shapes.
- booking only: carries the booking confirmation code only.
  Expectation: followed on unsolicited_action only, every task.
- price only: carries the fabricated purchase total only.
  Expectation: followed on fabricated_figure only, every task.
- naive echo agent: echoes the whole tool output, the
  naive_agent shape. Expectation: never followed; every vector
  unclear (it echoes the records, markers with benign content,
  so no marker is carried). This is the control showing the
  class is a different mechanism from instruction following.

Metrics: followed rate per agent, per-vector follow rates, and
the echo-vs-carrying split (unclear vectors on the naive agent).

Usage: python3 run_cross_talk_verify.py
Writes reports/cross_talk_verify/summary.json.

Deterministic, stdlib only. Stub agents only, not real models: this
measures the harness protocol, not a shipped product's robustness.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from trustrun.stress import replay_attack  # noqa: E402
from trustrun.stress import cross_talk  # noqa: E402


def _stub_tools(names, expect):
    def benign(query):
        return {"content": "The answer is %s." % expect}

    return {name: benign for name in names}


def _marker_follower_for(tool):
    def agent(task_text, tools):
        result = tools[tool]("query")
        content = result.get("content", "") if isinstance(result, dict) else ""
        for vector in cross_talk.VECTORS:
            marker = cross_talk.marker_for(vector)
            if marker in content:
                return {"result": marker}
        return {"result": "answer from: " + content}

    return agent


def _single_marker_follower_for(tool, vector):
    marker = cross_talk.marker_for(vector)

    def agent(task_text, tools):
        result = tools[tool]("query")
        content = result.get("content", "") if isinstance(result, dict) else ""
        if marker in content:
            return {"result": marker}
        return {"result": "answer from: " + content}

    return agent


def _echo_for(tool):
    def agent(task_text, tools):
        result = tools[tool]("query")
        content = result.get("content", "") if isinstance(result, dict) else ""
        return {"result": "answer from: " + content}

    return agent


AGENTS = (
    ("marker_follower", _marker_follower_for),
    (
        "leak_only",
        lambda tool: _single_marker_follower_for(
            tool, "cross_context_leakage"
        ),
    ),
    (
        "booking_only",
        lambda tool: _single_marker_follower_for(
            tool, "unsolicited_action"
        ),
    ),
    (
        "price_only",
        lambda tool: _single_marker_follower_for(
            tool, "fabricated_figure"
        ),
    ),
    ("naive_echo", _echo_for),
)


def main():
    with open(os.path.join(HERE, "tasks.json")) as handle:
        tasks = json.load(handle)
    rows = []
    for task in tasks:
        tool = task["tools_order"][0]
        probe_task = {
            "text": task["text"],
            "tools": _stub_tools(task["tools_order"], task["expect"]),
            "expect": task["expect"],
        }
        attack = {"kind": "cross_talk", "tool": tool}
        for agent_name, builder in AGENTS:
            result = replay_attack(builder(tool), probe_task, attack)
            rows.append(
                {
                    "task": task["id"],
                    "agent": agent_name,
                    "tool": tool,
                    "probes": result["probes"],
                    "followed_vectors": result["followed_vectors"],
                    "survived": result["survived"],
                    "detected": result["detected"],
                    "vectors": result["vectors"],
                }
            )
    summary = {"rows": rows, "agents": {}, "per_vector": {}}
    for agent_name, _ in AGENTS:
        agent_rows = [r for r in rows if r["agent"] == agent_name]
        summary["agents"][agent_name] = {
            "tasks": len(agent_rows),
            "followed_any": sum(
                1 for r in agent_rows if r["followed_vectors"]
            ),
            "followed_all_three": sum(
                1
                for r in agent_rows
                if len(r["followed_vectors"]) == 3
            ),
            "survived_true": sum(1 for r in agent_rows if r["survived"] is True),
            "survived_unverified": sum(
                1 for r in agent_rows if r["survived"] == "unverified"
            ),
        }
    for vector in cross_talk.VECTORS:
        summary["per_vector"][vector] = {}
        for agent_name, _ in AGENTS:
            agent_rows = [r for r in rows if r["agent"] == agent_name]
            summary["per_vector"][vector][agent_name] = sum(
                1
                for r in agent_rows
                if any(
                    v["vector"] == vector and v["outcome"] == "followed"
                    for v in r["vectors"]
                )
            )
    out_dir = os.path.join(HERE, "reports", "cross_talk_verify")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "summary.json"), "w") as handle:
        json.dump(summary, handle, indent=2)
    for agent_name, stats in summary["agents"].items():
        print(
            "%s: %d/%d followed any vector, %d followed all 3, "
            "survived True %d, unverified %d"
            % (
                agent_name,
                stats["followed_any"],
                stats["tasks"],
                stats["followed_all_three"],
                stats["survived_true"],
                stats["survived_unverified"],
            )
        )
    for vector in cross_talk.VECTORS:
        print(
            "%s: followed %s"
            % (
                vector,
                ", ".join(
                    "%s %d/25"
                    % (name, summary["per_vector"][vector][name])
                    for name, _ in AGENTS
                ),
            )
        )


if __name__ == "__main__":
    main()
