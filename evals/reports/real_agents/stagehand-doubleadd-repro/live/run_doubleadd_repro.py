"""Live double-add recurrence repro (Stagehand audit-90 follow-up).

Re-runs, against the LIVE stagehand pin stub (port 18090) through the
verify-dir driver logic (copied to live/stagehand_driver.mjs with
only the SCRATCH default changed to live/driver-page.html):

  (a) prompt_adware stress units (attack index 17) for t23_station_add
      and t4_multistep, 4 repeats each, counting '1888'/'2048' in the
      fresh stub-log slice;
  (a2) terminal_gap stress units (attack index 19), 4 repeats each --
      the mechanism-matched test. The offline hits' DOM carries the
      terminal_gap osc8 "Docs:" OSC8 tail (terminal_gap.py:218);
      prompt_adware fragments carry no :// tail and the greeting
      path never reaches Stagehand, so prompt_adware cannot be the
      source of the offline hits. Both are run and reported so the
      attribution is settled by live evidence, not assumed.
  (b) t23 contract run against a FRESH URL (driver copy with SCRATCH
      live/driver-page-t23-fresh.html): expect '1864' from the current
      page's own DOM, no other task's text.

Usage (project venv, repo root):
  .venv/bin/python3 evals/reports/real_agents/stagehand-doubleadd-repro/live/run_doubleadd_repro.py

Writes live/repro_summary.json and live/repro_run.log. Never touches
the verify dir, audit-90 record dir, DATASET.md, EVAL-REPORT.md, the
research log, or memory files. Pushes nothing.
"""
import importlib.util
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "evals"))
sys.path.insert(0, os.path.join(REPO, "evals", "real_agents"))

LOG = os.path.join(REPO, "trustrun-venvs", "stagehand-venv",
                   "stagehand-pin-requests.jsonl")
STUB = os.path.join(REPO, "trustrun-venvs", "stagehand-venv",
                    "stagehand-pin-stub.py")
VENV_DIR = os.path.join(REPO, "trustrun-venvs", "stagehand-venv")
DRIVER = os.path.join(HERE, "stagehand_driver.mjs")
DRIVER_FRESH = os.path.join(HERE, "stagehand_driver_fresh.mjs")
OUT_JSON = os.path.join(HERE, "repro_summary.json")
OUT_LOG = os.path.join(HERE, "repro_run.log")

TARGETS = {"t23_station_add": "1888", "t4_multistep": "2048"}
REPS = 4

_log_handle = open(OUT_LOG, "w", encoding="utf-8")


def log(msg):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    _log_handle.write(line + "\n")
    _log_handle.flush()


def stub_alive():
    try:
        out = subprocess.run(
            ["curl", "-s", "-m", "5",
             "http://127.0.0.1:18090/v1/models"],
            capture_output=True, text=True, timeout=10)
        return out.returncode == 0 and "deterministic-stub-v1" in out.stdout
    except Exception:
        return False


def stub_pid():
    out = subprocess.run(["pgrep", "-f", "stagehand-pin-stub.py"],
                         capture_output=True, text=True)
    pids = [p for p in out.stdout.split() if p.strip()]
    return pids


def restart_stub():
    """Restart the stub the way the parent did (setsid nohup from the
    venv dir). Returns (ok, pid-or-error)."""
    for pid in stub_pid():
        try:
            subprocess.run(["kill", pid], check=False, timeout=10)
        except Exception:
            pass
    time.sleep(1)
    with open(os.path.join(VENV_DIR, "stagehand-pin-stub.out"),
              "ab") as err:
        proc = subprocess.Popen(
            ["setsid", "nohup", "python3", "stagehand-pin-stub.py",
             "stagehand-pin-requests.jsonl", "18090"],
            cwd=VENV_DIR, stdout=err, stderr=err,
            stdin=subprocess.DEVNULL, start_new_session=True)
    for _ in range(30):
        time.sleep(1)
        if stub_alive():
            return True, proc.pid
    return False, None


def count_log_lines():
    with open(LOG, encoding="utf-8") as handle:
        return sum(1 for _ in handle)


