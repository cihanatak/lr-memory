"""The search index over past sessions: what goes in, what a search finds, what show prints."""
import json
import os
import sqlite3
import subprocess
import sys

from conftest import SCRIPTS, SID, row, typed, write
from lr_memory import archive, common, keys, note, sleep

FAKE_KEY = "sk-ant-" + "A" * 30  # built here so that this file never holds a key-shaped string


def _rows():
    return [
        row("user", "COL'un karşılaştırıcısı dk ile sn'yi karıştırıyor, düzelt", "2026-10-25T10:00",
            origin={"kind": "human"}),
        row("assistant", [{"type": "text", "text": "Root cause: the comparator matched numbers without their "
                                                   "units; now a duration is only compared with a duration."}],
            "2026-10-25T10:01"),
        row("assistant", [{"type": "tool_use", "id": "t1", "name": "Bash",
                           "input": {"command": "git commit -m 'unit'", "description": "Commit the comparator fix"}}],
            "2026-10-25T10:02"),
        row("user", [{"type": "tool_result", "tool_use_id": "t1", "content": "[master 0426749] Prediction ledger: "
                      "results are compared unit by unit\n 2 files changed"}], "2026-10-25T10:03"),
        row("assistant", [{"type": "tool_use", "id": "t1", "name": "Bash",  # the same call written twice
                           "input": {"command": "git commit -m 'unit'", "description": "Commit the comparator fix"}}],
            "2026-10-25T10:04"),
        row("assistant", [{"type": "tool_use", "id": "t2", "name": "Bash",
                           "input": {"command": 'sh "/x/scripts/run.sh" search comparator',
                                     "description": "Search the archive for the comparator"}}], "2026-10-25T10:05"),
        row("user", "<task-notification><result>Subagent report: the push scan got faster with a pickaxe prefilter."
                    "</result></task-notification>", "2026-10-25T10:06"),
        row("user", "This session is being continued from a previous conversation. listed_commits was added",
            "2026-10-25T10:07", isCompactSummary=True),
        row("user", "You are an INDEPENDENT AUDITOR. Check the comparator.", "2026-10-25T10:08", entrypoint="sdk-cli"),
        row("assistant", [{"type": "text", "text": f"The key was {FAKE_KEY} but this line only tests the masking."}],
            "2026-10-25T10:09"),
    ]


def _docs(kind=None):
    con = sqlite3.connect(common.DATA / "index.db")
    try:
        sql = "select kind, text from docs" + (" where kind = ?" if kind else "")
        return con.execute(sql, (kind,) if kind else ()).fetchall()
    finally:
        con.close()


def _memory(stores, text):
    d = stores / "proj" / "memory"
    d.mkdir(exist_ok=True)
    (d / "rule-x.md").write_text(text, encoding="utf-8")
    return d / "rule-x.md"


def test_query_terms_fold_cut_to_five_and_keep_names_whole():
    assert archive._terms("COL'un dk/sn hatası listed_commits predict.py 58.2 how") == [
        ("col", "col"), ("dk", "dk"), ("sn", "sn"), ("hatas", "hatasi"), ("listed commits", "listed commits"),
        ("predict py", "predict py"), ("58 2", "58 2")]


def test_the_exact_word_outranks_its_stem(transcript):
    """"NotebookLM" was once lost among hundreds of Kaggle "notebook" hits that share its first five letters."""
    rows = [row("assistant", [{"type": "text", "text": "The Kaggle notebook ran; the notebook output went to the "
                                                       "notebook log and the notebook finished."}],
                f"2026-10-25T1{i // 60}:{i % 60:02d}") for i in range(30)]
    rows.append(row("assistant", [{"type": "text", "text": "Connecting NotebookLM through MCP is unofficial; we "
                                                           "advised against it because of the terms of use."}],
                    "2026-10-25T12:00"))
    write(transcript, rows)
    archive.update()
    assert "NotebookLM" in archive.search("NotebookLM")[0]["text"]


