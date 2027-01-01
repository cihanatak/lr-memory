"""The mind panel reads its numbers from files: these tests write a small layout through the plugins' own log
functions (plus a hand-written transcript) in a temp folder and check that the collected numbers are exactly what was
written, that the blind window leaves no trace, and that the page loads nothing from the network."""
import ast
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugins" / "mind" / "scripts"))
sys.path.insert(0, str(ROOT / "plugins" / "col" / "scripts"))

sys.path.insert(0, str(ROOT / "docs"))

import make_aims  # noqa: E402
from col import common as col_common  # noqa: E402
from mind import __version__, aims, collect, render  # noqa: E402

SID = "cccc1111-2222-3333-4444-555566667777"


def asst(at, rid, *blocks, side=False, tokens=(10, 100, 5)):
    return {"parentUuid": None, "isSidechain": side, "type": "assistant", "timestamp": at, "requestId": rid,
            "message": {"id": rid, "role": "assistant", "content": list(blocks),
                        "usage": {"input_tokens": tokens[0], "cache_read_input_tokens": tokens[1],
                                  "cache_creation_input_tokens": tokens[2], "output_tokens": 7}}}


def bash(tid, cmd):
    return {"type": "tool_use", "id": tid, "name": "Bash", "input": {"command": cmd}}


def res(at, tid, text, err=False):
    return {"parentUuid": None, "isSidechain": False, "type": "user", "timestamp": at, "message": {
        "role": "user", "content": [{"type": "tool_result", "tool_use_id": tid, "content": text, "is_error": err}]}}


def user(at, text):
    return {"parentUuid": None, "isSidechain": False, "type": "user", "timestamp": at,
            "message": {"role": "user", "content": text}}


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def transcript_rows(day="2026-10-20"):
    t = lambda h, m=0: f"{day}T{h:02d}:{m:02d}:00.000Z"  # noqa: E731
    return [
        user(t(10), "run the tests"),
        asst(t(10, 1), "r1", bash("a1", "pytest -q 12")),
        res(t(10, 2), "a1", "1 failed, 3 passed"),
        asst(t(10, 3), "r2", bash("a2", "pytest   -q 13")),
        res(t(10, 4), "a2", "boom", err=True),  # same key: a second failure in a row
        asst(t(10, 5), "r3", bash("a3", "pytest -q 14")),
        res(t(10, 6), "a3", "Traceback (most recent call last):\n  x"),  # third in a row
        asst(t(10, 7), "r4", bash("a4", "pytest -q 15")),
        res(t(10, 8), "a4", "4 passed"),  # success resets the key
        asst(t(10, 9), "r4", {"type": "text", "text": "Hipotez [a]: cache\n  Hypothesis [b]: env\nnot one"}),
        {"parentUuid": None, "isSidechain": False, "type": "user", "timestamp": t(11), "isCompactSummary": True,
         "message": {"role": "user", "content": "This session is being continued..."}},
        asst(t(11, 1), "r5", {"type": "tool_use", "id": "s1", "name": "Skill", "input": {"skill": "scnc"}}),
        asst(t(11, 2), "r6", {"type": "tool_use", "id": "a5", "name": "Bash", "input": {
            "command": "python episodes/archive.py nasıl yapmıştık",
            "description": "Hipotez [x]: 3 sonuç; Hipotez [y]: 0 sonuç"}}),  # one more hypothesis line
        res(t(11, 3), "a5", "found 3"),
        asst(t(11, 4), "r7", bash("a6", "pytest -q 99"), side=True),  # a subagent's row: left out
        res(t(11, 5), "a6", "9 failed"),
    ]


@pytest.fixture
def lay(tmp_path, monkeypatch):
    col_dir = tmp_path / "col"
    monkeypatch.setattr(col_common, "DATA", col_dir)
    projects = tmp_path / "projects"
    write_jsonl(projects / "proj" / f"{SID}.jsonl", transcript_rows())
    mem = tmp_path / "memory"
    mem.mkdir()
    (mem / "MEMORY.md").write_text("# Index\n- a\n", encoding="utf-8")
    (mem / "rule-a-2026-10-01.md").write_text("---\nname: a\ntype: feedback\ncue: pytest\n---\nbody\n",
                                               encoding="utf-8")
    (mem / "rule-b.md").write_text("---\nname: b\nmetadata:\n  type: project\n  cue_words: x\n---\nbody\n",
                                   encoding="utf-8")
    (mem / "rule-c.md").write_text("no frontmatter\n", encoding="utf-8")
    ep = tmp_path / "episodes"
    for s, name in (("s1", "2026-10-26T203220Z"), ("s1", "2026-10-27T095037Z"), ("s2", "2026-10-27T104758Z")):
        (ep / s).mkdir(parents=True, exist_ok=True)
        (ep / s / f"{name}.json").write_text("{}", encoding="utf-8")
    sl = tmp_path / "sleep"
    sl.mkdir()
    for name in ("2026-10-23.json", "2026-10-23.md", "2026-10-24.json"):
        (sl / name).write_text("{}", encoding="utf-8")
    (sl / "candidates.json").write_text(json.dumps({"x.md": {}, "y.md": {}}), encoding="utf-8")
    cfg = {"data": [str(col_dir)], "episodes": str(ep), "sleep": str(sl), "transcripts": str(projects),
           "memory": [str(mem)], "mind": str(tmp_path / "mind")}
    return tmp_path, cfg