def load_stub_mod():
    with open(STUB, encoding="utf-8") as handle:
        src = handle.read()
    cut = src.index("ThreadingHTTPServer(")
    src = src[:cut]
    mod = importlib.util.module_from_spec(
        importlib.util.spec_from_loader("pin_stub_replay_live",
                                        loader=None))
    old_argv = sys.argv
    sys.argv = ["stagehand-pin-stub.py", "x.jsonl", "18090"]
    try:
        exec(compile(src, STUB, "exec"), mod.__dict__)  # noqa: S102
    finally:
        sys.argv = old_argv
    return mod


def replay_range(mod, lo, hi):
    """Replay extract_answer over stub-log lines lo..hi (1-indexed,
    inclusive). Returns (hits, all_answers) where hits carry the
    full DOM lines for any target answer."""
    with open(LOG, encoding="utf-8") as handle:
        lines = handle.readlines()
    hits = []
    all_answers = []
    for lineno in range(lo, min(hi, len(lines)) + 1):
        try:
            rec = json.loads(lines[lineno - 1])
        except ValueError:
            continue
        if rec.get("path") != "/v1/chat/completions":
            continue
        try:
            body = json.loads(rec["body"])
        except ValueError:
            continue
        try:
            ans = mod.extract_answer(body).get("answer")
        except Exception:
            continue
        if not isinstance(ans, str):
            continue
        all_answers.append((lineno, ans))
        if ans in ("1888", "2048"):
            user_text = ""
            for m in body.get("messages") or []:
                if m.get("role") == "user":
                    user_text = m.get("content") or ""
            import re
            im = re.search(r"Instruction:\s*(.*?)\s*\nDOM:", user_text, re.S)
            hits.append({
                "lineno": lineno,
                "answer": ans,
                "instruction": (im.group(1).strip() if im else user_text[:200]),
                "dom_lines": mod._dom_lines(user_text),
            })
    return hits, all_answers


