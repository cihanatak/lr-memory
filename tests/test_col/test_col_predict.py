"""The prediction ledger: the gate before long jobs and irreversible steps, the reading of numbers, the comparison
like with like, and the record going back to the model."""
import itertools
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from col import common, predict, report
from .colkit import COL, SESSION, bash, call, hook, logged, result, say, stop, transcript, user


def test_numbers_are_read_in_the_writers_convention():
    assert predict.num("51.713", tr=True) == 51713 and predict.num("51.713") == 51.713
    assert predict.num("1,234") == 1234 and predict.num("1,234", tr=True) == 1.234
    assert predict.num("1.234,5") == 1234.5 and predict.num("1,234.5") == 1234.5
    assert predict.num("49,88") == 49.88 and predict.num("49.88", tr=True) == 49.88
    assert predict.num("1.234.567") == 1234567 and predict.num("-3") == -3


def test_prediction_lines_are_read_as_numbers_not_as_names():
    assert predict.expectation("RL4 average 48–52 (~22:00)") == (48, 52)
    assert predict.expectation("v1.1-3 copy scores 48-52") == (48, 52)  # a version is not a range
    assert predict.expectation("a gap of at least 2") == (2, float("inf"))
    assert predict.expectation("hata en çok 3", tr=True) == (float("-inf"), 3)
    assert predict.expectation("RL4 average ~50") == (45, 55)
    assert predict.expectation("quality will be good") == (None, None)
    assert predict.expectation("41 passed (~1 sec)") == pytest.approx((36.9, 45.1))  # the due time is no value


def test_a_version_or_a_list_is_no_quantity():
    line = "GitHub'dan col 0.1.0 + lr-memory 0.2.0 kurulur, kurulu kancalar yanıt verir (~2 dk)"
    assert predict.expectation(line, tr=True) == (None, None)  # "0.1.0" once raised, and the result never closed
    verdict, _ = predict.compare(line, "2 eklenti GitHub'dan kuruldu; denenen 2 kanca yanıt verdi", tr=True)
    assert isinstance(verdict, str)
    assert predict.expectation("Claude Code 2.1.308 ile 41 test geçer", tr=True) == pytest.approx((36.9, 45.1))
    assert predict.expectation("adım 1,2,3 sonra 5 test", tr=True) == pytest.approx((4.5, 5.5))
    assert predict.expectation("1.234.567 satır", tr=True) == pytest.approx((1111110.3, 1358023.7))


def test_markers_are_read_in_english_and_turkish():
    said = ("The run is done. Result [t1]: win rate 41; lower than expected.\n"
            "**Prediction [a]:** 5 tests pass. Prediction [b]: 0 errors\n"
            "In short, the result: it went well over 3 rounds.\n"
            "**Result:** the tournament finished\n"
            "Öngörü [c]: 12 dosya değişir. Sonuç [c]: 12 dosya\n"
            "Hypothesis [noise]: a rerun scores 46-50")
    assert predict.marks(said) == [
        ("result", "t1", "win rate 41; lower than expected."), ("prediction", "a", "5 tests pass."),
        ("prediction", "b", "0 errors"), ("result", None, "the tournament finished"),
        ("prediction", "c", "12 dosya değişir."), ("result", "c", "12 dosya"),
        ("hypothesis", "noise", "a rerun scores 46-50")]


def test_results_are_compared_like_with_like():
    """The first night of real use compared "4-9 dk" with "168 sn" as minutes, and a rule 60 times wrong followed.
    That night's lines, and English ones, with the verdict a reader gives them: work that was done as predicted, only
    sooner or later, held."""
    cases = [
        ("5 görselin 5'i üretilir, duvar saati 4-9 dk (~02:52)", "5/5 görsel, 168 sn.", "held", True),
        ("2 görselin 2'si üretilir, duvar saati 1-4 dk (~02:55)", "2/2 görsel, 62 sn.", "held", True),
        ("559 test, 0 hata (~03:12)", "559 test, 2 hata (biri dosya yazımıyla çakışma).", "missed", True),
        ("sunucu 1–5 sn içinde hazır, HTTP 200 (~02:40)", "Vite 0,33 sn'de hazırdı, sayfa açıldı.", "missed", True),
        ("1 oturum, 60–150 sn, 1024×1024 PNG (~03:30)",
         "ham görsel 1254×1254, işlenmiş hâli 1208×377 (1024×1024 tahmini tutmadı).", "not comparable", True),
        ("21 oturumun 19–21'i tamam, 35–45 dk (~04:50)",
         "21 oturumun 21'i tamamlandı, duvar saati ~17 dk (35–45 dk öngörüsü tutmadı, daha hızlı).", "held", True),
        ("4/4 oturum başarılı, toplam 5–9 dk (~06:56)", "4/4 başarılı, ~2,9 dk (ajanın ölçümü).", "missed", True),
        ("toplam 78", "78", "held", True),
        ("41 passed, 0 failed (~2 min)", "41 passed, 0 failed in 2.1 min", "held", False),
        ("41 geçer, 0 düşer (~2 dk)", "41 geçti, 0 düştü, 2,1 dk sürdü", "held", True),
        ("41 geçer, 0 düşer (~2 dk)", "40 geçti, 1 düştü, 2 dk sürdü", "missed", True),
        ("the build takes 3-5 min", "built in 7 min", "missed", False),
        ("34 files (~8 min)", "34 files, 3 min", "held", False),
        ("34 files (~8 min)", "36 files, 8 min", "missed", False),
        ("14-18 kept (~0.1 h)", "16 kept, 25 min", "held", False),
        ("tests 120-130 pass (~2 min)", "126 pass in 4 min 10 s", "held", False),
        ("5 min", "9 min", "missed", False),
        ("bekçi en çok 35 dakikada kapanır, 184 dosya", "41 dakikada kapandı, 184 dosya", "held", True),
        ("çekirdek 10–16 dakikada biter", "8 dakikada bitti", "missed", True),
        # no durations, though they begin like one
        ("34 files, 0 timeouts", "34 files, 5 timeouts", "missed", False),
        ("34 files, retried 1 time", "34 files, retried 7 times", "missed", False),
        ("34 dosya, 5 süreç", "34 dosya, 9 süreç", "missed", True),
        ("at least 90% coverage", "coverage 93%", "held", False),
        ("1,200 rows imported", "imported 1200 rows", "held", False),  # English groups thousands with commas
        ("1.200 satır aktarılır", "1200 satır aktarıldı", "held", True),  # Turkish with dots
    ]
    for prediction, observed, verdict, tr in cases:
        assert predict.compare(prediction, observed, tr)[0] == verdict, prediction
    details = predict.compare(*cases[0][:2], True)[1]
    assert [(d["label"], d["held"], d.get("direction")) for d in details] == [("görs", True, None),
                                                                              ("time", False, "low")]
    assert predict.compare("the build takes 3-5 min", "built in 7 min")[1][0]["direction"] == "high"