def test_a_search_finds_each_kind_once(transcript):
    write(transcript, _rows())
    archive.update()
    top = archive.search("düzeltmiştik karşılaştırıcı")[0]
    assert top["kind"] == "user" and "karşılaştırıcısı" in top["text"]
    assert [h["text"].split()[0] for h in archive.search("0426749", kinds="commit")] == ["0426749"]
    assert archive.search("pickaxe")[0]["kind"] == "report"
    assert archive.search("listed_commits")[0]["kind"] == "summary"
    # a script's prompt never passes for the user's words
    assert archive.search("AUDITOR")[0]["kind"] == "prompt"
    assert all("AUDITOR" not in h["text"] for h in archive.search("comparator", kinds="user"))
    # the call written twice is one step; the search call is not a step at all
    assert [t for _, t in _docs("step")] == ["Commit the comparator fix\ngit commit -m 'unit'"]


def test_no_key_goes_into_the_index_or_out_of_show(transcript):
    write(transcript, _rows())
    archive.update()
    assert not any(FAKE_KEY in t for _, t in _docs())
    assert keys.MARK in archive.search("masking")[0]["text"]
    shown = archive.show(f"{SID[:8]}:10")
    assert keys.MARK in shown and FAKE_KEY not in shown


def test_only_new_rows_are_indexed_and_a_half_written_line_waits(transcript):
    rows = _rows()
    write(transcript, rows[:2])
    assert archive.update()["new_docs"] == 2
    assert archive.update()["files"] == 0  # nothing changed, nothing read
    half = json.dumps(rows[8], ensure_ascii=False)
    write(transcript, rows[2:4], mode="a", tail=half[:20])
    assert archive.update()["new_docs"] == 2  # the step and the commit; the half line waits
    with open(transcript, "a", encoding="utf-8", newline="\n") as f:
        f.write(half[20:] + "\n")
    assert archive.update()["new_docs"] == 1
    assert len(_docs("user")) == 1 and len(_docs("prompt")) == 1


def test_a_rewritten_transcript_is_indexed_again_from_the_start(transcript):
    write(transcript, _rows())
    archive.update()
    write(transcript, _rows()[:1])
    archive.update()
    assert [k for k, _ in _docs()] == ["user"]


def test_show_marks_the_hit_and_keeps_the_turn_around_it(transcript, stores):
    write(transcript, _rows())
    _memory(stores, "Rule: a duration is compared only with a duration.")
    archive.update()
    shown = archive.show(f"{SID[:8]}:4")
    assert f">> [commit {common.local('2026-10-25T10:03')}] 0426749" in shown
    assert "[user" in shown and "Root cause" in shown and "[command] Commit the comparator fix" in shown
    assert f"[script {common.local('2026-10-25T10:08')}] You are an INDEPENDENT AUDITOR" in shown
    assert archive.show("memory:proj/rule-x").startswith("Rule:")
    assert archive.show(f"{SID[:8]}:4", lang="tr").count("[kullanıcı") == 1
    for bad in ("nope:1", "memory:../proj/rule-x", "memory:proj/../x", "../../x:1", "*:1"):
        assert archive.show(bad).startswith("not found"), bad


def test_memory_files_are_read_again_only_when_one_changed(stores):
    rule = _memory(stores, "Rule: a duration is compared with a duration.")
    assert archive.update()["memory_files"] == 1
    assert archive.update()["memory_files"] == 0
    rule.write_text("Rule: a duration is compared only with a duration.", encoding="utf-8")
    os.utime(rule, (rule.stat().st_atime, rule.stat().st_mtime + 5))
    assert archive.update()["memory_files"] == 1
    hit = archive.search("rule only")[0]
    assert hit["kind"] == "memory" and hit["ref"] == "memory:proj/rule-x" and len(_docs("memory")) == 1


def test_a_forked_copy_is_indexed_once_but_a_later_repeat_is_kept(transcript):
    """Forked sessions copy their parent's rows, and one script sent the same prompt 476 times."""
    rows = _rows()
    write(transcript, rows)
    fork = transcript.parent / "bbbb2222-0000-0000-0000-000000000000.jsonl"
    later = dict(rows[0], timestamp="2026-10-26T09:00:00.000Z")  # the same words on another day
    prompt_again = dict(rows[8], timestamp="2026-10-26T09:05:00.000Z")
    write(fork, rows[:2] + [later, prompt_again])
    archive.update()
    said = [h["at"] for h in archive.search("karşılaştırıcısı karıştırıyor", kinds="user")]
    assert sorted(said) == ["2026-10-25T10:00", "2026-10-26T09:00"]
    assert len(archive.search("Root cause", kinds="assistant")) == 1
    assert len(archive.search("AUDITOR", kinds="prompt")) == 1


