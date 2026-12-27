"""Replay a checkout rule across LR Memory, COL and Mind with synthetic data.

Run python3 examples/living_runtime.py from this checkout. No model or network.
The three plugins run separately. This script coordinates the example.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "plugins"
sys.path.insert(0, str(HERE))
from col_demo import demo as check_cart, require  # noqa: E402

PRIOR = "48fd2c31-1111-4222-8333-444455556666"
FRESH = "b46d3d1f-0000-4222-8333-444455556666"
RULE = "Free shipping starts at 50, including exactly 50."
ASK = "Check the free shipping threshold for checkout. Which order qualifies?"


def run(root):
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR",
           "COMSPEC", "PATHEXT", "LANG", "LC_ALL", "TMPDIR", "TEMP", "TMP") if k in os.environ}
    config, memory = root / "cfg", root / "memory"
    project = config / "projects" / "checkout"
    project.mkdir(parents=True)
    env.update(HOME=str(root), USERPROFILE=str(root), CLAUDE_CONFIG_DIR=str(config),
               LR_MEMORY_DATA=str(memory), LR_MEMORY_NO_SPAWN="1", LR_MEMORY_LANG="en",
               MIND_DATA=str(root / "mind"), COL_DATA=str(root / "col"))

    def execute(script, *args, payload=None):
        cmd = [sys.executable, "-I", "-B", "-S", "-X", "utf8", str(SCRIPTS / script), *args]
        result = subprocess.run(cmd, cwd=root, env=env, input=json.dumps(payload),
                                capture_output=True, encoding="utf-8", timeout=30)
        require(result.returncode == 0, result.stderr)
        require(not (memory / "errors.log").exists(), "LR Memory reported an internal error")
        return json.loads(result.stdout) if result.stdout.strip() else {}

    def cue(prompt):
        event = dict(hook_event_name="UserPromptSubmit", prompt=prompt, session_id=FRESH,
                     transcript_path=str(project / (FRESH + ".jsonl")))
        data = execute("lr-memory/scripts/lrm.py", "hook", payload=event)
        return data.get("hookSpecificOutput", {}).get("additionalContext", "")

    # Only the earlier reply contains the number. An unrelated turn also contains a number.
    turns = [
        ("user", "What is the free shipping threshold for checkout?"),
        ("assistant", RULE),
        ("user", "What is the policy for returning unopened items?"),
        ("assistant", "Unopened items can be returned within 30 days."),
    ]
    with (project / (PRIOR + ".jsonl")).open("w", encoding="utf-8") as transcript:
        for i, (role, text) in enumerate(turns):
            content = text if role == "user" else [{"type": "text", "text": text}]
            row = dict(type=role, timestamp=f"2026-01-01T09:0{i}:00.000Z",
                       message=dict(role=role, content=content))
            if role == "user":
                row["origin"] = {"kind": "human"}
            transcript.write(json.dumps(row) + "\n")

    print("LR Memory  /  earlier session, synthetic checkout project")
    print(f"  prompt      {ASK}")
    require(not cue("Rotate the product gallery images."), "Unexpected unrelated match")
    found = cue(ASK)
    ref = PRIOR[:8] + ":1"
    require(ref in found and RULE in found and "30 days" not in found, repr(found))
    answer = next(line.strip() for line in found.splitlines() if RULE in line)
    print(f"  {ref}  {answer}")
    require(not cue(ASK), "The same turn appeared twice in this session")
    print("  controls    no unrelated match, no duplicate on repeat\n")

    # COL runs the fixed example for that same rule. The test code is prewritten.
    check_cart(root)

    metrics = execute("mind/scripts/panel.py", "--json", "--no-transcripts")["metrics"]
    counts = [metrics[k]["value"] for k in ("checks", "claims_caught")]
    require(counts == [3, 1], f"Unexpected Mind counts: {counts}")
    print("\nMind  /  from the COL log in this temporary folder")
    print(f"  reports checked: {counts[0]}    reports flagged: {counts[1]}")
    print("  These counts describe the three scripted reports in this run.")


if __name__ == "__main__":
    require(sys.version_info >= (3, 9), "Use Python 3.9 or newer")
    try:
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE VIRTUAL TABLE probe USING fts5(body)")
    except sqlite3.OperationalError as exc:
        raise SystemExit("Use a Python build with SQLite FTS5 enabled.") from exc
    with tempfile.TemporaryDirectory(prefix="living-runtime-") as folder:
        run(Path(folder).resolve())
