#!/usr/bin/env python3
"""SubagentStop hook for the sdlc- agents: one JSON line per finished stage, the run's audit trail.

Declared as `Stop` in each agent's frontmatter (Claude Code runs it as SubagentStop). Reads the agent's own transcript
for model, start and end time, token use and the final message, and appends to
~/.claude/sdlc-runs/<project>.jsonl (override the folder with SDLC_RUNS_DIR). Never blocks the agent from stopping.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

ABS_PATH = re.compile(r"(?<![\w.~$])(/[^\s'\"`;|&<>()]+)")
# Only the reviewers give a verdict (an analyst's "fail" is not one): the agent and the words its verdict may take.
VERDICTS = {"sdlc-reviewer": ("PASS", "FAIL"), "sdlc-design-reviewer": ("READY", "NEEDS CHANGES")}
# Inside a round, a stretch with no transcript row longer than this is idle (a permission prompt, the usage limit,
# a sleeping machine), not work: no tool call runs longer than 10 minutes.
IDLE_GAP_S = 900


def verdict_of(agent, text):
    """The verdict in a reviewer's report: after the word verdict, at the start of a line, or in the first line."""
    words = VERDICTS.get(agent)
    if not words or not text:
        return None
    alternatives = "|".join(re.escape(w).replace(r"\ ", r"\s+") for w in words)
    for pattern in (rf"\bverdict\b\W{{0,5}}({alternatives})\b", rf"^\W*({alternatives})\b"):
        match = re.search(pattern, text, re.I | re.M)
        if match:
            return " ".join(match.group(1).upper().split())
    first = next((line for line in text.splitlines() if line.strip()), "")
    found = re.findall(rf"\b({alternatives})\b", first)  # upper case only: "pass" in prose is no verdict
    return " ".join(found[-1].split()) if found else None


def parse_time(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def final_text(message):
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        texts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        return "\n".join(t for t in texts if t)
    return ""


def git_root(path):
    folder = path if os.path.isdir(path) else os.path.dirname(path)
    while folder and folder != os.path.dirname(folder):
        if os.path.exists(os.path.join(folder, ".git")):
            return folder
        folder = os.path.dirname(folder)
    return None


def worked_in(paths):
    """The git repository most of the agent's file paths are in, or None."""
    counts = {}
    for path in paths:
        root = git_root(path)
        if root:
            counts[root] = counts.get(root, 0) + 1
    return max(counts, key=counts.get) if counts else None


def summarize(transcript_path):
    models, usage, times, last, paths = [], {}, [], "", []
    rounds, round_start, round_end = [], None, None  # a resumed agent has one round per hand-back
    active = idle = 0.0  # of the round in progress: gaps between its rows, split at IDLE_GAP_S

    def close_round():
        rounds.append({"start": round_start.isoformat(timespec="seconds"),
                       "end": round_end.isoformat(timespec="seconds"),
                       "active_s": round(active, 1), "idle_s": round(idle, 1)})

    with open(transcript_path, encoding="utf-8") as f:
        for line in f:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            t = parse_time(row.get("timestamp"))
            if t:
                times.append(t)
                message = row.get("message")
                prompt = isinstance(message, dict) and message.get("role") == "user" and isinstance(message.get("content"), str)
                if round_start is None and (prompt or not rounds):
                    round_start = round_end = t  # a round starts at the agent's prompt, not at rows left over
                    active = idle = 0.0
                if round_start is not None:
                    gap = max(0.0, (t - round_end).total_seconds())
                    if gap > IDLE_GAP_S:
                        idle += gap
                    else:
                        active += gap
                    round_end = max(round_end, t)
            message = row.get("message")
            if not isinstance(message, dict) or message.get("role") != "assistant":
                continue
            model = message.get("model")
            if model and model not in models and not model.startswith("<"):
                models.append(model)
            for key, value in (message.get("usage") or {}).items():
                if isinstance(value, int):
                    usage[key] = usage.get(key, 0) + value
            text = final_text(message)
            if text.strip():
                last = text
            for block in message.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    for key in ("file_path", "path", "notebook_path"):
                        value = (block.get("input") or {}).get(key)
                        if isinstance(value, str) and os.path.isabs(value):
                            paths.append(value)
                    command = (block.get("input") or {}).get("command")
                    if isinstance(command, str):
                        paths.extend(ABS_PATH.findall(command))
                # newer Claude Code versions deliver the subagent's final report as a SubagentHandback tool call
                if (t and isinstance(block, dict) and block.get("type") == "tool_use"
                        and block.get("name") == "SubagentHandback"):  # untimed rows replay old requests
                    handback = (block.get("input") or {}).get("message")
                    if isinstance(handback, str) and handback.strip():
                        last = handback
                    if round_start is not None:
                        close_round()
                    round_start = None
    if round_start is not None and round_end is not None:
        close_round()
    return models, usage, (min(times) if times else None), (max(times) if times else None), last, worked_in(paths), rounds


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    agent = data.get("agent_type") or ""
    if not agent.startswith("sdlc-"):
        return
    cwd = data.get("cwd") or os.getcwd()
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    record = {
        "logged_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "project": os.path.basename(os.path.normpath(project_dir)),
        "cwd": cwd,
        "agent": agent,
        "agent_id": data.get("agent_id"),
        "session_id": data.get("session_id"),
    }
    path = data.get("agent_transcript_path")
    if path:
        record["transcript"] = path  # bin/pipeline-report reads it again
    if path and os.path.isfile(path):
        models, usage, start, end, last, repo, rounds = summarize(path)
        if repo:  # name the log after the repository the agent worked in, not where the session started
            record["project"] = os.path.basename(repo)
            record["repo"] = repo
        record.update({
            "model": ", ".join(models) or None,
            "started": start.isoformat(timespec="seconds") if start else None,
            "ended": end.isoformat(timespec="seconds") if end else None,
            # active time: each round from its prompt to its hand-back, less the idle wait between rounds and
            # any stretch inside a round with no row for more than IDLE_GAP_S
            "duration_s": round(sum(r["active_s"] for r in rounds), 1) if rounds else None,
            "idle_s": round(sum(r["idle_s"] for r in rounds), 1) if rounds else None,
            "rounds": len(rounds),
            "round_times": rounds,
            "tokens": {
                "input": usage.get("input_tokens", 0),
                "cache_write": usage.get("cache_creation_input_tokens", 0),
                "cache_read": usage.get("cache_read_input_tokens", 0),
                "output": usage.get("output_tokens", 0),
            },
        })
        record["verdict"] = verdict_of(agent, last)
        record["summary"] = next((l.strip() for l in last.splitlines() if l.strip()), "")[:200]
    folder = os.environ.get("SDLC_RUNS_DIR") or os.path.join(os.path.expanduser("~"), ".claude", "sdlc-runs")
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, record["project"] + ".jsonl")
    kept = []
    if record.get("agent_id") and os.path.isfile(target):
        # the stop hook can fire more than once for one agent: keep one line per agent, the latest
        with open(target, encoding="utf-8") as f:
            for line in f:
                try:
                    same = json.loads(line).get("agent_id") == record["agent_id"]
                except ValueError:
                    same = False
                if not same:
                    kept.append(line if line.endswith("\n") else line + "\n")
        kept.append(json.dumps(record, ensure_ascii=False) + "\n")
        with open(target + ".tmp", "w", encoding="utf-8") as f:
            f.writelines(kept)
        os.replace(target + ".tmp", target)
    else:
        with open(target, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # a broken log must never stop the pipeline
        print(f"sdlc run log: {error}", file=sys.stderr)
    sys.exit(0)