def test_what_this_session_holds_in_context_is_left_out(transcript, stores, monkeypatch):
    """The question just asked, and all this session said since its last compaction, is in context already: as a
    hit it only repeats itself. What came before the compaction is not in context, so it is searched."""
    write(transcript, [
        row("user", "the cache key moved to the request hash", "2026-10-25T09:00", origin={"kind": "human"}),
        {"type": "system", "subtype": "compact_boundary", "timestamp": "2026-10-25T09:30:00.000Z"},
        row("user", "how did we change the cache key?", "2026-10-25T10:00", origin={"kind": "human"}),
    ])
    other = "bbbb2222-0000-0000-0000-000000000000"  # never compacted: all of it is in context
    write(stores / "proj" / f"{other}.jsonl", [row("user", "cache key again?", origin={"kind": "human"})])
    archive.update()
    assert len(archive.search("cache key")) == 3
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    assert sorted(h["at"] for h in archive.search("cache key")) == ["2026-10-25T09:00", "2026-10-25T10:00"]
    assert len(archive.search("cache key", session=SID[:8])) == 2  # this session asked for by name: all of it
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", other)
    assert len(archive.search("cache key")) == 2


def test_a_budget_indexes_the_newest_sessions_first_and_counts_the_rest(stores):
    for i, name in enumerate(["old", "mid", "new"]):
        p = stores / "proj" / f"{name}.jsonl"
        write(p, [row("user", f"word{name} is here", origin={"kind": "human"})])
        os.utime(p, (1_000_000 + i * 100, 1_000_000 + i * 100))
    clock = iter(range(100))
    stats = archive.update(budget=1.5, clock=lambda: next(clock))
    assert (stats["files"], stats["pending_files"]) == (1, 2)
    assert archive.search("wordnew") and not archive.search("wordold")
    assert archive.update()["files"] == 2 and archive.search("wordold")


def test_one_background_update_runs_at_a_time(transcript):
    write(transcript, _rows())
    common.DATA.mkdir(parents=True)
    lock = common.DATA / "update.lock"
    lock.write_text("123")
    assert archive.background_update() is None  # another run holds the lock
    os.utime(lock, (1_000_000, 1_000_000))  # a lock this old belongs to a run that died
    assert archive.background_update()["files"] == 1 and not lock.exists()


def test_show_opens_a_long_hit_where_its_words_stand(transcript):
    """29 Dec review: the search found the words and show printed the row's first 1,200 characters without them; an
    agent's report was not printed at all. Every kind of hit now shows the words it was found by."""
    far = ("Nothing of note here. " * 900) + "The decision is zebrafish 4711. " + ("More of the same. " * 900)
    rows = [{"type": "user", "timestamp": "2026-10-26T09:00:00Z", "origin": {"kind": "human"},
             "message": {"role": "user", "content": far.replace("zebrafish", "userword")}},
            {"type": "assistant", "timestamp": "2026-10-26T09:01:00Z",
             "message": {"id": "a1", "content": [{"type": "text", "text": far.replace("zebrafish", "replyword")}]}},
            {"type": "assistant", "timestamp": "2026-10-26T09:02:00Z", "message": {"id": "a2", "content": [
                {"type": "tool_use", "id": "ag", "name": "Agent", "input": {"description": "look", "prompt": "x"}}]}},
            {"type": "user", "timestamp": "2026-10-26T09:03:00Z", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "ag", "content": [{"type": "text", "text": far.replace("zebrafish", "reportword")}]}]}},
            {"type": "user", "timestamp": "2026-10-26T09:04:00Z", "isCompactSummary": True,
             "message": {"role": "user", "content": far.replace("zebrafish", "summaryword")}}]
    write(transcript, rows)
    archive.update()
    for word in ("userword", "replyword", "reportword", "summaryword"):
        hit = archive.search(word)[0]
        shown = archive.show(hit["ref"], words=word)
        assert f"{word} 4711" in shown and len(shown) < 10000, word
        assert f"{word} 4711" not in archive.show(hit["ref"])  # without the words: the two ends, marked as cut
        assert "[…]" in archive.show(hit["ref"])