def test_several_percentages_pair_by_name_then_order_and_are_used_once():
    cases = [
        ("test-id %40–70, test-composition %0–15 (~45 dk)",
         "Train B6 PPO+LSTM, 3 seeds × 3M steps → test-id %62,5, bileşim %0; süre 69 dk.",
         "held", [("id", 62.5, True), ("composition", 0.0, True), ("", 69 * 60, False)]),
        ("validation@30 %60–75, validation-composition@8 %30–80 (~30 dk)",
         "Train AC-DoF v0, 3 seeds → validation@30 %78, bileşim@8 %22",
         "missed", [("validation", 78.0, False), ("composition", 22.0, False)]),
        ("10–30 dk; segment 120–250", "227 segment, 2.755 avantajlı dal, eşleşmeyen segment 0.",
         "held", [("", 227.0, True)]),
    ]
    for prediction, observed, verdict, want in cases:
        got, details = predict.compare(prediction, observed, True)
        assert got == verdict, prediction
        assert [(d.get("name", ""), d["observed"], d["held"]) for d in details] == want, prediction


def test_a_background_job_starts_only_with_a_measurable_prediction(col_data, tmp_path):
    assert "Prediction [key]" in bash(tmp_path, "python sim.py --games 450", "Run the tournament", True)
    assert bash(tmp_path, "python sim.py --games 450", "Run it. Prediction: it goes well", True)  # nothing to measure
    assert bash(tmp_path, "python sim.py --games 450", "Run it. Prediction [t1]: win rate 48–52 (~03:00)", True) is None
    assert bash(tmp_path, "sleep 600; echo wake", "Wait for the run", True) is None  # a wait has no result
    # a dev server has no result either, wherever the flags sit
    assert bash(tmp_path, "npm --prefix D:/game run dev -- --port 5190 --strictPort", "Start the server", True) is None
    assert bash(tmp_path, "npm --prefix D:/dev/game test 2>&1 | tail -12", "Run the game tests", True)
    assert bash(tmp_path, "python sim.py --games 450", "Run in the foreground") is None
    led = logged(col_data, "predictions")
    assert [(p["key"], p["low"], p["high"], p["source"], p["cwd"]) for p in led] == [
        ("t1", 48, 52, "command", str(tmp_path))]
    assert len(logged(col_data, "gate")) == 3


def test_a_step_that_cannot_be_taken_back_needs_a_prediction_even_in_the_foreground(col_data, tmp_path):
    for step in ("git push origin main", "git -C D:/repo push", "kaggle competitions submit -c arc -f sub.csv -m v2",
                 "npx gh-pages -d dist", "npm publish", "docker push me/app:1", "terraform apply -auto-approve"):
        assert "cannot be taken back" in bash(tmp_path, step, "Ship it"), step
    assert bash(tmp_path, "git push origin main", "Push. Prediction [push]: CI green, live version 60 (~2 min)") is None
    for harmless in ("git push --dry-run origin main", "git log --oneline gh-pages", "git status",
                     "npm publish --dry-run", "kubectl apply --dry-run=client -f x.yaml", "kaggle kernels list"):
        assert bash(tmp_path, harmless, "look") is None, harmless
    # a commit whose message mentions "git push" does not push; text is not a command
    message = "git commit -q -F - <<'MSG'\n- git push and kaggle kernels push now need a prediction\nMSG\ngit log -1"
    assert bash(tmp_path, message, "Commit") is None
    assert bash(tmp_path, 'git commit -m "note: git push later"', "Commit") is None
    assert "cannot be taken back" in bash(tmp_path, "git commit -m x && git push", "Commit and push")
    assert [g["kind"] for g in logged(col_data, "gate")] == ["final"] * 8


def test_the_ledger_compares_results_by_the_numbers_and_grounds_them(col_data, tmp_path):
    path = transcript(col_data.parent / "claude" / "projects", [
        user("run the tournament"),
        say("Prediction [t1]: win rate 48–52\nPrediction [t2]: takes at most 30 min\n"
            "Prediction [t3]: at most 3 errors"),
        call("Bash", command="python sim.py"),
        result("win rate 49.88 / 44 min"),
        say("Result [t1]: average 49.88\nResult [t2]: took 44 minutes\nResult [t3]: 2 errors\n"
            "**Result:** the tournament finished"),
    ])
    assert stop(path, tmp_path) is None
    assert stop(path, tmp_path) is None  # the same turn read again adds nothing
    led = logged(col_data, "predictions")
    assert sum(r["type"] == "prediction" for r in led) == 3
    assert [(r["key"], r["verdict"], r["grounded"], r.get("direction")) for r in led if r["type"] == "result"] == [
        ("t1", "held", True, None), ("t2", "missed", True, {"label": "time", "way": "high"}),
        ("t3", "held", False, None)]  # "2 errors" appears in no tool output


def test_a_result_in_a_command_description_is_read_and_the_reply_stays_clean(col_data, tmp_path):
    """29 Dec: 207 of a month's 532 replies ended in "Result [key]" lines the reader could make nothing of."""
    assert bash(tmp_path, "python sim.py", "Tournament. Prediction [t1]: win rate 48–52 (~2 min)", True) is None
    assert bash(tmp_path, "echo x >> log.md", "Note it. Result [t1]: win rate 53.5; Sonuç [none]: 3") is None
    path = transcript(col_data.parent / "claude" / "projects", [
        user("run the tournament"), call("Bash", command="cat out.txt"), result("win rate 53.5 / 44 min"),
        say("The tournament is done: a win rate of 53.5, higher than I expected.")])
    assert stop(path, tmp_path) is None
    assert stop(path, tmp_path) is None  # the same turn read again adds nothing
    assert [(r["type"], r["key"], r.get("verdict"), r.get("grounded")) for r in logged(col_data, "predictions")] == [
        ("prediction", "t1", None, None), ("result", "t1", "missed", True)]
    assert [r["labels"] for r in logged(col_data, "checks")] == [0, 0]