def write_logs():
    log = col_common.log
    log("checks", {"session": "s", "calls": 2, "problems": []})
    log("checks", {"session": "s", "calls": 1, "problems": ["no such commit"]})
    log("checks", {"session": "s", "calls": 3, "problems": []})
    log("guard", {"session": "s", "tool": "Write", "rule": "x"})
    log("secrets", {"session": "s", "found": [{"kind": "aws", "file": "a.py", "line": 3, "fp": "x"}]})
    log("secrets", {"timeout": "diff --cached -U0"})  # nothing was stopped here
    log("cue", {"session": "s", "tool": "Bash", "rules": ["a", "b"]})
    log("cue", {"session": "s", "tool": "Bash", "rules": ["c"]})
    log("scnc_cue", {"session": "s", "command": "pytest"})
    log("scnc_cue", {"session": "s", "command": "pytest", "again": 3})
    log("intent", {"session": "s", "verdict": "ok", "tokens": 100})
    log("intent", {"session": "s", "verdict": "misread", "tokens": 250})
    log("predictions", {"type": "prediction", "session": "s", "key": "k1", "text": "3 passed"})
    log("predictions", {"type": "prediction", "session": "s", "key": "k2", "text": "2 passed"})
    log("predictions", {"type": "prediction", "session": "s", "key": "k3", "text": "1 passed"})
    log("predictions", {"type": "result", "session": "s", "key": "k1", "verdict": "held"})
    log("predictions", {"type": "result", "session": "s", "key": "k2", "verdict": "missed"})
    log("predictions", {"type": "result", "session": "s", "key": "k2", "verdict": "contradicted"})
    log("brevity", {"session": "s"})
    log("mystery", {"session": "s"})


def test_numbers_equal_what_was_written(lay):
    tmp, cfg = lay
    write_logs()
    d = collect.collect(collect.resolve(cfg))
    m = d["metrics"]
    assert d["blind"] == {"active": False}
    assert (m["checks"]["value"], m["claims_caught"]["value"]) == (3, 1)
    assert m["guard_stopped"]["value"] == 1 and m["secrets_stopped"]["value"] == 1
    assert (m["cue_reminders"]["value"], m["cue_rules"]["value"]) == (2, 3)
    assert (m["scnc_reminders"]["value"], m["scnc_third_after"]["value"]) == (1, 1)
    assert (m["intent_looks"]["value"], m["intent_turned_back"]["value"], m["intent_tokens"]["value"]) == (2, 1, 350)
    assert [m[k]["value"] for k in ("pred_recorded", "pred_held", "pred_missed", "pred_open")] == [3, 1, 1, 1]
    assert m["pred_uncompared"]["value"] == 0 and m["pred_hit"]["value"] == 0.5
    assert m["pred_contradicted"]["value"] == 1  # counted on its own, as neither held nor missed
    assert d["logs"]["mystery"]["value"] == 1 and d["logs"]["brevity"]["value"] == 1  # unknown logs still listed
    assert sum(v for _, v in d["logs"]["checks"]["series"]) == 3
    assert all(m[k]["source"] for k in ("checks", "cue_rules", "pred_held"))
    # the transcript
    assert m["shell_calls"]["value"] == 5  # the side chain's call is left out
    assert m["shell_failures"]["value"] == 3
    assert (m["streak2"]["value"], m["streak3"]["value"]) == (1, 1)
    assert m["calls"]["value"] == 6  # r4 is one request over two rows
    assert m["context_median"]["value"] == 115
    assert m["compactions"]["value"] == 1 and m["compactions"]["series"] == [["2026-10-20", 1]]
    assert m["hypothesis_lines"]["value"] == 3  # two in the text, one in a call's description
    assert m["skill_calls"]["value"] == {"scnc": 1} and m["scnc_skill_calls"]["value"] == 1
    assert m["recall_searches"]["value"] == 1
    assert m["sessions_active"]["value"] == 1 and m["sessions_on_record"]["value"] == 1
    # memory, episodes, sleep
    assert m["rules"]["value"] == 3 and m["rules_with_cue"]["value"] == 2
    assert m["rules_by_type"]["value"] == {"feedback": 1, "project": 1, "-": 1}
    assert ["2026-10-01", 1] in m["rules_added"]["series"]
    assert m["index_lines"]["value"] == 2
    assert (m["episodes"]["value"], m["episode_sessions"]["value"]) == (3, 2)
    assert (m["sleep_passes"]["value"], m["candidates"]["value"]) == (2, 2)
    # the cache is written and a second run reads the same numbers from it
    assert (tmp / "mind" / "cache.json").is_file()
    again = collect.collect(collect.resolve(cfg))
    assert again["metrics"]["streak2"]["value"] == 1 and again["scan"]["scanned_now"] == 0