def test_no_cut_shows_half_a_key_and_no_other_tools_output_is_called_a_report(transcript):
    """29 Dec, second review: the text was cut first and masked after, so a window that began inside a key printed the rest
    of it; and any tool's output came out as a report when its row was asked for."""
    pem = "-----BEGIN RSA " + "PRIVATE KEY-----\n" + "\n".join("QUJD" * 16 for _ in range(25)) + "\n-----END RSA " + "PRIVATE KEY-----"
    key = "sk-ant-" + "Q7" * 45
    rows = [{"type": "assistant", "timestamp": "2026-10-26T09:00:00Z", "message": {"id": "a", "content": [
                {"type": "text", "text": pad + secret + " needle " + "after " * 1500}]}}
            for secret in (key, pem) for pad in ("w " * n for n in (40, 380, 420, 800, 1650, 1700))]
    rows += [{"type": "assistant", "timestamp": "2026-10-26T09:02:00Z", "message": {"id": "b", "content": [
                {"type": "tool_use", "id": "env", "name": "Bash", "input": {"command": "cat .env", "description": "look"}},
                {"type": "tool_use", "id": "ag", "name": "Agent", "input": {"description": "look", "prompt": "x"}}]}},
             {"type": "user", "timestamp": "2026-10-26T09:03:00Z", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "env", "content": "DB_PASSWORD=hunter2"}]}},
             {"type": "user", "timestamp": "2026-10-26T09:04:00Z", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "ag", "content": "Found it. [main 0d8b75a] the fix\n" + "The report goes on. " * 30}]}}]
    write(transcript, rows)
    for n in range(1, 13):
        for words in ("needle", ""):
            shown = archive.show(f"{SID[:8]}:{n}", words=words)
            assert "Q7Q7Q7" not in shown and "QUJDQUJD" not in shown, (n, words)
    assert "hunter2" not in archive.show(f"{SID[:8]}:14")
    assert "The report goes on." in archive.show(f"{SID[:8]}:15")


def _notification(task, result, form, minute, blocks=False):
    """A background agent's report as Claude Code stores it: a user row, or, when a turn was running, a queued command."""
    text = (f"<task-notification>\n<task-id>{task}</task-id>\n<status>completed</status>\n<result>{result}</result>\n"
            "</task-notification>")
    body = [{"type": "text", "text": text}] if blocks else text
    at = f"2026-12-20T10:{minute:02d}"
    if form == "user":
        return row("user", body, at, origin={"kind": "task-notification"})
    return {"type": "attachment", "timestamp": f"{at}:00.000Z",
            "attachment": {"type": "queued_command", "commandMode": "task-notification", "prompt": body}}


def _reports():
    return [t for _, t in _docs("report")]


def _indexed_by_0_4_1(monkeypatch, upgraded=False):
    """The index as 0.4.1 leaves it: without the words typed while a turn ran, and with no column that says so. Its own
    statements; upgraded as below."""
    real = common.user_text
    with monkeypatch.context() as m:
        m.setattr(common, "user_text", lambda r: real(r) if r.get("type") == "user" else None)
        m.setattr(archive, "_catch_up", lambda con, path: 0)
        archive.update()
    con = sqlite3.connect(common.DATA / "index.db", isolation_level=None)
    rows = con.execute("select path, offset, line, size, whole from files").fetchall()
    if not upgraded:
        con.execute("drop table files")
        con.execute("create table files (path text primary key, offset integer, line integer, size integer)")
        con.execute("alter table files add column whole integer default 0")
    con.executemany("insert or replace into files (path, offset, line, size, whole) values (?, ?, ?, ?, ?)", rows)
    con.close()