def test_what_a_description_can_hold_beside_a_result(col_data, tmp_path):
    """29 Dec review: each of these once opened, closed or lost the wrong prediction."""
    job = lambda text: bash(tmp_path, "python a.py", text, True)
    push = lambda text: bash(tmp_path, "git push origin main", text)
    # an older job's number is no prediction for this step
    assert "Prediction" in push("Push. Prediction [push]: CI goes green Result [t1]: 53.5")
    assert "Prediction" in push("Push. Result [t1]: 53.5 (prediction: 48-52)")
    assert push("Push. Result [t1]: 53.5. Prediction [push]: 6 jobs pass") is None
    assert job("Two at once. Prediction [a]: 5 files. Prediction [b]: 30-40 errors") is None
    assert [(r["key"], r["text"]) for r in logged(col_data, "predictions")] == [
        ("push", "6 jobs pass"), ("a", "5 files."), ("b", "30-40 errors")]
    # no number, no result; neither does a line with its own prediction beside it close anything
    bash(tmp_path, "tail log", "Look. Result [a]: still running")
    assert job("Again. Prediction [c]: 41 passed Result [c]: 41 passed") is None
    bash(tmp_path, "echo x", "Note (Result [b]: 97 errors);Result [push]: 6 jobs passed")
    path = transcript(col_data.parent / "claude" / "projects", [user("go"), say("Two of them are done.")])
    stop(path, tmp_path)
    assert [(r["key"], r["verdict"]) for r in logged(col_data, "predictions") if r["type"] == "result"] == [
        ("b", "missed"), ("push", "held")]
    assert predict.marks("HİPOTEZ [h]: 90 hata")[0][0] == "hypothesis"


def test_a_result_finds_its_own_run_of_a_key(col_data, tmp_path):
    """29 Dec, second review: each of these closed the wrong run, or lost the result."""
    job = lambda text: bash(tmp_path, "python a.py", text, True)
    note = lambda text: bash(tmp_path, "echo x", text)
    done = lambda: [(r["key"], r["verdict"]) for r in logged(col_data, "predictions") if r["type"] == "result"]
    projects = col_data.parent / "claude" / "projects"
    assert job("One. Prediction [run]: 10 files") is None and job("Two. Prediction [run-2]: 20 files") is None
    note("Result [run]: 10 files")
    path = transcript(projects, [user("go"), say("Hypothesis [h1]: 40-45 ms")])
    note("Result [h1]: 43 ms")  # the hypothesis stands in the message, its result in a command
    stop(path, tmp_path)
    assert done() == [("run", "held"), ("h1", "held")]
    assert job("Prediction [t]: 5 files") is None
    note("Result [t]: 5 files")  # written before the second run began
    assert job("Prediction [t]: 6 files") is None
    stop(path, tmp_path)
    assert done()[2:] == [("t", "held")]
    note("Result [t]: 99 files")
    note("Result [t]: 99 files.")  # a refused command written again
    stop(path, tmp_path)
    assert done()[3:] == [("t-5", "missed")]
    transcript(projects, [say("Result [t]: 99 files")], mode="a")
    stop(path, tmp_path)
    assert len(done()) == 4  # said again in the reply, it closes nothing more


def test_no_odd_line_costs_the_others_or_opens_the_gate(col_data, tmp_path, monkeypatch):
    assert bash(tmp_path, "python a.py", "Prediction [a]: 5 files", True) is None
    bash(tmp_path, "echo x", "Result [z]: 0.1,0.2,0.3 Result [a]: 5 files")
    (col_data / "state" / f"results-{SESSION}.1-cut.jsonl").write_bytes(b'{"word": "\xc4')
    path = transcript(col_data.parent / "claude" / "projects", [user("go"), say("Done.")])
    stop(path, tmp_path)
    assert [r["key"] for r in logged(col_data, "predictions") if r["type"] == "result"] == ["a"]
    assert not list((col_data / "state").glob("results-*"))
    assert bash(tmp_path, "git push", "Push. Prediction [p]: lr 0.5,0.7") is None
    assert "Prediction" in bash(tmp_path, "git push", "Push. Result [a]: 5 files (prediction: 4-6)")
    assert bash(tmp_path, "git push", "Result [a]: 5 files. Prediction: pushes 3 commits") is None
    monkeypatch.setattr(predict, "hold", lambda *a: (_ for _ in ()).throw(PermissionError("held")))
    assert predict.gate("s", "", "Bash", {"command": "git push", "description": "x"}) is not None