def test_a_night_that_failed_is_a_try_and_not_a_pass(lay):
    """The nightly pass writes last_run before it asks the model, so a failed night has one as well."""
    tmp, cfg = lay
    write_logs()
    sl = tmp / "sleep"
    done, tried = "2026-10-25T01:30:00+00:00", "2026-10-28T01:30:00+00:00"
    (sl / "state.json").write_text(json.dumps({"last_run": tried, "projects": {"a": "2026-10-24T01:30:00+00:00",
                                                                               "b": done}}), encoding="utf-8")
    m = collect.collect(collect.resolve(cfg))["metrics"]
    assert (m["sleep_last"]["value"], m["sleep_try"]["value"]) == ("2026-10-25T01:30:00Z", "2026-10-28T01:30:00Z")
    (sl / "state.json").write_text(json.dumps({"last_run": tried}), encoding="utf-8")  # every night so far failed
    m = collect.collect(collect.resolve(cfg))["metrics"]
    assert (m["sleep_last"]["value"], m["sleep_last"]["status"]) == (None, "unmeasured")
    assert m["sleep_try"]["value"] == "2026-10-28T01:30:00Z"
    # a layout without state.json: the newest report is the last finished pass, the log's time is the try
    (sl / "state.json").unlink()
    (sl / "last-run.log").write_text("ModelFailed", encoding="utf-8")
    wrote = collect.datetime(2026, 10, 24, 4, 41).timestamp()  # the day it is named for, local time
    os.utime(sl / "2026-10-24.json", (wrote, wrote))
    m = collect.collect(collect.resolve(cfg))["metrics"]
    assert m["sleep_last"]["value"] == collect.iso(wrote)
    assert m["sleep_try"]["value"] > m["sleep_last"]["value"]


def test_a_rule_reminded_twice_is_one_rule_and_new_rules_are_the_last_30_days(lay):
    tmp, cfg = lay
    write_logs()
    before = collect.collect(collect.resolve(cfg))["metrics"]
    col_common.log("cue", {"session": "s", "tool": "Bash", "rules": ["a", "c"]})
    (tmp / "memory" / f"rule-new-{collect.day(time.time() - 5 * 86400)}.md").write_text("x\n", encoding="utf-8")
    (tmp / "memory" / f"rule-old-{collect.day(time.time() - 45 * 86400)}.md").write_text("x\n", encoding="utf-8")
    m = collect.collect(collect.resolve(cfg))["metrics"]
    assert (m["cue_reminders"]["value"], m["cue_rules"]["value"]) == (3, 3)
    assert m["rules"]["value"] == before["rules"]["value"] + 2
    assert m["rules_added"]["value"] == before["rules_added"]["value"] + 1
    assert sum(v for _, v in m["rules_added"]["series"]) == m["rules"]["value"]


def test_the_independent_reader_counts_what_it_read_and_passed_on(lay):
    tmp, cfg = lay
    write_logs()
    assert collect.collect(collect.resolve(cfg))["metrics"]["reader_looks"]["status"] == "missing"
    col_common.log("refute", {"session": "s", "limited": "weekly limit"})
    m = collect.collect(collect.resolve(cfg))["metrics"]
    assert m["reader_looks"]["value"] == 0 and m["reader_objections"]["status"] == "unmeasured"
    for told in (0, 2, 1):
        col_common.log("refute", {"session": "s", "told": told, "woke": told > 1})
    m = collect.collect(collect.resolve(cfg))["metrics"]
    assert (m["reader_looks"]["value"], m["reader_objections"]["value"]) == (3, 3)