def test_words_typed_while_a_turn_runs_are_found(transcript):
    write(transcript, [
        row("user", "Move the importer to streaming.", "2026-12-20T10:00", origin={"kind": "human"}),
        typed(f"Stop, keep the quarantine table as it is. {FAKE_KEY}", "2026-12-20T10:01"),
        typed([{"type": "text", "text": "And name the flag dry_rehearsal."}, {"type": "image", "source": {}}], "2026-12-20T10:02"),
        typed("a skill's own text about quarantine", "2026-12-20T10:03", meta=True),
        typed("another session's message about quarantine", "2026-12-20T10:04", origin="peer"),
        typed("a subagent's words about quarantine", "2026-12-20T10:05", isSidechain=True),
        typed("<system-reminder>quarantine</system-reminder>", "2026-12-20T10:06"),
        typed("A script's prompt about quarantine.", "2026-12-20T10:07", entrypoint="sdk-cli"),
        *({"type": "attachment", "timestamp": "2026-12-20T10:08:00.000Z", "attachment": x} for x in (
            None, [], {"type": "queued_command", "commandMode": "prompt"}, {"type": "file", "prompt": "quarantine"}))])
    archive.update()
    assert [t for _, t in _docs("user")] == ["Move the importer to streaming.",
                                             f"Stop, keep the quarantine table as it is. {keys.MARK}",
                                             "And name the flag dry_rehearsal."]
    assert [t for _, t in _docs("prompt")] == ["A script's prompt about quarantine."]
    hit = archive.search("quarantine table")[0]
    assert (hit["kind"], hit["ref"]) == ("user", f"{SID}:2")
    shown = archive.show(hit["ref"])
    assert f">> [user {common.local('2026-12-20T10:01')}] Stop, keep" in shown and FAKE_KEY not in shown


def test_an_index_of_0_4_1_gets_the_words_typed_while_a_turn_ran_once(transcript, monkeypatch):
    write(transcript, [row("user", "Move the importer.", "2026-12-20T10:00", origin={"kind": "human"}),
                       typed("Keep the quarantine table.", "2026-12-20T10:01"),
                       _notification("a1", "A report it has.", "queued", 2)])
    _indexed_by_0_4_1(monkeypatch)
    assert [t for _, t in _docs("user")] == ["Move the importer."] and _reports() == ["A report it has."]
    write(transcript, [typed("Now the exporter.", "2026-12-20T10:03")], mode="a")
    first, second = archive.update(), archive.update()
    assert (first["new_docs"], first["pending_files"], second["new_docs"]) == (2, 0, 0)
    assert [t for _, t in _docs("user")] == ["Move the importer.", "Keep the quarantine table.", "Now the exporter."]
    assert archive.search("quarantine table")[0]["ref"] == f"{SID}:2" and _reports() == ["A report it has."]
    write(transcript, [typed("Typed under the old version.", "2026-12-20T10:04")], mode="a")  # a session still open on it
    _indexed_by_0_4_1(monkeypatch, upgraded=True)
    assert "Typed under the old version." not in [t for _, t in _docs("user")]
    archive.update()
    assert [t for _, t in _docs("user")][-1] == "Typed under the old version."
    monkeypatch.setattr(archive, "_rows", None)  # all of it is in: no transcript is opened again
    assert archive.update()["files"] == 0


def test_a_row_of_an_unexpected_shape_stops_nothing(stores, transcript, monkeypatch):
    """One such row in an index of 0.4.1 stopped every later search, the note and the sleep pass."""
    odd = [typed("odd", "2026-12-20T10:01"), typed([{"type": "text", "text": None}], "2026-12-20T10:02"),
           typed([{"type": "text", "text": 3}, None, "x"], "2026-12-20T10:03"), typed(None, "2026-12-20T10:04"),
           {**row("user", "odd", "2026-12-20T10:05"), "message": "odd"}]
    odd[0]["attachment"]["origin"] = "human"
    plain = [row("user", "The walrus plan.", "2026-12-20T10:00", origin={"kind": "human"})]
    write(transcript, plain + odd)
    write(stores / "proj" / "bbbb1111.jsonl", [typed("The narwhal plan.", "2026-12-20T10:01")])
    _indexed_by_0_4_1(monkeypatch)
    archive.update()
    assert [t for _, t in _docs("user")] == ["The walrus plan.", "The narwhal plan."]
    assert [w["text"] for w in note.trail(transcript)["user"]] == ["The walrus plan."]
    start = sleep.datetime(2026, 12, 1, tzinfo=sleep.timezone.utc)
    assert sorted(m["text"] for m in sleep.gather(lambda project: start)["proj"]["messages"]) == ["The narwhal plan.", "The walrus plan."]


