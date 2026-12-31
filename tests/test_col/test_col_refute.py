"""The independent reader: what it may see, which objections count, and when the background hook runs."""
import json
import os
import subprocess
import sys

import pytest

from col import common, hooks, refute
from .colkit import COL

CLI = COL / "scripts" / "cli.py"
SID = "11111111-2222-3333-4444-555555555555"
REPLY = ("The scan is done. Errors rose from 306 to 446 in 74 minutes, about 2 a minute. The line has been up for 3 hours "
         "23 minutes and the signal is steady at 11.2 dB. The modem is not the cause. " + "More detail follows here. " * 12)
STUB = '''import json, os, sys
sys.stdin.reconfigure(encoding="utf-8")
open(os.environ["STUB_LOG"], "a", encoding="utf-8").write(json.dumps({"argv": sys.argv[1:], "prompt": sys.stdin.read()}) + "\\n")
if os.environ.get("COL_EVIDENCE_SHARE"):  # it searched once
    open(os.environ["COL_EVIDENCE_SHARE"], "a").write("10\\n")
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
            "record": "446; interval 58 minutes", "correct": "in 58 minutes", "effect": "changes a decision", **more}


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


def add(world, *rows):
    with open(world["path"], "a", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)


def says(text):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}


def wake(stderr):
    """What Claude Code 2.1.235 makes of a background hook's code 2, as three real sessions wrote it on 28 Dec 2026."""
    return ("<task-notification>\n<summary>Stop hook feedback</summary>\n</task-notification>\n<system-reminder>\nStop hook "
            f'blocking error from command "Stop": {stderr}\n</system-reminder>')


def queued(stderr, operation="enqueue"):
    return {"type": "queue-operation", "operation": operation, "content": wake(stderr)}


def opened(stderr):
    """It found the conversation idle and opened a turn."""
    return {"type": "user", "origin": {"kind": "task-notification"}, "message": {"content": wake(stderr)}}


def joined(stderr):
    """It found the conversation at work."""
    return {"type": "attachment", "attachment": {"type": "queued_command", "prompt": wake(stderr)}}


def user(text, hour=11):
    return {"type": "user", "timestamp": f"2026-01-02T{hour}:00:00Z", "message": {"content": text}}


def context(world, prompt="go on"):
    """What the prompt hook adds to a message."""
    r = cli(world, "hook", stdin=json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": SID, "prompt": prompt,
                                             "transcript_path": str(world["path"])}))
    assert r.returncode == 0 and r.stderr == ""
    return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""


def later(world, seconds):
    """That much time has passed for what waits."""
    for f in (world["tmp"] / "data" / "state").glob("*.late-*.json"):
        kept = json.loads(f.read_text(encoding="utf-8"))
        f.write_text(json.dumps({**kept, "at": kept["at"] - seconds}), encoding="utf-8")


def log(world):
    return [json.loads(x) for x in (world["tmp"] / "data" / "refute.jsonl").read_text(encoding="utf-8").splitlines()]


def test_an_objection_that_changes_a_decision_wakes_the_session_and_is_told_once(world):
    answer(world, problem(world))
    r = stop(world)
    assert r.returncode == 2 and "in 58 minutes" in r.stderr and r.stdout == ""
    assert 'begins "The scan is done.' in r.stderr  # by then it may not be the last one
    call = asked(world)[0]
    assert call["argv"][call["argv"].index("--tools") + 1] == "Bash" and "disableAllHooks" in " ".join(call["argv"])
    add(world, queued(r.stderr), opened(r.stderr))
    assert context(world, wake(r.stderr)) == ""  # the wake itself brings no second copy
    assert context(world) == "" and log(world)[0]["woke"] is True  # nor does the next message, stopped with Esc or not


def test_the_correction_is_not_read_again_whenever_it_comes(world):
    answer(world, problem(world))
    r = stop(world)
    add(world, user("thanks"), says("You are welcome."), opened(r.stderr), says("Correction: " + REPLY))
    state = world["tmp"] / "data" / "state" / f"{SID}-refute.json"
    state.write_text(json.dumps({**json.loads(state.read_text()), "looked": 1}), encoding="utf-8")  # hours ago
    assert stop(world).returncode == 0 and len(asked(world)) == 1
    for between in ("Stop hook feedback:\nCOL: ...", "Base directory for this skill: x", "This session is being continued. " + r.stderr):
        add(world, {"type": "user", "isMeta": True, "message": {"content": between}}, says("Correction: " + REPLY))
        assert stop(world).returncode == 0 and len(asked(world)) == 1  # it is still the correction
    said = {"type": "queued_command", "commandMode": "prompt", "prompt": "and the modem?"}
    add(world, {"type": "attachment", "attachment": {**said, "origin": {"kind": "peer"}}}, says(REPLY))
    assert stop(world).returncode == 0 and len(asked(world)) == 1  # another session wrote
    add(world, {"type": "attachment", "timestamp": "2026-01-02T12:00:00Z", "attachment": said}, says(REPLY))
    assert stop(world).returncode == 2 and len(asked(world)) == 2  # the user asked something meanwhile
    assert "and the modem?" in asked(world)[1]["prompt"]


@pytest.mark.parametrize("message", ["<command-message>report</command-message>\n<command-name>/report</command-name>",
                                     [{"type": "image", "source": {"data": "A" * 3_200_000}}]])
def test_what_follows_a_correction_is_read_whatever_opens_it(world, message):
    answer(world, problem(world))
    r = stop(world)
    state = world["tmp"] / "data" / "state" / f"{SID}-refute.json"
    state.write_text(json.dumps({**json.loads(state.read_text()), "looked": 1}), encoding="utf-8")
    add(world, opened(r.stderr), says("Correction: 58."), {"type": "user", "message": {"content": message}}, says(REPLY))
    stop(world)
    assert len(asked(world)) == 2


def test_an_answer_is_read_once_and_a_summary_that_quotes_a_wake_opens_nothing(world):
    answer(world, problem(world, effect="misleads"))
    stop(world)
    state = world["tmp"] / "data" / "state" / f"{SID}-refute.json"
    state.write_text(json.dumps({**json.loads(state.read_text()), "looked": 1}), encoding="utf-8")  # hours ago
    note = {"type": "user", "origin": {"kind": "task-notification"}, "message": {"content": "<task-notification>a job ended</task-notification>"}}
    add(world, note, {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "v", "name": "Bash", "input": {}}]}})
    assert stop(world).returncode == 0 and len(asked(world)) == 1  # that turn ended without a word
    add(world, {"type": "user", "message": {"content": "This session is being continued. " + refute.message([], "0" * 8, "x")}}, says(REPLY))
    stop(world)
    assert len(asked(world)) == 2


def test_one_that_only_misleads_waits_for_the_users_next_message(world):
    answer(world, problem(world, effect="misleads"))
    r = stop(world)
    assert (r.returncode, r.stderr) == (0, "") and (log(world)[0]["told"], log(world)[0]["woke"]) == (1, False)
    for machine in ("<task-notification>a job ended</task-notification>", "Another Claude session sent a message: hi"):
        assert context(world, machine) == ""  # nobody may be reading that turn
    note = context(world, '<pasted_content id="1">a log</pasted_content> what is this?')
    assert "in 58 minutes" in note and "misleads" in note and not refute.WOKE.search(note)
    assert context(world) == ""  # once
    add(world, user("go on"), says(REPLY))
    answer(world)
    assert stop(world).returncode == 0 and len(asked(world)) == 2  # that answer is new, and read like any other


def test_both_messages_put_a_wrong_ground_before_the_work_that_rests_on_it():
    p = [{"quote": "The backup is complete", "effect": "changes a decision"}]
    assert "no step on it that cannot be undone" in " ".join(refute.aside(p).split()) and "changes a decision" in refute.aside(p)
    wake = refute.message(p, "0" * 8, "The backup is complete.")
    assert "rests on a wrong sentence, stop and tell them" in wake and "take up work the user stopped" in wake
    assert all("what you have already corrected" in x for x in (wake, refute.aside(p)))


def test_two_wakes_at_once_do_not_answer_for_each_other(world):
    answer(world, problem(world, correct="FIRST"))
    one = stop(world).stderr
    add(world, user("next"), says(REPLY))
    answer(world, problem(world, correct="SECOND"))
    two = stop(world).stderr
    add(world, queued(one), queued(two), user("and then", 12), joined(one), queued(one, "remove"), says("Done. Correction: 58."))
    later(world, 120)
    stop(world)
    assert context(world) == ""  # the first came, the second is still in the queue and comes by itself
    add(world, queued(two, "remove"))  # taken back out: it will not
    stop(world)
    note = context(world)
    assert "SECOND" in note and "FIRST" not in note and context(world) == ""


def test_a_wake_that_did_not_come_is_told_with_the_next_message(world):
    answer(world, problem(world))
    r = stop(world)
    stop(world)
    assert context(world) == ""  # sent a moment ago: it may not be in the transcript yet
    later(world, 120)
    assert context(world) == ""  # nor does the prompt hook look: opening the transcript can take longer than it has
    stop(world)
    note = context(world)
    assert "in 58 minutes" in note and not refute.WOKE.search(note) and context(world) == ""
    add(world, user("next"), says(REPLY))
    r = stop(world)
    add(world, queued(r.stderr))  # and the app was closed
    later(world, 120)
    stop(world)
    assert context(world) == ""
    later(world, refute.GAP)
    stop(world)
    assert "in 58 minutes" in context(world)


def test_two_hooks_that_settle_at_once_do_not_bring_a_told_objection_back(col_data, tmp_path, monkeypatch):
    path = tmp_path / "t.jsonl"
    path.write_text("{}\n", encoding="utf-8")
    refute.keep("s", [{"correct": "NOTE"}], mark="0" * 8)
    now = refute.time.time()
    monkeypatch.setattr(refute.time, "time", lambda: now + 120)

    def slow(*a):  # while this one waits for the transcript, the other settles and the user writes
        monkeypatch.setattr(refute, "fate", lambda *a: "")
        refute.settle("s", path)
        assert "NOTE" in refute.waiting("s")
        return ""
    monkeypatch.setattr(refute, "fate", slow)
    refute.settle("s", path)
    assert refute.waiting("s") == ""


def test_a_journal_that_cannot_be_written_stops_no_wake(world, col_data, monkeypatch, capsys):
    monkeypatch.setenv("COL_REFUTE", "on")
    monkeypatch.setenv("COL_REFUTE_SETTLE", "0")
    monkeypatch.setattr(common, "read_input", lambda: {"session_id": SID, "transcript_path": str(world["path"])})
    monkeypatch.setattr(refute, "ask", lambda *a: {"claims": 1, "tokens": 1, "problems": [problem(world)]})
    monkeypatch.setattr(common, "log", lambda *a: (_ for _ in ()).throw(PermissionError(13, "in use")))
    assert refute.hook() == 2 and "in 58 minutes" in capsys.readouterr().err


def test_a_wake_tells_everything_the_weightiest_first_and_can_be_asked_for_always(world):
    answer(world, problem(world, effect="misleads", correct="SECOND"), problem(world, correct="FIRST"))
    r = stop(world)
    assert r.returncode == 2 and 0 < r.stderr.index("FIRST") < r.stderr.index("SECOND")
    answer(world, problem(world, effect="misleads"))
    add(world, user("next"), says(REPLY))
    world["env"]["COL_REFUTE_WAKE"] = "all"
    assert stop(world).returncode == 2


def test_turned_off_nothing_is_said_and_the_note_needs_no_other_part_of_col(world):
    answer(world, problem(world, effect="misleads"))
    stop(world)
    world["env"]["COL_REFUTE"] = "off"
    assert context(world) == ""
    world["env"].update(COL_REFUTE="on", COL_PREDICT="off")
    assert "in 58 minutes" in context(world)


def test_the_note_and_the_reminder_come_together_and_a_broken_note_costs_nothing(monkeypatch, capsys):
    monkeypatch.setenv("COL_REFUTE", "on")
    monkeypatch.setattr(hooks.predict, "reminder", lambda *a: "DUE")
    refute.keep("s", [{"correct": "NOTE"}])
    hooks.prompt({"session_id": "s", "prompt": "go on"})
    both = capsys.readouterr().out
    assert "NOTE" in both and "DUE" in both
    monkeypatch.setattr(refute, "waiting", lambda *a: 1 / 0)
    hooks.prompt({"session_id": "s", "prompt": "go on"})
    assert "DUE" in capsys.readouterr().out


def test_what_waits_comes_three_answers_at_a_time_and_a_week_at_most(col_data, monkeypatch):
    now, ticks = refute.time.time(), iter(range(100, 200))
    monkeypatch.setattr(refute.time, "time_ns", lambda: next(ticks))  # the clock of Windows moves in steps
    for i in range(5):
        refute.keep("s", [{"correct": f"no {i}"}])  # a field the reader left out stops nothing
    refute.keep("other", [{"correct": "theirs"}])
    first, second = refute.waiting("s"), refute.waiting("s")
    assert all(x in first for x in ("no 0", "no 1", "no 2")) and "no 3" not in first
    assert "no 3" in second and "no 4" in second and refute.waiting("s") == ""
    monkeypatch.setattr(refute.time, "time", lambda: now + 6 * 86400)
    refute.keep("later", [{"correct": "x"}])
    assert "theirs" in refute.waiting("other")
    monkeypatch.setattr(refute.time, "time", lambda: now + 14 * 86400)
    assert refute.waiting("later") == ""  # eight days have passed
    refute.keep("s", [{"correct": "x"}])
    [f] = (col_data / "state").glob("s.late-*")
    f.write_text("broken", encoding="utf-8")
    assert refute.waiting("s") == "" and not list((col_data / "state").glob("*late*"))


def test_a_file_held_for_a_moment_loses_nothing(col_data, monkeypatch):
    real, refused = os.replace, []

    def held(a, b):
        if len(refused) % 3 < 2:
            refused.append(a)
            raise PermissionError(13, "in use")
        refused.append(None)
        return real(a, b)
    monkeypatch.setattr(refute.os, "replace", held)
    monkeypatch.setattr(refute.time, "sleep", lambda s: None)
    monkeypatch.setattr(refute.Path, "unlink", lambda self, **k: (_ for _ in ()).throw(PermissionError(13, "in use")))
    refute.keep("s", [{"correct": "x" * 5000}])
    note = refute.waiting("s")
    assert "xxx" in note and len(note) < 1500 and refute.waiting("s") == ""


def test_of_two_that_move_the_same_file_only_the_later_has_it(col_data, monkeypatch):
    refute.keep("s", [{"correct": "x"}])
    monkeypatch.setattr(refute.Path, "unlink", lambda self, **k: (_ for _ in ()).throw(FileNotFoundError()))
    assert refute.waiting("s") == ""  # the other one took it from under this one, and tells it


def test_an_objection_the_record_does_not_bear_out_wakes_nobody(world):
    answer(world, problem(world, record="words that are not there"), problem(world, row=0), problem(world, row=world["at"][3]),
           problem(world, effect="minor"))
    r = stop(world)
    assert r.returncode == 0 and r.stderr == ""
    [row] = log(world)
    assert (row["said"], row["backed"], row["told"]) == (4, 1, 0) and context(world) == ""


def test_it_is_off_unless_asked_for_and_waits_out_a_usage_limit(world):
    answer(world, said="You've hit your weekly limit, resets Friday")
    assert stop(world).returncode == 0 and len(asked(world)) == 1
    assert stop(world).returncode == 0 and len(asked(world)) == 1  # not tried again
    world["env"]["COL_REFUTE"] = ""
    add(world, user("next"), says(REPLY))
    assert stop(world).returncode == 0 and len(asked(world)) == 1


def test_a_short_answer_or_one_read_lately_is_left_alone():
    a = {"reply": REPLY, "at": "t1", "request": "", "before": 1}
    assert not refute.due(a, {"at": "t1", "looked": 1, "before": 1}) and refute.due(a, {"at": "t1", "looked": 1, "before": 0})
    assert refute.due(a, {}) and refute.due(a, {"at": "t0", "looked": 9e12}) and refute.due(a, {"at": "t1", "looked": 1})
    assert not refute.due({**a, "reply": "Done, 3 tests passed."}, {})
    assert not refute.due(a, {"at": "t1", "looked": 9e12})