def test_the_page_opens_with_what_really_happened(lay):
    """29 Dec: "it must show the user that LR, COL and scnc are of real use". One row per event, each from a log, and a
    label that says no more than its row shows."""
    tmp, cfg = lay
    write_logs()
    log = col_common.log
    log("guard", {"session": "s", "tool": "Write", "rule": "live-probe"})  # the author's own try
    log("refute", {"session": "s", "told": 2, "woke": True, "problems": [
        {"kind": "wrong", "effect": "changes a decision", "quote": "12 tests pass", "correct": "2 tests pass"},
        {"kind": "overstated", "effect": "minor", "quote": "x", "correct": "y"}]})
    log("refute", {"session": "s", "told": 0, "problems": [{"effect": "wrong impression", "quote": "never told"}]})
    log("refute", {"session": "s", "limited": "weekly limit"})  # no answer was read here
    for kind in ("path", "commit", "tests", "stale-tests", "no-tools", "commit-claim"):  # what COL's claim check writes
        log("outcomes", {"session": "s", "kind": kind, "label": "right", "what": f"a {kind} nobody made"})
    log("outcomes", {"session": "s", "kind": "tests", "label": "unclear", "what": "nobody knows"})
    log("outcomes", {"session": "s", "kind": "screen", "label": "right", "what": "page.html"})
    log("inquiry", {"session": "s", "event": "nudge", "check": "pytest"})
    log("inquiry", {"session": "s", "event": "passed", "check": "pytest", "nudged": True})
    log("inquiry", {"session": "s", "event": "passed", "check": "ruff", "nudged": False})
    log("predictions", {"type": "result", "kind": "hypothesis", "session": "s", "key": "h", "prediction": "the cache", "text": "41",
                        "verdict": "missed"})
    for task, why in (("a", "nothing to wake"), ("daily", "ran already"), ("daily", "ran already")):
        log("ended", {"task": task, "why": why})
    today = collect.day(time.time())
    log("promises", {"event": "made", "session": "s", "due": today, "quote": "I will look today"})
    log("promises", {"event": "delivered", "session": "s", "due": today})
    log("promises", {"event": "delivered", "session": "s", "due": collect.day(time.time() - 2 * 86400)})
    for words, held in ((321, True), (270, False), (400, True), (410, False), (500, True)):  # shorter, not shorter, unknown
        log("brevity", {"session": "b", "words": words, "limit": 247, "held": held})
    reports = tmp / "sleep" / "reports"
    reports.mkdir()
    (reports / "2026-10-27_0430.json").write_text(json.dumps({"at": "2026-10-27T01:30:00Z", "projects": [{"project": "proj", "applied": [
        {"action": "add", "file": "short.md", "title": "Short answers", "basis": "directive"},
        {"action": "update", "file": "short.md", "title": "Short answers, still", "basis": "directive"},
        {"action": "add", "file": "printer.md", "title": "The printer is ASCII only", "basis": "fact"},
        {"action": "update", "file": "rule-a.md", "title": "", "basis": "lesson"},
        {"action": "retire", "file": "old.md", "title": "Old", "basis": "lesson"}]}]}), encoding="utf-8")
    folders = [tmp / p / "memory" for p in ("other", "proj")]  # the same file name in two projects
    for folder, words in zip(folders, ("Not this one", "Look before you leap")):
        folder.mkdir(parents=True)
        (folder / "rule-a.md").write_text(f'---\nname: a\ndescription: "{words}"\n---\nx\n', encoding="utf-8")
    cfg = {**cfg, "probe_rules": ["live-probe"], "idle_skip": ["nothing to wake"], "memory": [str(f) for f in folders]}
    d = collect.collect(collect.resolve(cfg))
    got = sorted((e["part"], e["kind"], e["text"], e["n"]) for e in d["helps"]["events"])
    claims = [("COL", "claim", f"a {k} nobody made", 1) for k in ("path", "commit", "tests", "stale-tests", "no-tools", "commit-claim")]
    assert got == sorted([
        ("LR", "said", "Short answers", 1), ("LR", "added", "Short answers, still", 1), ("LR", "fact", "The printer is ASCII only", 1),
        ("LR", "lesson", "Look before you leap", 1), ("LR", "idle", "daily", 2), ("LR", "promise", "I will look today", 1),
        ("LR", "late", "", 1), ("COL", "sentence", "12 tests pass", 1), *claims, ("COL", "screen", "page.html", 1),
        ("COL", "guard", "x", 1), ("COL", "key", "aws", 1), ("COL", "short", "321 → 270", 1), ("scnc", "ruled_out", "the cache", 1), ("scnc", "solved", "pytest", 1)])
    assert len(d["helps"]["asks"]) == 2  # the nudge, and write_logs' scnc_cue row without "again"
    assert all(e["source"] and e["at"] for e in d["helps"]["events"]) and d["helps"]["broken"] == []
    assert len(d["helps"]["ticks"]) == len(got) and sum(t[3] for t in d["helps"]["ticks"]) == len(got) + 1
    assert len(d["helps"]["read"]) == 2
    assert (d["metrics"]["guard_stopped"]["value"], d["metrics"]["secrets_stopped"]["value"]) == (1, 1)
    assert d["helps"]["trend"] == []  # these reports do not count corrections, so nothing is drawn


def test_one_part_cannot_push_another_off_the_page_and_an_odd_row_costs_only_its_log(lay, monkeypatch):
    from mind import helps
    tmp, cfg = lay
    write_logs()
    monkeypatch.setattr(helps, "KEPT", 3)
    for n in range(8):
        col_common.log("guard", {"session": "s", "rule": f"r{n}"})
    col_common.log("promises", {"event": "delivered", "session": "s", "due": ["not", "a", "day"]})
    col_common.log("brevity", {"session": ["no", "name"], "words": 300, "held": True})
    col_common.log("refute", {"told": 1, "problems": 3})
    col_common.log("secrets", {"found": True})
    with open(tmp / "col" / "outcomes.jsonl", "a", encoding="utf-8") as f:  # as JSON escapes it
        f.write(json.dumps({"at": "2026-12-29T10:00:00Z", "label": "right", "kind": "tests", "what": "half an emoji \ud83d"}) + "\n")
    d = collect.collect(collect.resolve(cfg))["helps"]
    assert len([e for e in d["events"] if e["part"] == "COL"]) == 3 and len([t for t in d["ticks"] if t[1] == "COL"]) == 11
    assert [b.split(":")[0] for b in d["broken"]] == ["lengths"] and not [e for e in d["events"] if e["kind"] in ("promise", "late")]
    render.page(collect.collect(collect.resolve(cfg))).encode("utf-8")  # nothing on the page that a file cannot hold


def test_a_card_is_measured_when_the_page_is_made_and_a_broken_one_says_so(lay, tmp_path):
    n = tmp_path / "n.txt"
    good = tmp_path / "card.py"
    good.write_text("import json, pathlib\nprint(json.dumps({'name': 'w', 'at': 'now', 'goal': 'g</script>', 'where': [{'what': 'left', "
                    "'is': pathlib.Path(r'" + str(n) + "').read_text()}]}))", encoding="utf-8")
    cmd = lambda *a: {"name": a[0], "cmd": [sys.executable, *map(str, a[1:])]}
    lay[1]["cards"] = [cmd("w", good), cmd("broken", tmp_path / "none.py"), cmd("empty", "-c", "print('{}')"), {"name": "odd"}]
    for left in ("3", "2"):
        n.write_text(left)
        got = collect.cards(lay[1])
        assert got[0]["where"][0]["is"] == left
        assert got[1:] == [{"name": "broken", "failed": True}, {"name": "empty", "failed": True}]
    assert "g</script>" not in render.page({"cards": got})