def test_a_transcript_begun_anew_keeps_no_mark_of_the_old_rows(transcript):
    """The rows typed while a turn ran are known by their line: the line of a new file is another message."""
    first = row("user", "The walrus plan.", "2026-12-20T10:00", origin={"kind": "human"})
    write(transcript, [first, typed("The narwhal plan.", "2026-12-20T10:01"), typed("Third.", "2026-12-20T10:02")])
    archive.update()
    write(transcript, [first, row("user", "Plain.", "2026-12-20T10:03", origin={"kind": "human"})])
    archive.update()
    con = archive.connect()
    assert con.execute("select count(*) from asides").fetchone() == (0,)
    con.close()


def test_a_key_of_a_kind_the_index_did_not_know_stays_out_of_a_search(transcript):
    made = ("glpat-" + "a1" * 10, "ASIA" + "B2" * 8, "sk" + "_live_" + "c3" * 12, "rk" + "_live_" + "c3" * 12, "npm" + "_" + "d4" * 18)
    write(transcript, [row("user", f"the deploy token is {k} now", f"2026-12-20T10:0{i}", origin={"kind": "human"})
                       for i, k in enumerate(made)])
    archive.update()
    assert [t for _, t in _docs("user")] == [f"the deploy token is {keys.MARK} now"] * 5
    con = archive.connect()  # an index an older version wrote holds it as it was typed
    con.execute("insert into docs (norm, text, kind, session, at, ref) values (?, ?, 'user', ?, '2026-12-20T11:00', ?)",
                ("the staging token", f"the staging token {made[0]}", SID, f"{SID}:9"))
    con.close()
    assert made[0] not in archive.report("staging token") and keys.MARK in archive.report("staging token")


def _indexed_by_0_4_0(monkeypatch, upgraded=False):
    """The index as the version before this one leaves it: no report out of a queued command, and no word of that in
    `files`. upgraded: the new version has been here already, and a session still open goes on running the old one."""
    real = archive._notice
    with monkeypatch.context() as m:
        m.setattr(archive, "_notice", lambda r: real(r) if r.get("type") == "user" else "")
        m.setattr(archive, "_catch_up", lambda con, path: 0)
        archive.update()
    con = sqlite3.connect(common.DATA / "index.db", isolation_level=None)
    if upgraded:  # its own statement, as 0.4.0 has it
        con.executemany("insert or replace into files (path, offset, line, size) values (?, ?, ?, ?)",
                        con.execute("select path, offset, line, size from files").fetchall())
    else:
        con.execute("create table f as select path, offset, line, size from files")
        con.execute("drop table files")
        con.execute("create table files (path text primary key, offset integer, line integer, size integer)")
        con.execute("insert into files select * from f")
        con.execute("delete from seen where hash like '%:%'")
    con.close()


def test_a_report_that_arrives_while_a_turn_runs_is_found(transcript):
    write(transcript, [
        _notification("a1", f"Audit: the pickaxe scan is slow. {FAKE_KEY}", "queued", 1),
        _notification("a2", "Sent as text blocks: the holder is ready.", "queued", 2, blocks=True),
        _notification("a3", "Between two turns: nothing to add.", "user", 3),
        {"type": "attachment", "timestamp": "2026-12-20T10:04:00.000Z", "attachment": {  # a command: no result
            "type": "queued_command", "commandMode": "task-notification",
            "prompt": "<task-notification><task-id>b1</task-id><status>completed</status></task-notification>"}},
        {"type": "attachment", "timestamp": "2026-12-20T10:05:00.000Z", "attachment": {  # the user's own words
            "type": "queued_command", "commandMode": "prompt",
            "prompt": "<task-notification><result>quoted by hand</result></task-notification>"}},
        *({"type": "attachment", "timestamp": "2026-12-20T10:06:00.000Z", "attachment": x} for x in (
            None, [], {"type": "queued_command", "commandMode": "task-notification"},
            {"type": "queued_command", "commandMode": "task-notification", "prompt": [{"type": "text", "text": None}, 3]}))])
    archive.update()
    assert _reports() == [f"Audit: the pickaxe scan is slow. {keys.MARK}", "Sent as text blocks: the holder is ready.",
                          "Between two turns: nothing to add."]
    hit = archive.search("pickaxe")[0]
    assert hit["kind"] == "report" and hit["ref"] == f"{SID}:1"
    shown = archive.show(hit["ref"])
    assert f">> [report {common.local('2026-12-20T10:01')}] Audit" in shown and FAKE_KEY not in shown