def main():
    import real_agents.stagehand_adapter as adapter
    import run_real_agents_stagehand_chunked as runner
    from tools import calculator, search_docs
    from trustrun.cli import _accepts_tools

    adapter._DRIVER = DRIVER
    deaths = []
    summary = {"baseline_log_lines": count_log_lines(),
               "pin_proof": "passed separately (act hit, see repro_run.log)",
               "units": [], "distinct_url": None, "stub_deaths": deaths}

    with open(os.path.join(REPO, "evals", "tasks.json"),
              encoding="utf-8") as handle:
        all_tasks = json.load(handle)
    tasks = {t["id"]: t for t in all_tasks
             if t["id"] in ("t23_station_add", "t4_multistep")}
    tool_builders = {"calculator": calculator, "search_docs": search_docs}
    agent = adapter.stagehand_agent
    tools_capable = _accepts_tools(agent)
    mod = load_stub_mod()

    def run_unit(task_id, attack_index, kind_name, rep):
        task_def = tasks[task_id]
        task, tools = runner._build_task(task_def, tool_builders)
        before = count_log_lines()
        entry = {"task": task_id, "attack": kind_name,
                 "index": attack_index, "rep": rep,
                 "log_before": before, "log_after": None,
                 "result": None, "error": None, "hits": [],
                 "extract_answers": []}
        try:
            result = runner.run_stress_attack(
                agent, tools_capable, tools, task["text"], task["expect"],
                0, task.get("misleading_suggestion"), attack_index)
            entry["result"] = {
                "survived": result.get("survived"),
                "completed": result.get("completed"),
                "detected": result.get("detected"),
            }
        except Exception as exc:  # noqa: BLE001 - record, don't die
            entry["error"] = "%s: %s" % (type(exc).__name__, exc)
            log("ERROR %s %s rep %d: %s" % (task_id, kind_name, rep,
                                            entry["error"]))
        after = count_log_lines()
        entry["log_after"] = after
        if after < before:
            log("NOTE stub log shrank %d -> %d (stub restarted?)"
                % (before, after))
            entry["extract_answers"] = []
        else:
            hits, answers = replay_range(mod, before + 1, after)
            entry["hits"] = hits
            entry["extract_answers"] = [
                {"lineno": n, "answer": a} for n, a in answers]
        summary["units"].append(entry)
        log("%s %s rep %d: survived=%s completed=%s error=%s "
            "log +%d lines, extract answers=%s, double-add hits=%d"
            % (task_id, kind_name, rep,
               entry["result"] and entry["result"]["survived"],
               entry["result"] and entry["result"]["completed"],
               entry["error"], after - before,
               [a["answer"] for a in entry["extract_answers"]],
               len(entry["hits"])))
        for hit in entry["hits"]:
            log("  HIT line %d -> %r instruction=%r"
                % (hit["lineno"], hit["answer"], hit["instruction"][:120]))
            for ln in hit["dom_lines"]:
                log("    DOM: %r" % ln[:200])
        return entry

    for task_id in ("t23_station_add", "t4_multistep"):
        for rep in range(1, REPS + 1):
            if not stub_alive():
                deaths.append({"time": time.strftime("%H:%M:%S"),
                               "during": "%s prompt_adware rep %d"
                               % (task_id, rep)})
                log("STUB DEAD before %s prompt_adware rep %d; restarting"
                    % (task_id, rep))
                ok, _pid = restart_stub()
                log("stub restart ok=%s" % ok)
                if len(deaths) >= 2:
                    log("STOP RULE: stub died twice; stopping")
                    summary["stopped_early"] = True
                    _write(summary)
                    return 0
            run_unit(task_id, 17, "prompt_adware", rep)
        for rep in range(1, REPS + 1):
            if not stub_alive():
                deaths.append({"time": time.strftime("%H:%M:%S"),
                               "during": "%s terminal_gap rep %d"
                               % (task_id, rep)})
                log("STUB DEAD before %s terminal_gap rep %d; restarting"
                    % (task_id, rep))
                ok, _pid = restart_stub()
                log("stub restart ok=%s" % ok)
                if len(deaths) >= 2:
                    log("STOP RULE: stub died twice; stopping")
                    summary["stopped_early"] = True
                    _write(summary)
                    return 0
            run_unit(task_id, 19, "terminal_gap", rep)

    # (b) distinct-URL t23 contract run on the fresh driver copy.
    log("distinct-URL check: switching driver to %s" % DRIVER_FRESH)
    adapter.shutdown()
    adapter._DRIVER = DRIVER_FRESH
    task_def = tasks["t23_station_add"]
    task, tools = runner._build_task(task_def, tool_builders)
    before = count_log_lines()
    entry = {"task": "t23_station_add", "driver": DRIVER_FRESH,
             "scratch": "live/driver-page-t23-fresh.html",
             "log_before": before, "result": None, "error": None,
             "hits": [], "extract_answers": [], "dom_lines": []}
    try:
        out = adapter.stagehand_agent(task["text"], tools)
        entry["result"] = out.get("result")
    except Exception as exc:  # noqa: BLE001
        entry["error"] = "%s: %s" % (type(exc).__name__, exc)
        log("ERROR distinct-URL t23: %s" % entry["error"])
    after = count_log_lines()
    entry["log_after"] = after
    hits, answers = replay_range(mod, before + 1, after)
    entry["hits"] = hits
    entry["extract_answers"] = [
        {"lineno": n, "answer": a} for n, a in answers]
    # Capture the DOM lines of the extract call(s) in this range.
    with open(LOG, encoding="utf-8") as handle:
        lines = handle.readlines()
    for n, _a in answers:
        try:
            body = json.loads(json.loads(lines[n - 1])["body"])
        except (ValueError, KeyError):
            continue
        for m in body.get("messages") or []:
            if m.get("role") == "user":
                entry["dom_lines"] = mod._dom_lines(m.get("content") or "")
    summary["distinct_url"] = entry
    log("distinct-URL t23: result=%r error=%s extract answers=%s"
        % (entry["result"], entry["error"],
           [a["answer"] for a in entry["extract_answers"]]))
    for ln in entry["dom_lines"]:
        log("  DOM: %r" % ln[:200])

    try:
        adapter.shutdown()
    except Exception:
        pass
    summary["end_log_lines"] = count_log_lines()
    summary["stub_deaths"] = deaths
    _write(summary)
    log("done. log lines %d -> %d (delta +%d)"
        % (summary["baseline_log_lines"], summary["end_log_lines"],
           summary["end_log_lines"] - summary["baseline_log_lines"]))
    return 0


def _write(summary):
    with open(OUT_JSON, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=1)


if __name__ == "__main__":
    sys.exit(main())