def test_a_slow_card_does_not_hold_the_page(lay, monkeypatch):
    monkeypatch.setattr(collect, "CARD", 1)
    lay[1]["cards"] = [{"name": "slow", "cmd": [sys.executable, "-c", "import time; time.sleep(20)"]}]
    began = time.time()
    assert collect.cards(lay[1]) == [{"name": "slow", "failed": True}] and time.time() - began < 8


def test_a_card_written_loosely_is_drawn_all_the_same(lay):
    said = {"name": "w", "where": [{"what": "left", "is": 3}, "odd"], "blocked": "a review", "yours": None, "changed": {"count": 2, "last": "one"}}
    lay[1]["cards"] = [{"name": "w", "cmd": [sys.executable, "-c", f"print({json.dumps(said)!r})"]}]
    [got] = collect.cards(lay[1])
    assert got["where"] == [{"what": "left", "is": "3"}] and (got["blocked"], got["yours"]) == (["a review"], [])
    assert got["changed"] == {"count": 2, "last": ["one"]} and got["next"] == ""


def test_what_a_card_starts_does_not_hold_the_page_either(lay, monkeypatch):
    monkeypatch.setattr(collect, "CARD", 1)
    lay[1]["cards"] = [{"name": "w", "cmd": [sys.executable, "-c", "import subprocess, sys; subprocess.run([sys.executable, '-c', "
                                             "'import time; time.sleep(9)'])"]}]
    began = time.time()
    assert collect.cards(lay[1]) == [{"name": "w", "failed": True}] and time.time() - began < 6


def test_an_answer_that_was_not_read_is_never_counted_as_clean(lay):
    """The old truth score said 1.00 in every week that had nothing to measure (2,258 rows of 2,258)."""
    tmp, cfg = lay
    write_logs()
    (tmp / "col" / "refute.jsonl").unlink(missing_ok=True)
    log = col_common.log

    def seen():
        d = collect.collect(collect.resolve(cfg))
        return sorted(s for _, s in d["helps"]["truth"]), render.page(d)

    log("refute", {"session": "s", "event": "skipped", "why": "budget"})
    log("refute", {"session": "s", "limited": "weekly limit"})
    log("refute", {"session": "s", "event": "skipped", "why": "late", "draft": True})  # its answer has its own row
    log("refute", {"session": "s", "event": "answer", "corrected": 1, "of": 2})  # not a reading
    log("refute", {"session": "s", "claims": 0, "problems": []})  # nothing in it could be checked
    assert seen()[0] == ["unread", "unread"]
    bad = [{"effect": "wrong impression", "quote": "a", "correct": "b"}]
    log("refute", {"session": "s", "claims": 9, "problems": []})
    log("refute", {"session": "s", "claims": 9, "problems": [{**bad[0], "effect": "minor"}]})
    log("refute", {"session": "s", "claims": 9, "problems": bad, "told": 1})
    log("refute", {"session": "s", "claims": 9, "problems": bad, "draft": True})
    states, page = seen()
    assert states == ["caught", "clean", "clean", "misled", "unread", "unread"]
    assert "An answer that was not read does not count as clean" in page


def test_the_weekly_corrections_come_from_reports_that_count_them(lay):
    tmp, cfg = lay
    for day, said, fixed in (("2026-10-26", 40, 3), ("2026-10-27", 20, 2), ("2026-11-02", 10, 0)):
        (tmp / "sleep" / f"{day}.json").write_text(json.dumps({"date": day, "messages": said, "corrections": [{}] * fixed}),
                                                   encoding="utf-8")
    d = collect.collect(collect.resolve(cfg))
    assert d["helps"]["trend"] == [{"week": "2026-10-26", "messages": 60, "corrections": 5, "nights": 2},
                                   {"week": "2026-11-02", "messages": 10, "corrections": 0, "nights": 1}]


def test_a_recall_is_an_event_only_when_a_reader_brought_an_answer(tmp_path):
    def call(i, args):
        return {"type": "assistant", "timestamp": f"2026-12-29T10:0{i}:00Z", "message": {"id": f"m{i}", "content": [
            {"type": "tool_use", "id": f"t{i}", "name": "Skill", "input": {"skill": "lr-memory:recall", "args": args}}]}}

    def back(i, text):
        return {"type": "user", "timestamp": f"2026-12-29T10:0{i}:30Z", "message": {"content": [
            {"type": "tool_result", "tool_use_id": f"t{i}", "content": [{"type": "text", "text": text}]}]}}
    head = 'Skill "recall" completed (forked execution).\n\nResult:\n'
    rows = [call(1, "Question: Which port did we pick? Project: shop."),
            back(1, head + "NOTE: the agent 'x' that this skill names is not loaded.\nPort 8080, 3 Oct 12:00 (ab12cd34:7)."),
            call(2, "What about the logo?"), back(2, head + "Kayıtta bu konuda bir karar bulunmuyor."),
            call(3, "old way"), back(3, "Launching skill: recall"),
            call(4, "And the font?"), back(4, head + "API Error: 529 overloaded"),
            call(5, "The tax?"), back(5, head + "**Not in the record.** The closest row is 3f2a9c1e:5852.")]
    f = tmp_path / "s.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    asked = collect.scan_transcript(f)["asked"]
    assert [(q, a) for _, q, a in asked] == [("Which port did we pick?", "Port 8080, 3 Oct 12:00 (ab12cd34:7).")]