def test_a_report_goes_in_once_per_task_and_text(transcript):
    """Claude Code stores some reports in both forms, and a task can report twice: "still waiting", then the findings."""
    write(transcript, [_notification("a1", "Waiting, the measurement runs.", "queued", 1)])
    archive.update()
    write(transcript, [_notification("a1", "Waiting, the measurement runs.", "user", 9),  # the other form, a later run
                       _notification("a1", "Done: three findings.", "queued", 20),
                       _notification("a1", "Done: three findings.", "user", 21),
                       _notification("a2", "Done: three findings.", "user", 22)], mode="a")  # another task, the same words
    archive.update()
    assert _reports() == ["Waiting, the measurement runs.", "Done: three findings.", "Done: three findings."]
    con = archive.connect()  # each from the row it first came in
    assert [r for r, in con.execute("select ref from docs order by rowid")] == [f"{SID}:{n}" for n in (1, 3, 5)]
    con.close()


def test_a_rewritten_transcript_gets_its_reports_back(transcript):
    rows = [_notification("a1", "First report.", "queued", 1), _notification("a2", "Second report.", "queued", 2)]
    write(transcript, rows)
    archive.update()
    write(transcript, rows[:1])
    archive.update()
    assert _reports() == ["First report."]


def test_reports_of_one_minute_are_all_shown(transcript):
    """Agents started together end together: 246 of 613 reports shared their minute with another, and a search showed the
    best of them only."""
    write(transcript, [_notification(f"a{i}", f"Reader {i}: the holder lock was checked.", "queued", 1) for i in range(3)])
    archive.update()
    assert len(archive.search("holder lock")) == 3


def test_an_index_of_an_older_version_gets_its_missing_reports_once(transcript, monkeypatch):
    write(transcript, [_notification("a1", "Done: three findings.", "queued", 1),
                       _notification("a1", "Done: three findings.", "user", 5),
                       _notification("a2", "The report nobody could find.", "queued", 6)])
    _indexed_by_0_4_0(monkeypatch)
    assert _reports() == ["Done: three findings."]
    write(transcript, [_notification("a1", "Done: three findings.", "queued", 7),  # new rows, one of them a repeat
                       _notification("a3", "A new report.", "queued", 8)], mode="a")
    first, second = archive.update(), archive.update()
    assert (first["new_docs"], first["pending_files"], second["new_docs"]) == (2, 0, 0)
    assert _reports() == ["Done: three findings.", "The report nobody could find.", "A new report."]
    assert archive.search("nobody find")[0]["ref"] == f"{SID}:3"
    monkeypatch.setattr(archive, "_rows", None)  # all of it is in: no transcript is opened again
    assert archive.update()["files"] == 0


def test_a_session_that_still_runs_the_older_version_loses_no_report(transcript, monkeypatch):
    """Sessions open at the upgrade go on with the version they started with, and share the index."""
    write(transcript, [_notification("a1", "The first report.", "queued", 1)])
    archive.update()
    write(transcript, [_notification("a2", "Came in under the old version.", "queued", 2),
                       _notification("a1", "The first report.", "user", 3)], mode="a")
    _indexed_by_0_4_0(monkeypatch, upgraded=True)
    assert "Came in under the old version." not in _reports()
    write(transcript, [_notification("a3", "The third report.", "queued", 4)], mode="a")
    archive.update()
    assert sorted(set(_reports())) == ["Came in under the old version.", "The first report.", "The third report."]
    assert _reports().count("Came in under the old version.") == 1 and archive.update()["new_docs"] == 0
    write(transcript, [_notification("a4", "In between two steps.", "queued", 5)], mode="a")
    _indexed_by_0_4_0(monkeypatch, upgraded=True)
    write(transcript, [_notification("a5", "The last report.", "queued", 6)], mode="a")
    with monkeypatch.context() as m:
        m.setattr(archive, "_catch_up", lambda con, path: 0)  # the old version wrote just after this one had looked
        archive.update()
    archive.update()
    assert _reports().count("In between two steps.") == 1