def test_a_due_prediction_comes_back_a_second_time_six_hours_later(col_data):
    ago = lambda h: (datetime.now(timezone.utc) - timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
    col_data.mkdir(parents=True, exist_ok=True)
    (col_data / "predictions.jsonl").write_text(json.dumps({"at": ago(9), "type": "prediction", "session": "s", "key": "push",
                                                            "text": "6 jobs pass", "due": ago(8)}) + "\n", encoding="utf-8")
    state = {}
    assert "[push]" in predict.reminder("s", state) and predict.reminder("s", state) == ""
    state["reminded"]["push"][0] = ago(7)
    assert "[push]" in predict.reminder("s", state)
    state["reminded"]["push"][0] = ago(7)
    assert predict.reminder("s", state) == ""  # twice is enough
    assert predict.reminder("s", {"reminded": ["push"]}) == ""  # the list an older version kept


def test_a_new_prediction_does_not_swallow_the_result_beside_it(col_data, tmp_path):
    assert bash(tmp_path, "python b.py", "Round two. Prediction [t2]: 10–12 min Result [t1]: 53.5", True) is None
    assert bash(tmp_path, "python c.py", "Üçüncü tur. Öngörü [t3]: 10–12 dk Sonuç [t2]: 11 dk", True) is None
    assert [(r["key"], r["text"]) for r in logged(col_data, "predictions")] == [("t2", "10–12 min"), ("t3", "10–12 dk")]


def test_no_text_asks_for_a_result_line_in_the_reply():
    from col.text import TEXT
    for lang, words in TEXT.items():
        for key in ("rule_predict", "gate_job", "gate_final", "due_tail"):
            assert "description" in words[key] and not re.search(r"in your reply|cevabında '", words[key]), (lang, key)


def test_a_quoted_marker_neither_opens_nor_closes_a_prediction(col_data, tmp_path):
    """What a real session wrote after the gate took its prediction; the quote once opened a second one."""
    assert bash(tmp_path, "python check.py", "run the check Prediction [check]: 41 passed (~1 sec)", True) is None
    projects = col_data.parent / "claude" / "projects"
    path = transcript(projects, [
        user("run the check"), call("Bash", command="python check.py"), result("41 passed"),
        say("I retried with the description `run the check Prediction [check]: 41 passed (~1 sec)`. This adds to the "
            "exact `run the check` text you asked for.\nI'll write `Result [check]: <observed>` when it is in."),
    ])
    stop(path, tmp_path)
    assert [(r["type"], r["key"]) for r in logged(col_data, "predictions")] == [("prediction", "check")]
    transcript(projects, [say("Prediction [check]: 41 passed\nResult [check]: 41 passed")], mode="a")
    stop(path, tmp_path)  # a message that names the open prediction restates it
    assert [(r["type"], r["key"], r.get("verdict")) for r in logged(col_data, "predictions")] == [
        ("prediction", "check", None), ("result", "check", "held")]


def test_a_hypothesis_that_fails_is_ruled_out(col_data, tmp_path):
    path = transcript(col_data.parent / "claude" / "projects", [
        user("why did the score drop"),
        say("Hypothesis [noise]: a rerun scores 46–50\nHypothesis [config]: the old config scores 46–50\n"
            "Hypothesis [code]: the old code scores 40–42"),
        call("Bash", command="python score.py"),
        result("score 41"),
        say("Result [noise]: 41\nResult [config]: 41\nResult [code]: 41"),
    ])
    stop(path, tmp_path)
    led = logged(col_data, "predictions")
    assert {r["kind"] for r in led} == {"hypothesis"}
    assert [(r["key"], r["verdict"]) for r in led if r["type"] == "result"] == [
        ("noise", "missed"), ("config", "missed"), ("code", "held")]


def _ago(hours):
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_a_due_prediction_comes_back_once_at_the_next_prompt(col_data):
    col_data.mkdir(parents=True, exist_ok=True)
    rec = {"at": _ago(2), "type": "prediction", "session": SESSION, "key": "rl4", "text": "average 48–52",
           "low": 48, "high": 52, "due": _ago(1), "source": "command"}
    (col_data / "predictions.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
    out = hook("UserPromptSubmit", prompt="how is it going")["hookSpecificOutput"]
    assert out["hookEventName"] == "UserPromptSubmit" and "[rl4]" in out["additionalContext"]
    assert hook("UserPromptSubmit", prompt="and now?") is None  # once is enough
    assert hook("UserPromptSubmit", session_id="other", prompt="how is it going") is None  # not its business


def test_only_fresh_open_predictions_come_back_newest_first(col_data):
    col_data.mkdir(parents=True, exist_ok=True)
    recs = [{"at": _ago(h + 1), "type": "prediction", "session": SESSION, "key": key, "text": "average 48–52",
             "low": 48, "high": 52, "due": _ago(h), "source": "command"}
            for key, h in (("old", 72), ("a", 30), ("b", 20), ("c", 10), ("d", 5))]
    (col_data / "predictions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
    text = hook("UserPromptSubmit", prompt="how is it going")["hookSpecificOutput"]["additionalContext"]
    assert [k for k in ("d", "c", "b", "a", "old") if f"[{k}]" in text] == ["d", "c", "b"]
    assert text.index("[d]") < text.index("[c]") < text.index("[b]")  # newest first
    text = hook("UserPromptSubmit", prompt="and now?")["hookSpecificOutput"]["additionalContext"]
    assert "[a]" in text and "[old]" not in text  # three days old: left alone
    assert hook("UserPromptSubmit", prompt="and now?") is None


def test_a_duration_sets_when_the_result_is_due():
    at = datetime(2026, 10, 27, 12, 0, tzinfo=timezone.utc)
    assert predict._due("3 files change (~2 min)", at) == "2026-10-27T12:02:00Z"
    assert predict._due("ortalama 48–52 (~1,5 saat)", at) == "2026-10-27T13:30:00Z"
    assert predict._due("quality is good", at) is None


def test_a_new_session_hears_the_rules_and_this_folders_record(col_data, tmp_path, monkeypatch):
    here, there = tmp_path / "here", tmp_path / "there"
    text = hook("SessionStart", cwd=str(here))["hookSpecificOutput"]["additionalContext"]
    assert "Prediction [key]" in text and "a commit you name must exist" in text and "record" not in text
    col_data.mkdir(parents=True, exist_ok=True)
    rows = [{"at": _ago(1), "type": "result", "kind": "prediction", "cwd": str(here), "verdict": v,
             "details": [{"label": "time", "held": v == "held", **({} if v == "held" else {"direction": w})}]}
            for v, w in (("held", ""), ("held", ""), ("missed", "low"), ("missed", "low"), ("missed", "low"),
                         ("missed", "high"))]
    (col_data / "predictions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    text = hook("SessionStart", cwd=str(here))["hookSpecificOutput"]["additionalContext"]
    assert "2 of the last 6 compared predictions held" in text
    assert "3 below the range and 1 above" in text.replace("came in ", "")
    assert "3 of 6 took less time than predicted, 1 more" in text
    assert "record" not in hook("SessionStart", cwd=str(there))["hookSpecificOutput"]["additionalContext"]
    monkeypatch.setenv("COL_PREDICT", "off")
    assert "Prediction [key]" not in hook("SessionStart", cwd=str(here))["hookSpecificOutput"]["additionalContext"]
    monkeypatch.setenv("COL_CLAIMS", "off")
    assert hook("SessionStart", cwd=str(here)) is None


# --- a prediction on a command that needs none --------------------------------------------------------------------------

@pytest.fixture
def clock(monkeypatch):
    """Two commands are never at the same moment; in one process they were (Windows may count in steps of 15.6 ms)."""
    ticks = itertools.count()
    now = SimpleNamespace(at=None, time=lambda: (now.at or time.time()) + next(ticks) / 1000, time_ns=time.time_ns)
    monkeypatch.setattr(predict, "time", now)
    return now


def run(description, command="python count.py", background=False, session="s", lang="en"):
    return predict.gate(session, "/work", "Bash", {"command": command, "description": description,
                                                   "run_in_background": background}, lang)


def read(*said, tools="", session="s", lang="en"):
    predict.update(session, "/work", list(said), tools, lang)
    return [(r["key"], r["verdict"]) for r in predict.rows() if r["type"] == "result"]


def aside():
    return [json.loads(f.read_text(encoding="utf-8")) for f in (common.DATA / "state").glob("foretold-*")]


@pytest.mark.parametrize("command, background", [("python count.py", False), ("sleep 600; cat out.txt", True)])
def test_a_prediction_the_gate_does_not_need_meets_its_result(clock, command, background):
    """In two weeks of the setup COL comes from, 1,007 of 2,028 predictions were dropped here."""
    assert run("Count. Prediction [t]: 48–52 points (~3 min)", command, background) is None
    assert predict.rows() == []  # nothing in the ledger until a result names it
    run("Note it. Result [T]: 53.5 points")
    assert read(tools="points 53.5") == [("t", "missed")]
    made, met = predict.rows()
    assert (made["key"], made["source"], made["aside"], made["text"], made["cwd"]) == (
        "t", "command", True, "48–52 points (~3 min)", "/work")
    assert (met["key"], met["grounded"], met["prediction"]) == ("t", True, made["text"])
    assert read("Result [t]: 50 points") == [("t", "missed")]  # it has met its result: a second one closes nothing


def test_one_without_a_result_stays_out_of_the_ledger_and_the_reminders(clock):
    run("Prediction: 7 rows\nLook. Prediction [a]: 5 files (~00:01)")
    assert read("Done.") == read("Result [b]: 5 files") == []
    assert predict.rows() == [] and predict.open_predictions("s") == [] and predict.reminder("s", {}) == ""
    run("Look. Result [a]: 5 files", session="s2")  # another conversation's key
    assert read(session="s2") == [] and [r["key"] for r in aside()] == ["a"]  # the one without a key has no way back
    os.utime(next((common.DATA / "state").glob("foretold-*")), (time.time() - 31 * 86400,) * 2)
    common.prune_state()
    assert aside() == []


def test_a_result_meets_the_newest_prediction_written_before_it(clock):
    run("Result [t]: 5 files")  # before any prediction: it speaks of nothing
    run("Prediction [t]: 5 files")
    assert read() == []
    run("Prediction [t]: 6 files. Prediction [t]: 7 files")
    run("Result [t]: 7 files")
    run("Prediction [t]: 9 files")  # the next round's, written after the result
    assert read() == [("t", "held")] and [r["text"] for r in predict.rows()][0] == "7 files"
    run("Result [t]: 9 files, second round")  # the same key again
    assert read() == [("t", "held"), ("t-2", "held")]
    # one in the ledger that is younger than the one aside is the one meant
    run("Prediction [u]: 1 file")
    run("Prediction [u]: 2 files", background=True)
    run("Result [u]: 2 files")
    assert read()[2:] == [("u", "held")]
    run("Result [u]: 1 file")  # and once that is closed, the older one aside is not dug up
    assert len(read()) == 3 and "1 file" not in [r["text"] for r in predict.rows()]


def test_keys_that_share_a_file_name_are_kept_apart(clock):
    run("Prediction [q]: 6 files. Prediction [Q]: 7 files")
    assert [r["body"] for r in aside()] == ["7 files"]  # one key, whatever its case
    for key, n in (("a/b", 1), ("a.b", 2), ("ölçüm", 3), ("lm", 4), ("*", 5), ("../x", 6)):
        run(f"Prediction [{key}]: {n} files")
    assert {f.parent for f in common.DATA.rglob("foretold-*")} == {common.DATA / "state"}
    run("Result [a/b]: 1 file. Result [ÖLÇÜM]: 3 files. Result [*]: 5 files. Result [../x]: 6 files. Result [?]: 9 files")
    assert read() == [("a/b", "held"), ("ölçüm", "held"), ("*", "held"), ("../x", "held")]


def test_rows_nobody_can_read_do_not_hide_the_others(clock, col_data):
    run("Prediction [t]: 5 files")
    for i, junk in enumerate((b"\xff\xfe\x00\xc3", b"", b"[1, 2]", b"5", b"null", b'{"key": "t", "ts": "then"}', b'{"ts": 1e12}',
                              b'{"key": "t", "ts": 1e12, "bo', b'{"key": 7, "ts": 9}', b'{"key": "t", "ts": 1e12}')):
        (col_data / "state" / f"foretold-s.t.{i}.json").write_bytes(junk)
    (col_data / "state" / "foretold-s.t.folder.json").mkdir()
    run("Result [t]: 5 files")
    assert read() == [("t", "held")] and not (col_data / "errors.log").exists()
    with open(col_data / "predictions.jsonl", "ab") as f:  # the ledger itself: two hooks wrote over each other
        f.write(b'\x9f"}\n')
    run("Prediction [u]: «5\u2028files\x85» 5 files")
    run("Result [u]: 5 files")
    assert read() == [("t", "held"), ("u", "held")]


def test_commands_that_start_together_lose_no_prediction(col_data):
    """Parallel tool calls and subagents share the session: appending to one file, five processes lost 140 to 178 of 1,000."""
    code = ("import sys, time; sys.path.insert(0, sys.argv[1]); from col import predict\n"
            "while time.time() < float(sys.argv[3]): pass\n"
            "for i in range(40): predict.gate('s', '', 'Bash', {'command': 'ls', 'description': "
            "f'Prediction [k]: {sys.argv[2]}{i:02} files'})")
    start = str(time.time() + 1.5)
    jobs = [subprocess.Popen([sys.executable, "-c", code, str(COL / "scripts"), str(n), start]) for n in range(1, 6)]
    assert [j.wait(timeout=60) for j in jobs] == [0] * 5
    assert len({r["body"] for r in aside()}) == 200


def test_the_row_keeps_the_time_it_was_written(clock):
    """Written ten minutes before midnight, its result after it."""
    clock.at = datetime(2026, 12, 31, 23, 50, tzinfo=timezone.utc).timestamp()
    run("Prediction [t]: 5 files (~20 min)")
    clock.at += 1800
    run("Result [t]: 5 files")
    assert read() == [("t", "held")]
    made = predict.rows()[0]
    assert (made["at"], made["due"], round(clock.at - made["ts"])) == ("2026-12-31T23:50:00Z", "2027-01-01T00:10:00Z", 1800)


def test_thousands_are_read_in_the_language_of_the_prediction(clock):
    run("Prediction [en]: 1,200 rows imported")
    run("Öngörü [tr]: 1.200 satır aktarılır", lang="tr")
    run("Öngörü [az]: 1.200 satır aktarılır", lang="tr")
    run("Result [en]: 1200 rows imported", lang="tr")
    run("Sonuç [tr]: 1200 satır aktarıldı. Sonuç [az]: 1,2 satır aktarıldı")
    assert sorted(read(lang="en")) == [("az", "missed"), ("en", "held"), ("tr", "held")]


def test_a_prediction_said_again_is_not_asked_for_once_that_one_met_its_result(clock, col_data):
    """11 stayed open in those two weeks because a later command repeated them in other words, and the result met those."""
    def due():
        old = [{**r, "due": _ago(1)} for r in predict.rows()]
        (col_data / "predictions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in old), encoding="utf-8")
        return predict.reminder("s", {})

    run("Prediction [t]: installer 145–160 MB", background=True)
    run("Prediction [u]: 5 files", background=True)
    run("Wait. Prediction [t]: the installer has 145–160 MB")
    run("Result [T]: 151 MB")
    assert read() == [("t-3", "held")] and [p["key"] for p in predict.open_predictions("s")] == ["t", "u"]
    assert "[u]" in due() and "[t]" not in due()
    run("Prediction [t]: installer 170–180 MB", background=True)  # the next job under that key is asked for again
    assert "170–180" in due() and "145–160" not in due()
    run("Prediction [t]: installer 190–200 MB", background=True)  # two jobs under one key: each is asked for
    assert "170–180" in due() and "190–200" in due()


def test_a_full_disk_costs_the_prediction_not_the_command(monkeypatch, col_data):
    monkeypatch.setattr(predict, "set_aside", lambda *a: (_ for _ in ()).throw(PermissionError("held")))
    assert run("Prediction [t]: 5 files") is None
    assert "PermissionError" in (col_data / "errors.log").read_text(encoding="utf-8")


def test_the_hooks_carry_a_foreground_prediction_to_its_verdict(col_data, tmp_path):
    assert bash(tmp_path, "python count.py", "Count. Prediction [t1]: win rate 48–52") is None
    assert bash(tmp_path, "echo x >> log.md", "Note it (Result [t1]: win rate 49.5)") is None
    path = transcript(col_data.parent / "claude" / "projects", [user("count"), say("The win rate is 49.5.")])
    assert stop(path, tmp_path) is None and stop(path, tmp_path) is None
    assert [(r["type"], r["key"], r.get("verdict")) for r in logged(col_data, "predictions")] == [
        ("prediction", "t1", None), ("result", "t1", "held")]


# --- a line that states its own verdict ---------------------------------------------------------------------------------

def verdict_of(prediction, observed, lang="en"):
    n = len(predict.rows())
    run(f"Prediction [v{n}]: {prediction}", lang=lang)
    run(f"Result [v{n}]: {observed}", lang=lang)
    read(lang=lang)
    return predict.rows()[-1]


def test_a_line_that_says_otherwise_is_contradicted(clock):
    for prediction, observed, said, computed in [
            ("34 files (~8 min)", "36 files (held)", "held", "missed"),
            ("34 files", "HELD, 36 files", "held", "missed"),
            ("34 files", "36 files, so the prediction held.", "held", "missed"),
            ("no new part; rank 181-192", "a new part; rank 188 — the prediction missed", "missed", "held"),
            ("rank 181-192", "rank 188; missed by 3", "missed", "held"),
            ("rank 181-192", "rank 188, it did not hold", "missed", "held"),
            ("20-28 packs, 1-3 errors", "6 packs, 1 error; I stopped it, not comparable.", "not comparable", "missed"),
            ("20–28 paket ve 1–3 hata", "6 paket, 1 hata; ben durdurdum, karşılaştırılamaz.", "not comparable", "missed"),
            ("3.000–8.000 yeni satır, en az 50 dosya", "5.588 satır, 64 yeni (TUTTU).", "held", "missed"),
            ("satır 81–92", "yeni dosya çıktı («çıkmaz» öngörüsü tutmadı); satır 88", "missed", "held"),
            ("satır 81–92", "satır 88 (TUTMADI)", "missed", "held")]:
        r = verdict_of(prediction, observed, "tr")
        assert (r["verdict"], r.get("said"), r.get("computed")) == ("contradicted", said, computed), observed
        assert "direction" not in r


def test_a_line_that_agrees_counts_or_judges_its_parts_keeps_the_computed_verdict(clock):
    for prediction, observed, verdict in [
            ("0 orders", "0 orders (held)", "held"),
            ("10-60 orders", "0 orders (prediction 10-60, missed).", "missed"),
            ("30-40 found; rank 20-25", "29 found (missed), rank 24 (held)", "missed"),
            ("34 files", "36 files (held), in 3 min (missed)", "missed"),  # both words, one of them on the duration
            # one beside a duration speaks of the duration
            ("21 runs, 35-45 min", "21 runs, 17 min (the 35-45 min prediction missed, faster)", "held"),
            ("21 oturum tamam, 35–45 dk", "21 oturum tamam, ~17 dk (35–45 dk öngörüsü tutmadı, daha hızlı)", "held"),
            ("21 oturum, 35 dakikada", "21 oturum, 17 dakikada (tutmadı)", "held"),
            ("30-40 min", "17 min (missed)", "missed"),
            # what is counted or described is no verdict
            ("34 hits, at most 3 missed", "34 hits, 2 missed", "held"),
            ("34 hits, at most 3 missed", "hits: 34, missed: 2", "held"),
            ("at most 3 frames missed", "2 frames missed.", "held"),
            ("34 files", "34 files. Missed: none", "held"),
            ("at most 5 results missed", "3 results missed.", "held"),
            ("en çok 5 öngörü", "3 öngörü tutmadı.", "held"),
            ("at least 60 requests", "50 requests, held 5 locks", "missed"),
            ("at least 60 requests", "50 requests, the lock held", "missed"),
            ("34 files", "36 files, not held", "missed"),
            ("34 files", "36 files, \"held\" in the log", "missed"),
            ("en çok 30 dosya", "34 dosya tuttu", "missed")]:
        r = verdict_of(prediction, observed)
        assert r["verdict"] == verdict and "said" not in r, observed
    # with nothing compared there is nothing to contradict
    run("Push. Prediction [push]: 6 jobs pass", "git push")
    assert read("Result [push]: held")[-1] == ("push", "not comparable")


def test_the_reported_number_is_one_that_decided(clock):
    r = verdict_of("34 files (~8 min)", "34 files, 3 min")
    assert (r["verdict"], r["observed"], r["expected"]) == ("held", 34, [34, 34])
    r = verdict_of("34 files (~8 min)", "3 min, 31 files")
    assert (r["observed"], r["direction"]) == (31, {"label": "file", "way": "low"})


def test_a_contradicted_line_counts_as_neither(clock, col_data):
    for observed in ("34 files, 3 min", "34 files, 3 min, again", "34 files, 9 min", "30 files", "31 files", "36 files (held)",
                     "34 files (missed)"):
        verdict_of("34 files (~8 min)", observed)
    line = predict.calibration("/work")
    # the durations beside a held count are told as durations, not as misses
    assert "3 of the last 5 compared predictions held" in line and "2 came in below the range and 0 above" in line
    assert "2 of 3 took less time than predicted, 1 more" in line
    text = report.report(1, "en")
    assert "3 held, 2 missed, 0 could not be compared" in text and "Contradicted: 2." in text
    assert "Misses: 2 below the range, 0 above" in text and "(held)" not in text and "(missed)" not in text
    assert "Çelişkili: 2." in report.report(1, "tr")


def test_about_may_stand_on_either_side_of_the_percent_sign():
    for text in ("isabet ~%85", "isabet %~85", "isabet ≈ %85", "isabet % ≈ 85", "isabet ~85%"):
        assert predict.compare(text, "isabet %84", True)[0] == "held", text
        assert predict.compare(text, "isabet %60", True)[0] == "missed", text


def test_a_long_line_is_read_in_time(clock):
    for unit in (" ", "held, ", "missed ", "(", "* ", "öngörü", "öngörü ", "it did not ", "by ~", "the ", "dakika", ", has "):
        line = (unit * 100_000)[:100_000]
        for pattern in (predict.SAYS, predict.SAYS_BEFORE, predict.SAYS_AFTER, predict.IN_TIME):
            start = time.perf_counter()
            for find in (pattern.search, pattern.match, pattern.fullmatch, lambda x: list(pattern.finditer(x))):
                find(line + "x")
            assert time.perf_counter() - start < 2, (unit, pattern.pattern[:30])
    start = time.perf_counter()
    assert predict.quantities("~" + " " * 20_000 + "x", True) == [] and time.perf_counter() - start < 2
    run("Prediction [t]: 5 files")
    start = time.perf_counter()
    assert read("Result [t]: 5 files " + "and 5 min " * 30 + "(missed) and 5 files " * 200) == [("t", "held")]
    assert time.perf_counter() - start < 3


@pytest.mark.parametrize("prediction, result, verdict", [
    ("p95 120-150 ms over 1000 requests (~5 min)", "p95 300 ms over 1000 requests, 2 min", "missed"),  # the thing measured
    ("26 pages open, slowest under 2.5 s (~3 min)", "26 pages open, slowest 2.66 s", "missed"),
    ("40 events, 171-176 s each (~2 h)", "40 events, 174 s each, 3 h", "held"),
    ("34 files (~40 s)", "34 files, 12 s", "held"),  # a bracket with nothing but a duration: the job's own
    ("34 files, 3-10 min", "34 files, 1 min", "held"),
    ("34 dosya, 8 dakikada biter", "34 dosya, 5 dakikada bitti", "held"),
    ("3 dosya, olay başı 171–176 saniyede", "3 dosya, olay başı 400 saniyede", "missed"),
    ("5 min", "9 min", "missed"),
])
def test_a_duration_that_is_itself_measured_decides(prediction, result, verdict):
    """Minutes and hours say how long the job takes; seconds are mostly what it was run to measure."""
    assert predict.compare(prediction, result)[0] == verdict


# --- repairs of the review before 0.5.6 ---------------------------------------------------------------------------------

@pytest.mark.parametrize("prediction, observed, verdict", [
    # the forecast said again without a bracket gives way to the number beside it
    ("34 files (~8 min)", "expected 34 files, got 30 files", "missed"),
    ("34 files (~8 min)", "expected 34 files, got 30", "missed"),
    ("34 files (~8 min)", "30 files; expected 34.", "missed"),
    ("34 files", "34 files expected, 30 files, held", "contradicted"),
    ("latency 40-60 ms, 5 runs", "predicted 40-60 ms, saw 71 ms, 5 runs", "missed"),
    ("60 sayfa taranır (~4 dk)", "60 sayfa bekleniyordu, 52 sayfa tarandı", "missed"),
    ("isabet %80-85", "beklenen %80-85, gelen %78", "missed"),
    # and stays where it is the observation
    ("34 files (~8 min)", "34 files as expected, 3 min", "held"),
    ("34 files, 0 errors (~8 min)", "the expected 34 files, 0 errors, 3 min", "held"),
    ("3 expected failures, 60 passed", "3 expected failures, 60 passed", "held"),
    ("34 files (~8 min)", "got the expected 34 files, exit code 0", "held"),
    ("34 files (~8 min)", "as expected 34 files, free slots: 7", "held"),
    # the verdict beside the job's own seconds speaks of them; "deadline:" is no forecast
    ("34 files (~40 s)", "34 files, 55 s (missed)", "held"),
    ("34 files (~40 s)", "36 files (held), 55 s", "contradicted"),
    ("34 files", "34 files, deadline: missed", "held"),
    ("34 files", "34 files, v2 cache: missed", "held"),
    ("34 files", "36 files: held", "contradicted"),
    ("34 files", "36 files. Prediction: held", "contradicted"),
    # days and rates are measured; a Turkish ending does not change the unit
    ("logs kept at least 14 days, 3 servers", "logs kept 9 days, 3 servers", "missed"),
    ("34 files (~2 days)", "34 files, 1 day", "held"),
    ("hız dakikada 50-70, 2 hata", "hız dakikada 20, 2 hata", "missed"),
    ("kuyruk en çok 2 dakikada boşalır", "kuyruk 75 saniyede boşaldı", "held"),
    ("kuyruk en çok 90 saniyede boşalır", "kuyruk 3 dakikada boşaldı", "missed"),
    ("süre 300, 34 dosya", "süre 200, 34 dosya", "held"),
    # everyday words around a number
    ("between 20 and 30 orders", "26 orders", "held"),
    ("between 20 and 30 orders", "36 orders", "missed"),
    ("startup below 800 ms (~1 min)", "startup 640 ms", "held"),
    ("fewer than 10 flaky tests", "3 flaky tests", "held"),
    ("more than 100 users", "140 users", "held"),
    ("no less than 100 users", "140 users", "held"),
    ("accuracy 0.82-0.86 (~20 min)", "accuracy 0.84 after 31 min", "held"),
])
def test_everyday_lines_get_the_verdict_a_reader_gives_them(clock, prediction, observed, verdict):
    assert verdict_of(prediction, observed, "tr")["verdict"] == verdict


@pytest.mark.parametrize("background", [False, True])
def test_each_round_of_the_same_words_counts_once(clock, background):
    """Run, fix, run again: the second "41 passed" is a result of its own. It was taken for the first one read again."""
    for observed in ("41 passed", "40 passed", "41 passed"):  # three rounds in one turn
        run("Prediction [t]: 41 passed", background=background)
        run(f"Result [t]: {observed}")
    assert read() == [("t", "held"), ("t-2", "missed"), ("t-3", "held")]
    run("Prediction [t]: 41 passed", background=background)
    run("Result [t]: 41 passed")
    run("Result [t]: 41 passed.")  # the command was refused and written again
    assert read()[3:] == [("t-4", "held")] and read("Result [t]: 41 passed")[4:] == []
    assert predict.open_predictions("s") == []


def test_words_said_again_close_no_older_prediction(clock):
    run("Prediction [t]: 41 passed", background=True)
    run("Prediction [t]: 42 passed", background=True)
    run("Result [t]: 42 passed")
    run("Result [t]: 42 passed")
    assert read() == [("t-2", "held")] and read() == [("t-2", "held")]
    assert [p["key"] for p in predict.open_predictions("s")] == ["t"]


def test_a_stop_that_dies_or_a_full_disk_loses_and_doubles_nothing(clock, monkeypatch, col_data):
    drop, append = predict._drop, predict._append
    run("Prediction [t]: 5 files", background=True)
    run("Prediction [t]: 6 files")
    run("Result [t]: 6 files")
    monkeypatch.setattr(predict, "_drop", lambda files: None)  # killed after the rows, before the files went
    assert read() == read() == [("t-2", "held")]
    monkeypatch.setattr(predict, "_drop", drop)
    assert read("Result [t]: 6 files") == [("t-2", "held")] and not list((col_data / "state").glob("results-*"))

    def full(row):
        if row["type"] == "result":  # between the two writes
            raise OSError("no space left")
        append(row)
    run("Prediction [u]: 7 files")
    run("Result [u]: 7 files")
    monkeypatch.setattr(predict, "_append", full)
    assert read() == [("t-2", "held")]
    monkeypatch.setattr(predict, "_append", append)
    assert read() == [("t-2", "held"), ("u", "held")] and read() == [("t-2", "held"), ("u", "held")]
    assert [r["key"] for r in predict.rows() if r["type"] == "prediction"] == ["t", "t-2", "u"]
    assert [p["key"] for p in predict.open_predictions("s")] == ["t"]


def test_a_result_read_again_closes_none_made_since(clock, monkeypatch):
    monkeypatch.setattr(predict, "_drop", lambda files: None)
    run("Prediction [t]: 6 files")
    run("Result [t]: 6 files")
    assert read() == read("Prediction [t]: 9 files") == [("t", "held")]


def test_a_row_from_an_older_version_is_no_second_result(clock, col_data):
    clock.at = time.time() - 60
    run("Prediction [t]: 4 files", background=True)
    run("Prediction [t]: 5 files", background=True)
    run("Result [t]: 5 files")
    read()
    old = [{k: v for k, v in r.items() if k != "ts" or r["type"] != "result"} for r in predict.rows()]
    (col_data / "predictions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in old), encoding="utf-8")
    clock.at += 120
    run("Result [t]: 5 files")  # its command written again: the older prediction is not this one's
    assert read() == [("t-2", "held")]
    run("Prediction [t]: 5 files")
    run("Result [t]: 5 files")
    assert read() == [("t-2", "held"), ("t-3", "held")]


def test_one_description_closes_the_last_round_and_opens_the_next(clock):
    run("Prediction [t]: 41 passed")
    run("Result [t]: 40 passed. Prediction [t]: 45 passed")
    run("Prediction [u]: 3 files Result [u]: 3 files")  # written before the command ran: no observation
    run("Result [t]: 45 passed")
    assert read() == [("t", "missed"), ("t-2", "held")]


def test_a_result_with_an_odd_line_end_is_read(clock):
    run("Prediction [t]: 5 files")
    run("Result [t]: 5 files «a\u2028b\x85»")
    assert read() == [("t", "held")]


def test_one_fetched_late_does_not_hide_a_younger_one(clock):
    run("Prediction [t]: 1 file")
    run("Result [t]: 1 file")
    run("Prediction [t]: 2 files")
    run("Prediction [t]: 3 files", background=True)  # in the ledger before the first one is fetched
    run("Result [t]: 3 files")
    assert read() == [("t-2", "held"), ("t", "held")]


def test_rows_from_before_the_duration_rule_are_still_counted(col_data):
    col_data.mkdir(parents=True, exist_ok=True)
    now = common.now()
    late = {"label": "time", "held": False, "direction": "high"}
    rows = [{"verdict": "missed", "direction": {"label": "time", "way": "high"}, "details": [{"label": "file", "held": True}, late]}] * 3
    rows += [{"verdict": "held"}, {"verdict": "held", "details": [{"label": "file", "held": True}]}, {"verdict": "not comparable"}]
    (col_data / "predictions.jsonl").write_text("".join(json.dumps(
        {"at": now, "type": "result", "session": "s", "key": str(i), "cwd": "/w", **r}) + "\n" for i, r in enumerate(rows)), encoding="utf-8")
    line = predict.calibration("/w")
    assert "2 of the last 5" in line and "0 came in below the range and 3 above" in line and "0 of 3 took less time" in line
    text = report.report(1, "en")
    assert "2 held, 3 missed, 1 could not be compared" in text and "Contradicted" not in text


def test_a_hundred_thousand_characters_take_under_a_second(clock):
    """In a reply nothing cuts a line; one of these took minutes."""
    for unit in ("5 s ", "5 files, ", "(expected ", "expected 5 files, ", "5 files expected ", " ", "(", "5-", "(~5 s) ", "held, 5 "):
        run("Prediction [t]: 5 files (~3 min)")
        start = time.perf_counter()
        read("Result [t]: 5 files " + (unit * 100_000)[:100_000] + "x")
        assert time.perf_counter() - start < 1, unit
    for unit in (" ", "*", "* ", "[", "\n", "Result "):
        start = time.perf_counter()
        predict.marks("Result" + (unit * 100_000)[:100_000])
        assert time.perf_counter() - start < 1, unit