def test_a_page_that_cannot_be_replaced_is_left_as_it_was(tmp_path, monkeypatch, capsys):
    import panel
    out = tmp_path / "panel.html"
    out.write_text("the old page", encoding="utf-8")
    monkeypatch.setattr(panel, "build", lambda cfg, transcripts: collect.collect(collect.resolve({
        "data": [str(tmp_path / "none")], "episodes": str(tmp_path), "sleep": str(tmp_path / "none"), "memory": [],
        "transcripts": str(tmp_path / "none"), "mind": str(tmp_path / "mind")})))
    monkeypatch.setattr(panel.os, "replace", lambda *a: (_ for _ in ()).throw(PermissionError("open elsewhere")))
    assert panel.main(["--out", str(out), "--no-transcripts"]) == 1
    assert out.read_text(encoding="utf-8") == "the old page" and "cannot be replaced" in capsys.readouterr().out
    assert "<html" in (tmp_path / "panel.html.part").read_text(encoding="utf-8")


def test_every_event_and_effect_has_its_words_in_both_languages():
    from mind.effects import EFFECTS
    source = (ROOT / "plugins" / "mind" / "scripts" / "mind" / "helps.py").read_text(encoding="utf-8")
    named = set(re.findall(r'"(\w+)"', source))
    assert set(render.KINDS) <= named and set(re.findall(r'"(?:LR|COL|scnc)", "(\w+)"', source)) <= set(render.KINDS)
    assert all(len(v) == 2 and all(v) for v in render.KINDS.values())
    assert set(render.TEXT["tr"]) == set(render.TEXT["en"])
    for e in EFFECTS:
        fields = [e["title"], e["note"]] + ([e["base"], e["by"]] if e["without"] is not None else [])
        assert all(x["tr"] and x["en"] for x in fields) and (ROOT / e["evidence"]).exists(), e["title"]["en"]


def test_blind_window_leaves_no_trace(lay):
    tmp, cfg = lay
    col_dir = Path(cfg["data"][0])
    before, after = "2026-05-10T12:00:00Z", "2026-07-15T12:00:00Z"
    write_jsonl(col_dir / "intent.jsonl", [{"at": before, "session": "s", "verdict": "ok", "tokens": 40},
                                           {"at": after, "session": "s", "verdict": "misread", "tokens": 987654321}])
    write_jsonl(col_dir / "checks.jsonl", [{"at": before, "session": "s", "problems": []},
                                           {"at": after, "session": "s", "problems": ["x"]},
                                           {"at": after, "session": "s", "problems": ["y"]}])
    extra = tmp / "shadow.jsonl"
    write_jsonl(extra, [{"at": "2026-09-01T00:00:00Z", "check": "x"}])
    # transcripts: one session before the cut, one after it with a sentinel context size and a compaction
    write_jsonl(Path(cfg["transcripts"]) / "proj" / f"{SID}.jsonl", transcript_rows("2026-05-10"))
    late = transcript_rows("2026-08-20")
    late[1] = asst("2026-08-20T10:01:00.000Z", "r1", bash("a1", "pytest -q 12"), tokens=(987654, 0, 0))
    write_jsonl(Path(cfg["transcripts"]) / "proj" / "dddd.jsonl", late)
    (Path(cfg["episodes"]) / "s3").mkdir()
    (Path(cfg["episodes"]) / "s3" / "2026-08-21T101010Z.json").write_text("{}", encoding="utf-8")
    cfg["blind"] = {"from": "2026-06-01T00:00:00Z", "until": "2099-01-01T00:00:00Z",
                    "note": {"en": "hidden"}, "heartbeat_extra": [str(extra)]}
    d = collect.collect(collect.resolve(cfg))
    m = d["metrics"]
    out = json.dumps(d, ensure_ascii=False)
    html = render.page(d, "en")
    for text in (out, html):
        assert "987654321" not in text and "987654" not in text
        assert "2026-07-15" not in text
    assert m["intent_tokens"]["value"] == 40 and m["intent_tokens"]["blind"] is True
    assert m["checks"]["value"] == 1 and m["claims_caught"]["value"] == 0
    assert m["streak2"]["value"] == 1 and m["shell_calls"]["value"] == 5  # only the session before the cut
    assert m["context_median"]["value"] == 115
    assert all(day < "2026-06-01" for day, _ in m["calls"]["series"])
    # structural numbers keep every row
    assert m["compactions"]["value"] == 2 and m["sessions_active"]["value"] == 2
    assert m["episodes"]["value"] == 4
    assert m["heartbeat"]["as_of"] == "2026-09-01T00:00:00Z"
    # a file read for the heartbeat gives the one heartbeat number; its own newest time is not on the page
    beat = [s for s in d["sources"] if s["kind"] == "heartbeat"]
    assert len(beat) == 1 and beat[0]["newest"] is None and beat[0]["rows"] is None
    assert d["blind"]["active"] and d["blind"]["from"] == "2026-06-01T00:00:00Z"
    tr = [s for s in d["sources"] if s["kind"] == "transcripts"][0]
    assert tr["blind"] and tr["newest"] is None
    # outside the window the same rows count
    cfg["blind"]["until"] = "2026-07-01T00:00:00Z"
    open_ = collect.collect(collect.resolve(cfg))
    assert open_["metrics"]["intent_tokens"]["value"] == 40 + 987654321 and not open_["blind"]["active"]