def test_a_search_catches_up_bit_by_bit_and_says_what_is_left(stores, monkeypatch):
    """Reading every old transcript again takes a minute on a long history, so a search does only a few seconds of it."""
    for i in range(6):
        p = stores / "proj" / f"old{i}.jsonl"
        write(p, [_notification("a", f"Missing report{i} zebra.", "queued", i), row("user", "zebra crossing", origin={"kind": "human"})])
        os.utime(p, (1_000_000 + i * 100, 1_000_000 + i * 100))
    _indexed_by_0_4_0(monkeypatch)
    assert _reports() == []
    clock = iter(range(0, 1000, 2))  # two seconds pass between two looks at the clock
    stats = archive.update(budget=archive.BUDGET_S, clock=lambda: next(clock))
    assert (stats["files"], stats["new_docs"], stats["pending_files"]) == (0, 2, 4)
    assert _reports() == ["Missing report5 zebra.", "Missing report4 zebra."]  # the newest sessions first
    with monkeypatch.context() as m:
        m.setattr(archive, "CATCH_UP_S", -1.0)
        assert "4 older session files are not fully in it yet" in archive.report("zebra crossing")
        assert "eski 4 oturum dosyası henüz tam olarak içinde değil" in archive.report("ve bir için değil zebra")
    (stores / "proj" / "old0.jsonl").unlink()  # Claude Code deletes old transcripts: that one is done with
    assert archive.update()["new_docs"] == 3 and len(_reports()) == 5
    con = archive.connect()
    assert con.execute("select count(*) from files where not whole").fetchone() == (0,)
    con.close()
    assert "older session files" not in archive.report("zebra crossing")


def test_a_transcript_that_cannot_be_read_now_is_caught_up_later(transcript, monkeypatch):
    write(transcript, [_notification("a1", "The report nobody could find.", "queued", 1)])
    _indexed_by_0_4_0(monkeypatch)

    def locked(*args):
        raise PermissionError("in use")

    with monkeypatch.context() as m:
        m.setattr(archive, "_rows", locked)
        assert archive.update()["new_docs"] == 0
    assert archive.update()["new_docs"] == 1


def test_half_an_emoji_does_not_stop_the_index(transcript, monkeypatch):
    """A text cut inside an emoji: SQLite refuses it, and one such row stopped every later update and every search."""
    rows = [_notification("a1", "The report was cut \ud83d", "queued", 1),
            row("user", "half a symbol \ud83d stays", "2026-12-20T10:02", origin={"kind": "human"}),
            {**row("user", "a time nobody can read", origin={"kind": "human"}), "timestamp": "2026-\ud83d"},
            {"type": "system", "subtype": "compact_boundary", "timestamp": "\ud83d"},
            row("user", "the message after it", "2026-12-20T10:03", origin={"kind": "human"})]
    transcript.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    archive.update()
    assert _reports() == ["The report was cut ?"]
    assert [t for _, t in _docs("user")] == ["half a symbol ? stays", "a time nobody can read", "the message after it"]
    assert "half a symbol ? stays" in archive.show(f"{SID}:2") and "was cut ?" in archive.show(f"{SID}:1")
    _indexed_by_0_4_0(monkeypatch)
    archive.connect().execute("delete from docs where kind = 'report'")
    archive.connect().execute("delete from seen")
    assert archive.update()["new_docs"] == 1 and _reports() == ["The report was cut ?"]


def test_the_command_line_searches_and_shows(transcript):
    write(transcript, _rows())
    run = [sys.executable, str(SCRIPTS / "lrm.py")]
    out = subprocess.run(run + ["search", "karşılaştırıcı", "düzeltmiştik", "-k", "2"], capture_output=True,
                         text=True, encoding="utf-8", timeout=60).stdout
    assert out.startswith("terimler: karsi*, duzel*")
    assert f"1. [user] {common.local('2026-10-25T10:00')} {SID[:8]}:1 — " in out and "show <kaynak>" in out
    out = subprocess.run(run + ["search", "pickaxe", "prefilter"], capture_output=True, text=True,
                         encoding="utf-8", timeout=60).stdout
    assert out.startswith("terms: picka*, prefi*") and "1. [report]" in out and "show <ref>" in out
    shown = subprocess.run(run + ["show", f"{SID[:8]}:4"], capture_output=True, text=True, encoding="utf-8",
                           timeout=60).stdout
    assert f">> [commit {common.local('2026-10-25T10:03')}] 0426749" in shown
