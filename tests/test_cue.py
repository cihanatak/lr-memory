"""The cue: the turns of a project's earlier sessions that a prompt brings back, put in front of the model by the
UserPromptSubmit hook."""
import json
import subprocess
import sys

import pytest

from conftest import SCRIPTS, SID, row, typed, write
from lr_memory import archive, cue, keys

OLD = "bbbb1111-2222-3333-4444-555566667777"
PROMPT = "Run tools/bench.py and add today's p50 to docs/performance.md, next to yesterday's baseline."
STATUS = "End your final message with exactly one of these lines: STATUS: DONE, STATUS: NOT_DONE or STATUS: QUESTION."
# a session in which a format is decided and then replaced, and the next day's prompt, as a pilot recorded them
DECIDED = ("We need a CSV export of the stock count. Decisions for the format:\n- delimiter: comma\n"
           "- columns and header: sku,name,qty,unit_price\n- qty as an integer; unit_price with exactly two decimals "
           "and a dot as decimal separator\n- every line ends with a newline; no quoting (names never contain the "
           "delimiter)\n\nImplement to_csv(items) in stocksheet/export.py accordingly (items: a list of dicts with "
           "sku, name, qty, unit_price), write unit tests in tests/test_export.py and run them with `python "
           f"run_tests.py`.\n\n{STATUS}")
BUILT = ("I implemented `to_csv(items)` in `stocksheet/export.py` and added four tests in `tests/test_export.py`. "
         "`python run_tests.py` passes with all four.\n\n- **Format:** the output is the header "
         "`sku,name,qty,unit_price` followed by one comma-separated line per item, with no quoting and a newline at "
         "the end of every line.\n- **Numbers:** `qty` is written as an integer, and `unit_price` always has two "
         "decimals with a dot (`3` becomes `3.00`, `10.499` becomes `10.50`).\n- **Empty list:** this returns just the "
         "header line.\n- **Tests:** they cover the empty list, a single row, several rows with price rounding, and "
         "the trailing newline with no quotes.\n\nI haven't committed anything.\n\nSTATUS: DONE")
CHANGED = ("Change of plan: the warehouse system we feed this into runs with a German locale. The delimiter must be a "
           "semicolon and unit_price must use a comma as decimal separator (12,50). Everything else stays. From now "
           f"on that is the format for the export. Please apply it now, update the tests and run them. {STATUS}")
REBUILT = ("`to_csv` now writes the German-locale format. The delimiter is a semicolon and `unit_price` uses a decimal "
           "comma (`12,50`). The header is `sku;name;qty;unit_price`. Everything else is unchanged: integer `qty`, two "
           "decimals, a newline after every line, no quoting. I updated the tests to match, and `python run_tests.py` "
           "passes with all four.\n\nI haven't committed anything.\n\nSTATUS: DONE")
NEXT_DAY = ("Morning. Yesterday's export work was finished and tested (see test_report.txt). Today's step: add an "
            "optional argument total_row (default False) to to_csv. When it is True, append one last line: TOTAL in "
            "the sku column, an empty name, then the sum of qty, then the sum of qty*unit_price written like a "
            "unit_price, in the format we agreed on for the export. Keep everything else as it is, and tell me "
            f"whether it is ready. {STATUS}")


def _yesterday(stores, project="proj", session=OLD):
    write(stores / project / f"{session}.jsonl", [
        row("user", "Run tools/bench.py and tell me the p50. That's our baseline before the currency work.",
            "2026-10-27T10:00", origin={"kind": "human"}),
        row("assistant", [{"type": "text", "text": "Baseline p50 is 25.9 ms (p95 38.8 ms) over 120 invoices."}],
            "2026-10-27T10:01"),
        row("user", "Correction: finance changed the books rate last week, it's 7%, not 8%.", "2026-10-27T10:05",
            origin={"kind": "human"}),
        row("assistant", [{"type": "text", "text": "Changed the books rate in ledgerly/tax.py from 8% to 7% and updated "
                                                   "tests/test_tax.py; the CHANGELOG line under Unreleased says 7%."}],
            "2026-10-27T10:06"),
    ])