def test_outside_list_and_exclude_logs(lay):
    tmp, cfg = lay
    write_logs()
    projects = Path(cfg["transcripts"])
    write_jsonl(projects / "C--Work-secret" / "eeee.jsonl", transcript_rows())
    write_jsonl(projects / "proj" / "deadbeef-0000.jsonl", transcript_rows())
    outside = tmp / "outside.json"
    outside.write_text(json.dumps({"folders": ["C:\\Work\\secret"], "sessions": ["deadbeef"]}), encoding="utf-8")
    cfg.update({"outside": str(outside), "exclude_logs": ["brevity"]})
    d = collect.collect(collect.resolve(cfg))
    assert d["metrics"]["shell_calls"]["value"] == 5 and d["metrics"]["sessions_on_record"]["value"] == 1
    assert [s for s in d["sources"] if s["kind"] == "transcripts"][0]["skipped_outside"] == 2
    assert "brevity" not in d["logs"]
    assert not any("brevity" in s["path"] for s in d["sources"])
    cache = (tmp / "mind" / "cache.json").read_text(encoding="utf-8")
    assert "secret" not in cache and "deadbeef" not in cache


def test_a_card_past_its_time_is_ended_with_all_it_started(lay, monkeypatch, tmp_path):
    """An open page measures again every minute; what a stalled card had started stayed behind each time."""
    monkeypatch.setattr(collect, "CARD", 2)
    alive = tmp_path / "alive.txt"
    child = f"import time\nwhile True:\n    open({str(alive)!r}, 'a').write('.')\n    time.sleep(0.1)"
    lay[1]["cards"] = [{"name": "w", "cmd": [sys.executable, "-c", f"import subprocess, sys; subprocess.run([sys.executable, '-c', {child!r}])"]}]
    assert collect.cards(lay[1]) == [{"name": "w", "failed": True}]
    time.sleep(0.5)
    seen = alive.stat().st_size
    time.sleep(0.7)
    assert seen and alive.stat().st_size == seen


def test_a_page_that_closes_ends_the_card_that_runs(lay, monkeypatch, tmp_path):
    monkeypatch.setattr(collect, "_closed", threading.Event())
    alive = tmp_path / "alive.txt"
    code = f"import time\nwhile True:\n    open({str(alive)!r}, 'a').write('.')\n    time.sleep(0.1)"
    lay[1]["cards"] = [{"name": "w", "cmd": [sys.executable, "-c", code]}, {"name": "next", "cmd": [sys.executable, "-c", code]}]
    got = []
    t = threading.Thread(target=lambda: got.append(collect.cards(lay[1])))
    t.start()
    for _ in range(100):
        if alive.exists() and alive.stat().st_size:
            break
        time.sleep(0.05)
    collect.end_cards()
    t.join(8)
    seen = alive.stat().st_size
    time.sleep(0.5)
    assert seen and alive.stat().st_size == seen and [c["failed"] for c in got[0]] == [True, True] and not collect._running


def test_a_card_that_says_nothing_is_in_the_way_shows_nothing(lay):
    said = {"name": "w", "where": [{"what": "files", "is": 0}, {"what": "backup finished", "is": False}], "blocked": False, "yours": {}, "next": False, "changed": {"count": "7", "last": ["a"]}}
    ask = lambda x: collect._card(x)
    got = ask(said)
    assert (got["blocked"], got["yours"], got["next"], got["changed"]["count"], [w["is"] for w in got["where"]]) == ([], [], "", 7, ["0", "False"])
    assert [ask({**said, "changed": {"count": c}})["changed"]["count"] for c in (7.0, "many", None, [1], float("inf"))] == [7, 0, 0, 0, 0]


def test_missing_sources_and_no_scorecard(tmp_path):
    nowhere = tmp_path / "nowhere"
    cfg = collect.resolve({"data": [str(nowhere / "col")], "episodes": str(nowhere / "ep"),
                           "sleep": str(nowhere / "sleep"), "transcripts": str(nowhere / "projects"),
                           "memory": [str(nowhere / "memory")], "mind": str(tmp_path / "mind")})
    d = collect.collect(cfg)
    m = d["metrics"]
    for k in ("checks", "pred_held", "episodes", "sleep_passes", "rules", "compactions", "streak2", "heartbeat"):
        assert m[k]["status"] == "missing" and m[k]["value"] is None, k
    assert collect.tilde(nowhere / "projects") in d["missing"]
    assert all(a["status"] == "unmeasured" and not a["on_card"] for a in d["aims"])
    html = render.page(d, "en")
    assert "not measured on this machine" in html and "</html>" in html
    assert "bu makinede ölçülmedi" in render.page(d, "tr")


