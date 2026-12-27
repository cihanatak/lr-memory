"""The independent reader: what it may see, which objections count, and when the background hook runs."""
import json
import os
import subprocess
import sys

import pytest

from col import refute
from .colkit import COL

CLI = COL / "scripts" / "cli.py"
SID = "11111111-2222-3333-4444-555555555555"
REPLY = ("The scan is done. Errors rose from 306 to 446 in 74 minutes, about 2 a minute. The line has been up for 3 hours "
         "23 minutes and the signal is steady at 11.2 dB. The modem is not the cause. " + "More detail follows here. " * 12)
STUB = '''import json, os, sys
sys.stdin.reconfigure(encoding="utf-8")
open(os.environ["STUB_LOG"], "a", encoding="utf-8").write(json.dumps({"argv": sys.argv[1:], "prompt": sys.stdin.read()}) + "\\n")
print(open(os.environ["STUB_ANSWER"], encoding="utf-8").read())
'''


@pytest.fixture
def world(tmp_path):
    folder = tmp_path / "projects" / "p"
    folder.mkdir(parents=True)
    out = "Errors (pkts) 306 ... 446; interval 58 minutes; uptime 03:23:07 " + "." * 2000
    rows = [{"type": "user", "timestamp": "2026-01-02T10:00:00Z", "message": {"content": "why does the line drop?"}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Reading the modem."},
                                                          {"type": "tool_use", "id": "t", "name": "Bash", "input": {"command": "modem"}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t", "content": out}]}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": REPLY}]}}]
    path, at, data = folder / f"{SID}.jsonl", [], b""
    for r in rows:
        at.append(len(data))
        data += json.dumps(r).encode() + b"\n"
    path.write_bytes(data)
    (tmp_path / "stub.py").write_text(STUB, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC", "COL_"))}
    env.update({"COL_TRANSCRIPTS": str(tmp_path / "projects"), "COL_DATA": str(tmp_path / "data"), "COL_REFUTE": "on",
                "COL_REFUTE_SETTLE": "0", "COL_CLAUDE": json.dumps([sys.executable, str(tmp_path / "stub.py")]),
                "STUB_LOG": str(tmp_path / "stub.jsonl"), "STUB_ANSWER": str(tmp_path / "answer.json"), "PYTHONUTF8": "1"})
    return {"path": path, "at": at, "env": env, "tmp": tmp_path}


def cli(world, *args, stdin=""):
    return subprocess.run([sys.executable, str(CLI), *args], env=world["env"], input=stdin, capture_output=True, text=True,
                          encoding="utf-8", timeout=60)


def stop(world):
    return cli(world, "refute-hook", stdin=json.dumps({"hook_event_name": "Stop", "session_id": SID,
                                                       "transcript_path": str(world["path"])}))


def answer(world, *problems, said=None):
    body = {"result": said, "is_error": True} if said else {"structured_output": {"claims": 6, "problems": list(problems)}}
    (world["tmp"] / "answer.json").write_text(json.dumps({**body, "usage": {"input_tokens": 10}}), encoding="utf-8")


def problem(world, **more):
    return {"quote": "Errors rose from 306 to 446 in 74 minutes", "kind": "wrong", "row": world["at"][2],
            "record": "446; interval 58 minutes", "correct": "in 58 minutes", "effect": "misleads", **more}


def asked(world):
    f = world["tmp"] / "stub.jsonl"
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []


def test_the_brief_holds_the_last_answer_and_a_search_that_stops_before_it(world):
    with open(world["path"], "a", encoding="utf-8") as f:  # the user's /col:refute, and the turn that answers it
        f.write(json.dumps({"type": "user", "message": {"content": "<command-name>/col:refute</command-name>"}}) + "\n")
        f.write(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "I will check it."}, {
            "type": "tool_use", "id": "u", "name": "Bash", "input": {}}]}}) + "\n")
    brief = cli(world, "refute", SID).stdout
    assert "in 74 minutes" in brief and "why does the line drop?" in brief and "I will check it" not in brief
    assert f"evidence {SID} {world['at'][3]} search" in brief
    before = str(world["at"][3])
    assert "interval 58 minutes" in cli(world, "evidence", SID, before, "search", "306").stdout
    assert cli(world, "evidence", SID, before, "search", "signal is steady").stdout.startswith("0 matches")
    assert "interval 58" in cli(world, "evidence", SID, before, "read", str(world["at"][2])).stdout
    assert cli(world, "evidence", SID, before, "read", before).returncode == 1
    assert cli(world, "evidence", SID, before, "search", "[").returncode == 1


def test_a_backed_objection_wakes_the_session_and_the_correction_is_not_read_again(world):
    answer(world, problem(world))
    r = stop(world)
    assert r.returncode == 2 and "in 58 minutes" in r.stderr and r.stdout == ""
    call = asked(world)[0]
    assert call["argv"][call["argv"].index("--tools") + 1] == "Bash" and "disableAllHooks" in " ".join(call["argv"])
    with open(world["path"], "a", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "isMeta": True, "message": {"content": "COL (refute): ..."}}) + "\n")
        f.write(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "Correction: " + REPLY}]}}) + "\n")
    assert stop(world).returncode == 0 and len(asked(world)) == 1


def test_an_objection_the_record_does_not_bear_out_wakes_nobody(world):
    answer(world, problem(world, record="words that are not there"), problem(world, row=0), problem(world, row=world["at"][3]),
           problem(world, effect="minor"))
    r = stop(world)
    assert r.returncode == 0 and r.stderr == ""
    log = json.loads((world["tmp"] / "data" / "refute.jsonl").read_text(encoding="utf-8"))
    assert (log["said"], log["backed"], log["told"]) == (4, 1, 0)


def test_it_is_off_unless_asked_for_and_waits_out_a_usage_limit(world):
    answer(world, said="You've hit your weekly limit, resets Friday")
    assert stop(world).returncode == 0 and len(asked(world)) == 1
    world["env"]["COL_REFUTE"] = ""
    assert stop(world).returncode == 0 and len(asked(world)) == 1


def test_a_short_answer_or_one_read_lately_is_left_alone():
    a = {"reply": REPLY, "at": "t1", "request": "", "before": 1}
    assert refute.due("s", a, {}) and refute.due("s", a, {"refute_at": "t0", "refute_looked": 9e12})
    assert not refute.due("s", {**a, "reply": "Done, 3 tests passed."}, {})
    assert not refute.due("s", a, {"refute_at": "t1", "refute_looked": 9e12})
    assert not refute.due("s", a, {"refute_told": 1}) and not refute.due("s", a, {"refute_wait": 9e12})