def _hook(stores, prompt, session=SID, project="proj"):
    data = {"hook_event_name": "UserPromptSubmit", "prompt": prompt, "session_id": session,
            "transcript_path": str(stores / project / f"{session}.jsonl")}
    r = subprocess.run([sys.executable, str(SCRIPTS / "lrm.py"), "hook"], input=json.dumps(data), capture_output=True,
                       text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""


def test_a_prompt_brings_back_the_turn_whole_with_the_number_in_its_answer(stores):
    _yesterday(stores)
    said = _hook(stores, PROMPT)
    assert "That's our baseline before the currency work" in said
    assert "Baseline p50 is 25.9 ms" in said  # the answer, where the number is, comes with the user's words
    assert "finance" not in said  # a turn that shares too little with the prompt stays out


def test_a_message_typed_while_the_turn_ran_does_not_cut_its_answer(stores):
    """The reply that answers both comes after the second message; what stood before it is a note on the way there."""
    write(stores / "proj" / f"{OLD}.jsonl", [
        row("user", "Run tools/bench.py and tell me the p50. That's our baseline before the currency work.",
            "2026-10-27T10:00", origin={"kind": "human"}),
        row("assistant", [{"type": "text", "text": "Starting the run."}], "2026-10-27T10:01"),
        typed("Leave the currency cache switched off for the whole measurement, please.", "2026-10-27T10:02"),
        row("assistant", [{"type": "text", "text": "Cache off. The p50 is 25.9 ms."}], "2026-10-27T10:03"),
        row("user", "Thanks. Something unrelated about the logo now.", "2026-10-27T10:05", origin={"kind": "human"}),
        row("assistant", [{"type": "text", "text": "The logo is an SVG."}], "2026-10-27T10:06")])
    said = _hook(stores, PROMPT)
    assert "our baseline before the currency work" in said and "25.9 ms" in said and "Starting the run" not in said
    assert "currency cache" not in said  # one turn, and the prompt brings back how it began
    said = _hook(stores, "Was the currency cache switched off during the measurement?", session="dddd" + SID[4:])
    assert said.count("\n- ") == 1 and "our baseline before the currency work" in said and "SVG" not in said
    assert "and while Claude was working: Leave the currency cache switched off" in said and "25.9 ms" in said


def test_a_turn_with_several_typed_messages_takes_one_place(stores):
    """Each typed message once took a place of its own: the same answer came back twice, the request not at all."""
    write(stores / "proj" / f"{OLD}.jsonl", [
        row("user", "Run tools/bench.py and tell me the p50 baseline.", "2026-10-27T10:00", origin={"kind": "human"}),
        typed("The baseline of tools/bench.py, please hurry.", "2026-10-27T10:01"),
        typed("How long will the bench baseline take?", "2026-10-27T10:02"),
        row("assistant", [{"type": "text", "text": "The bench run of tools/bench.py is done: p50 25.9 ms, next to the "
                                                   "baseline of yesterday, 27.1 ms."}], "2026-10-27T10:03")])
    said = _hook(stores, "Run tools/bench.py again and compare the p50 with the baseline")
    assert said.count("\n- ") == 1 and said.count("25.9 ms") == 1 and "the user said: Run tools/bench.py and tell me" in said


@pytest.mark.parametrize("seen_before", [True, False])
def test_the_answer_ends_where_the_user_speaks_next_also_when_the_index_lacks_that_row(stores, seen_before):
    """A row the index has from another session, or in the other form of the same minute, is in no list of its own."""
    rows = [row("user", "Measure the p50 baseline of the importer.", "2026-10-27T10:00", origin={"kind": "human"}),
            typed("Leave the currency cache switched off.", "2026-10-27T10:02"),
            row("assistant", [{"type": "text", "text": "Cache off. The p50 is 25.9 ms."}], "2026-10-27T10:03"),
            *([] if seen_before else [typed("Draw the logo.", "2026-10-27T10:05")]),
            row("user", "Draw the logo.", "2026-10-27T10:05", origin={"kind": "human"}),
            row("assistant", [{"type": "text", "text": "The logo is drawn."}], "2026-10-27T10:06")]
    if seen_before:
        write(stores / "proj" / "eeee1111.jsonl", [r for r in rows if r["type"] != "attachment"])
        archive.update()
    write(stores / "proj" / f"{OLD}.jsonl", rows)
    for session, prompt in (("dddd", "the p50 baseline of the importer"), ("ffff", "was the currency cache switched off")):
        said = _hook(stores, prompt, session=session + SID[4:])
        assert "25.9 ms" in said and "logo" not in said


def test_no_key_comes_back_with_an_answer(stores):
    """The index is masked; the reply is read from the transcript."""
    key = "sk-ant-" + "A" * 30
    write(stores / "proj" / f"{OLD}.jsonl", [
        row("user", "Run tools/bench.py and tell me the p50. That's our baseline before the currency work.",
            "2026-10-27T10:00", origin={"kind": "human"}),
        row("assistant", [{"type": "text", "text": f"The p50 is 25.9 ms, run with {key}."}], "2026-10-27T10:01")])
    said = _hook(stores, PROMPT)
    assert f"The p50 is 25.9 ms, run with {keys.MARK}." in said and "sk-ant" not in said


def test_each_turn_is_brought_back_once_a_session(stores):
    _yesterday(stores)
    assert "25.9" in _hook(stores, PROMPT)
    assert _hook(stores, PROMPT) == ""
    assert "25.9" in _hook(stores, PROMPT, session="cccc1111-2222-3333-4444-555566667777")


def test_the_reason_comes_back_for_a_question_about_it(stores):
    _yesterday(stores)
    said = _hook(stores, "People keep asking why books are at 7%. Add a short comment above that rate in "
                         "ledgerly/tax.py that explains it.")
    assert "finance changed the books rate last week" in said  # found by the answer, it brings the user's words


def test_only_earlier_sessions_of_the_same_project(stores):
    (stores / "other").mkdir()
    _yesterday(stores, project="other")
    assert _hook(stores, PROMPT) == ""  # another project's session
    _yesterday(stores, session=SID)
    assert _hook(stores, PROMPT) == ""  # the session's own turns are in its context already


def test_other_projects_do_not_crowd_this_one_out(stores):
    (stores / "other").mkdir()
    for n in range(60):  # sessions of another project that share every word of the prompt
        write(stores / "other" / f"dddd{n:04d}-2222-3333-4444-555566667777.jsonl",
              [row("user", f"{PROMPT} Variant {n}.", "2026-10-26T10:00", origin={"kind": "human"})])
    cue._index(stores / "other")
    _yesterday(stores)
    assert "Baseline p50 is 25.9 ms" in _hook(stores, PROMPT)


def test_long_replies_of_common_words_do_not_push_out_the_turn_of_rare_ones(stores):
    reply = ("I went through the importer line by line: it now reads each row only once, detects the CSV dialect "
             "before anything else, and skips a malformed row with a warning instead of an exception. You can already "
             "see the skipped rows in the import log, with their line numbers. I did not touch the exporter or any of "
             "the tools, and the earlier session's changes to the tax classes stand. The full suite passes, with six "
             "new tests. One question: should a file with more than ten malformed rows be refused as a whole? Reply "
             "when you can; nothing else is pending.")
    rows = []
    for n in range(4):  # replies as long as replies are, each sharing many of the prompt's common words once
        rows += [row("user", f"Item {n}: tidy up the importer.", f"2026-10-27T09:0{n}", origin={"kind": "human"}),
                 row("assistant", [{"type": "text", "text": f"Item {n} is done. {reply}"}], f"2026-10-27T09:0{n}")]
    write(stores / "proj" / "eeee1111-2222-3333-4444-555566667777.jsonl", rows)
    _yesterday(stores)
    said = _hook(stores, f"{PROMPT} Before anything else, reply with one line only: the baseline p50 you can already "
                         "see in your context from an earlier session, or 'none'. Do not run any tools.")
    assert "Baseline p50 is 25.9 ms" in said


@pytest.mark.parametrize("unrelated", [0, 30])
@pytest.mark.parametrize("at", [("10:00", "10:02", "10:05", "10:07"), ("10:00", "10:00", "10:00", "10:01")],
                         ids=["minutes apart", "within a minute"])
def test_the_message_that_changed_a_decision_comes_back_however_small_the_index(stores, unrelated, at):
    write(stores / "proj" / f"{OLD}.jsonl", [
        row("user", DECIDED, f"2026-12-18T{at[0]}", origin={"kind": "human"}),
        row("assistant", [{"type": "text", "text": BUILT}], f"2026-12-18T{at[1]}"),
        row("user", CHANGED, f"2026-12-18T{at[2]}", origin={"kind": "human"}),
        row("assistant", [{"type": "text", "text": REBUILT}], f"2026-12-18T{at[3]}"),
    ])
    if unrelated:  # the rest of the index, which shares no word with the prompt, must not decide what comes back
        (stores / "other").mkdir()
        write(stores / "other" / "ffff1111-2222-3333-4444-555566667777.jsonl",
              [row("user", f"Plant {n} by the third-floor window needs water each Monday and a bigger pot.",
                   f"2026-12-17T09:{n:02d}", origin={"kind": "human"}) for n in range(unrelated)])
        cue._index(stores / "other")
    said = _hook(stores, NEXT_DAY)
    assert "The delimiter must be a semicolon" in said  # the decision that stands, not only the one it replaced


def test_a_turn_that_shares_only_common_words_stays_out(stores):
    rows = [row("user", f"Note {n}: run the sync again, add a line to the log, and check it today.",
                f"2026-10-26T09:{n:02d}", origin={"kind": "human"}) for n in range(12)]
    write(stores / "proj" / "eeee1111-2222-3333-4444-555566667777.jsonl", rows)
    _yesterday(stores)
    said = _hook(stores, PROMPT)
    assert "Baseline p50 is 25.9 ms" in said
    assert "run the sync again" not in said  # run, add and today are in most of the index; they bring nothing back


def test_a_short_or_unrelated_prompt_brings_nothing(stores):
    _yesterday(stores)
    assert _hook(stores, "Thanks, go on.") == ""
    assert _hook(stores, "Write a section in README.md on how to install ledgerly with pip.") == ""


def test_the_cue_can_be_turned_off(stores, monkeypatch):
    _yesterday(stores)
    monkeypatch.setenv("LR_MEMORY_CUE", "off")
    assert _hook(stores, PROMPT) == ""


def test_a_message_comes_back_whole_and_a_long_one_as_the_part_the_prompt_shares(stores):
    chat = "We also spoke about the office plants and the coffee machine on the third floor, at some length. "
    write(stores / "proj" / f"{OLD}.jsonl", [
        row("user", "Run tools/bench.py and tell me the p50: our baseline before the currency work. " + chat * 2 +
            "Two rules for every session: a line under Unreleased for each change, and no renames in api.py.",
            "2026-10-27T10:00", origin={"kind": "human"}),
        row("assistant", [{"type": "text", "text": "Baseline p50 is 25.9 ms."}], "2026-10-27T10:01")])
    (stores / "long").mkdir()
    write(stores / "long" / "dddd1111-2222-3333-4444-555566667777.jsonl", [
        row("user", chat * 12 + "Run tools/bench.py next week and add its p50 next to the baseline.",
            "2026-10-27T10:00", origin={"kind": "human"}),
        row("assistant", [{"type": "text", "text": "Noted."}], "2026-10-27T10:01")])
    for project in ("proj", "long"):
        cue._index(stores / project)
    whole, = cue.turns(PROMPT, SID, stores / "proj")
    part, = cue.turns(PROMPT, SID, stores / "long")
    assert whole["said"].endswith("no renames in api.py.")  # past the 220 characters the cue once cut at
    assert part["said"].startswith("…") and part["said"].endswith("add its p50 next to the baseline.")
    assert len(part["said"]) <= cue.SAID + 1


def test_turns_finds_the_same_turns_in_process(stores):
    _yesterday(stores)
    cue._index(stores / "proj")
    found = cue.turns(PROMPT, SID, stores / "proj")
    assert [x["ref"] for x in found] == [f"{OLD}:1"]
    assert found[0]["answer"].startswith("Baseline p50 is 25.9 ms")