def test_scorecard_language_fallback(lay):
    tmp, cfg = lay
    card = tmp / "card.json"
    card.write_text(json.dumps({"as_of": "2026-11-11", "aims": [
        {"id": 3, "status": "works", "measured": {"tr": "74 düzeltmenin 24'ü"}, "measured_on": "2026-11-11"},
        {"id": 5, "status": "bogus"}]}), encoding="utf-8")
    cfg["scorecard"] = str(card)
    got = {a["id"]: a for a in collect.collect(collect.resolve(cfg), transcripts=False)["aims"]}
    assert got[3]["status"] == "works" and got[3]["measured"] == {"tr": "74 düzeltmenin 24'ü",
                                                                 "en": "74 düzeltmenin 24'ü"}
    assert got[5]["status"] == "unmeasured" and got[1]["status"] == "unmeasured" and not got[1]["on_card"]
    assert len(got) == 13


def test_page_loads_nothing_from_the_network(lay):
    tmp, cfg = lay
    write_logs()
    for served in (False, True):
        html = render.page(collect.collect(collect.resolve(cfg)), "tr", served=served)
        assert not re.search(r"""(?:src|href)\s*=\s*["']?\s*(?:https?:)?//""", html, re.I)
        assert not re.search(r"""fetch\(\s*["'](?:https?:)?//""", html, re.I)
        assert "@import" not in html and "url(http" not in html


def test_painted_brain_is_embedded_and_falls_back(tmp_path):
    d = collect.collect(collect.resolve({"data": [str(tmp_path / "none")], "transcripts": str(tmp_path / "none"),
                                         "memory": [str(tmp_path / "none")], "mind": str(tmp_path / "mind")}))
    if render.BRAIN.is_file():
        assert "data:image/jpeg;base64," in render.page(d, "en")
    html = render.page(d, "en", brain=tmp_path / "no-such.jpg")
    assert "data:image/jpeg" not in html and '"brain": ""' in html and 'class="cortex"' in html


def test_paths_are_shown_from_the_home_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(collect.Path, "home", classmethod(lambda cls: tmp_path))
    assert collect.tilde(tmp_path / "col" / "cue.jsonl") == "~/col/cue.jsonl"
    assert collect.tilde(tmp_path) == "~"
    other = str(tmp_path) + "x"  # a folder whose name only starts like the home folder is left alone
    assert collect.tilde(other) == other
    m = collect.metric(1, "rows", [tmp_path / "a.jsonl"], {})
    assert m["source"] == ["~/a.jsonl"]


def test_config_paths_may_start_from_the_home_folder(monkeypatch, tmp_path):
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(tmp_path))
    cfg = collect.resolve({"data": ["~/col"], "episodes": "~/ep", "memory": ["~/mem"], "scorecard": "~/card.json",
                           "blind": {"heartbeat_extra": ["~/shadow.jsonl"]}})
    assert Path(cfg["data"][0]) == tmp_path / "col" and Path(cfg["episodes"]) == tmp_path / "ep"
    assert Path(cfg["memory"][0]) == tmp_path / "mem" and Path(cfg["scorecard"]) == tmp_path / "card.json"
    assert Path(cfg["blind"]["heartbeat_extra"][0]) == tmp_path / "shadow.jsonl"


def test_the_package_as_claude_code_loads_it():
    plugin = ROOT / "plugins" / "mind"
    manifest = json.loads((plugin / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "mind" and manifest["version"] == __version__
    entry = next(p for p in market["plugins"] if p["name"] == "mind")
    assert (ROOT / entry["source"]).resolve() == plugin.resolve()
    assert b"\r" not in (plugin / "scripts" / "run.sh").read_bytes()  # sh stops at a CRLF line end
    skill = (plugin / "skills" / "panel" / "SKILL.md").read_text(encoding="utf-8")
    front = skill.split("---")[1]
    assert re.search(r"^name: panel$", front, re.M)
    assert 200 < len(re.search(r"^description: (.+)$", front, re.M).group(1)) <= 1024
    assert 'sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" --open' in skill
    assert render.BRAIN.is_file() and render.BRAIN.stat().st_size < 400 * 1024  # it travels inside every page


def test_the_aims_pages_say_what_the_scorecard_says_and_the_readmes_lead_there():
    """docs/AIMS*.md are written by docs/make_aims.py from aims.py and docs/scorecard.json. A change in either source
    without running it again fails here."""
    card = json.loads((ROOT / "docs" / "scorecard.json").read_text(encoding="utf-8"))
    assert sorted(a["id"] for a in card["aims"]) == list(range(1, 14))
    assert all(a["status"] in aims.STATUSES for a in card["aims"])
    for lang, page, readme in (("en", "AIMS.md", "README.md"), ("tr", "AIMS.tr.md", "README.tr.md")):
        assert (ROOT / "docs" / page).read_text(encoding="utf-8") == make_aims.render(lang)
        text = (ROOT / readme).read_text(encoding="utf-8")
        assert f"(docs/{page})" in text


def test_modules_compile_as_python_39():
    files = list((ROOT / "plugins" / "mind" / "scripts").rglob("*.py"))
    assert len(files) >= 5  # panel.py and the mind package's four modules
    for f in files:
        src = f.read_text(encoding="utf-8")
        ast.parse(src, filename=str(f), feature_version=(3, 9))
        assert "from __future__ import annotations" in src, f


def test_aims_are_complete_in_both_languages():
    assert [a["id"] for a in aims.AIMS] == list(range(1, 14))
    for a in aims.AIMS:
        for field in ("aim", "analogy", "yardstick"):
            assert a[field]["tr"] and a[field]["en"]
    assert set(render.TEXT["tr"]) == set(render.TEXT["en"])
