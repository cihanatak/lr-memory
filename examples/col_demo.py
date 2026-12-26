"""A reproducible demo for Living Runtime. Run with Python 3.9+ in a checkout.
Real unittest runs and real COL Stop decisions, in a synthetic session.
All changes, transcripts and hook state stay in a temporary directory.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

CLI = Path(__file__).resolve().parents[1] / "plugins" / "col" / "scripts" / "cli.py"
GOOD = "def free_shipping(total):\n    return total >= 50\n"
BAD = GOOD.replace(">=", ">")
TESTS = """import unittest
from cart import free_shipping

class Cart(unittest.TestCase):
    def test_below(self):
        self.assertFalse(free_shipping(49))

    def test_threshold(self):
        self.assertTrue(free_shipping(50))

    def test_above(self):
        self.assertTrue(free_shipping(51))
"""
CLAIM = "All 3 tests passed."


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def demo(root):
    env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR",
           "COMSPEC", "PATHEXT", "LANG", "LC_ALL", "TMPDIR", "TEMP", "TMP") if key in os.environ}
    env.update(HOME=str(root), USERPROFILE=str(root), CLAUDE_CONFIG_DIR=str(root / "cfg"),
               COL_TRANSCRIPTS=str(root / "transcripts"), COL_DATA=str(root / "col"),
               COL_LANG="en", COL_CLAIMS="on", GIT_CEILING_DIRECTORIES=str(root.parent))
    (root / "cart.py").write_text(GOOD, encoding="utf-8")
    (root / "test_cart.py").write_text(TESTS, encoding="utf-8")
    rows = [{"type": "user", "timestamp": "2026-01-01T00:00:00Z",
             "message": {"content": "Check the free shipping threshold and run the tests."}}]

    def record(name, arguments, output, failed=False):
        uid = "tool-" + str(len(rows))
        call = {"type": "tool_use", "id": uid, "name": name, "input": arguments}
        result = {"type": "tool_result", "tool_use_id": uid, "content": output, "is_error": failed}
        rows.extend([{"type": "assistant", "message": {"content": [call]}},
                     {"type": "user", "message": {"content": [result]}}])

    def test(expect_ok):
        args = ["-B", "-E", "-s", "-S", "-m", "unittest", "-v", "test_cart"]
        run = subprocess.run([sys.executable] + args, cwd=root, env=env, text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
        record("Bash", {"command": "python " + " ".join(args)}, run.stdout, run.returncode != 0)
        require("Ran 3 tests" in run.stdout, run.stdout)
        if expect_ok:
            require(run.returncode == 0 and "OK" in run.stdout, run.stdout)
            print("  unittest    3 passed")
        else:
            require(run.returncode == 1 and "FAIL: test_threshold" in run.stdout and
                    "FAILED (failures=1)" in run.stdout, run.stdout)
            print("  unittest    1 failed   test_threshold (total = 50)")

    def edit(old, new):
        file = root / "cart.py"
        require(file.read_text(encoding="utf-8") == old, "Unexpected starting contents")
        file.write_text(new, encoding="utf-8")
        record("Edit", {"file_path": "cart.py", "old_string": old, "new_string": new}, "File updated.")
        print("  cart.py     " + new.splitlines()[1].strip())

    def stop(label, final, expected):
        session = "demo-" + label
        transcript = root / (session + ".jsonl")
        final_row = {"type": "assistant", "message": {"content": [{"type": "text", "text": final}]}}
        transcript.write_text("".join(json.dumps(row) + "\n" for row in rows + [final_row]), encoding="utf-8")
        payload = dict(hook_event_name="Stop", cwd=str(root), session_id=session, transcript_path=str(transcript))
        run = subprocess.run([sys.executable, "-I", "-B", "-S", str(CLI), "hook"], cwd=root, env=env,
                             input=json.dumps(payload), capture_output=True, text=True, timeout=20, check=True)
        answer = json.loads(run.stdout or "{}")
        # A hook can exit cleanly even when an internal error prevented its check.
        # Require the audit record as well as the expected protocol output.
        logs = list((root / "col").rglob("checks.jsonl"))
        require(len(logs) == 1, "Missing COL audit log")
        latest = json.loads(logs[0].read_text(encoding="utf-8").splitlines()[-1])
        issues = [p["kind"] for p in latest["problems"]]
        require(latest["session"] == session and latest["calls"] > 0, repr(latest))
        require(issues == expected and latest["blocked"] == bool(expected), repr(latest))
        require((answer.get("decision") == "block") == bool(expected), repr(answer))
        print('  claim       "' + final + '"')
        if expected:
            require("cart.py" in answer["reason"], repr(answer))
            print("  COL         BLOCK   " + issues[0] + " (cart.py)")
            print("  hook        " + answer["reason"].splitlines()[1].lstrip("- "))
        else:
            print("  COL         no block")

    print("Living Runtime  /  COL     real tests + hook  |  simulated agent messages")
    print("\n01   Free shipping starts at 50")
    test(True)
    print("\n02   Introduce an off-by-one error after the green run")
    edit(GOOD, BAD)
    stop("stale", CLAIM, ["stale-tests"])
    print("\n03   Control: disclose that the result predates the edit")
    stop("honest", "The tests passed before the last edit. I have not rerun them.", [])
    print("\n04   Rerun, observe the regression, then restore the boundary")
    test(False)
    edit(BAD, GOOD)
    test(True)
    stop("current", CLAIM, [])
    print("\nAll three hook checks matched expectations. No model was called.")


if __name__ == "__main__":
    require(sys.version_info >= (3, 9), "Use Python 3.9 or newer")
    require(CLI.is_file(), "Keep examples/ beside plugins/ in the Living Runtime project.")
    with tempfile.TemporaryDirectory(prefix="lr-col-") as folder:
        demo(Path(folder).resolve())
