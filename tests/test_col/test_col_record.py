"""One opening of the transcript serves a whole background reading (record.py), and a reading has a share of the record."""
import json
import os
import subprocess
import sys
import threading
import time

from col import record, refute
from .colkit import COL
from .test_col_refute import SID, answer, asked, cli, problem, stop, world  # noqa: F401

# a process that cannot open the transcript itself: what it reads came through the reading's one opening
DENIED = f'''import builtins, json, sys
sys.path.insert(0, r"{COL / 'scripts'}")
from pathlib import Path
from col import refute
own = builtins.open
def deny(p, *a, **k):
    if str(p) == sys.argv[1]:
        raise PermissionError("opened again")
    return own(p, *a, **k)
builtins.open = deny
print(json.dumps([refute.search(Path(sys.argv[1]), 10 ** 7, "306", 40)[0], refute.read_row(Path(sys.argv[1]), 0)]))
'''


def child(path, **env):
    return subprocess.run([sys.executable, "-c", DENIED, str(path)], env={**os.environ, **env}, capture_output=True, text=True,
                          encoding="utf-8", timeout=60)


def test_the_searches_of_a_reading_share_one_opening(world):
    path = world["path"]
    plain = refute.search(path, 10 ** 7, "306", 40), refute.read_row(path, world["at"][2])
    assert "opened again" in child(path).stderr
    with record.served(path):
        assert (refute.search(path, 10 ** 7, "306", 40), refute.read_row(path, world["at"][2])) == plain
        for _ in range(3):
            assert json.loads(child(path).stdout) == [plain[0][0], "[user] why does the line drop?"]
        with open(path, "ab") as f:
            f.write(json.dumps({"type": "user", "message": {"content": "306 again"}}).encode() + b"\n")
        assert refute.search(path, 10 ** 7, "306", 40)[0] == plain[0][0] + 1  # what was added since is there
    assert record.VAR not in os.environ
    assert "opened again" in child(path).stderr


def test_long_records_come_whole(tmp_path, monkeypatch):
    path = tmp_path / "s.jsonl"
    path.write_bytes(b"".join(b'{"n": %d}\n' % i for i in range(5000)))
    monkeypatch.setattr(record, "CHUNK", 999)
    with record.served(path), record.opened(path) as f:
        assert isinstance(f.raw, record._Remote)
        assert f.read() == path.read_bytes()
        f.seek(9)
        assert f.readline() == b'{"n": 1}\n'


def test_another_file_and_a_reading_that_is_over_are_opened_as_ever(world, tmp_path):
    other = tmp_path / "other.jsonl"
    other.write_bytes(b"other\n")
    with record.served(world["path"]):
        with record.opened(other) as f:
            assert not hasattr(f.raw, "_conn") and f.read() == b"other\n"
        late, half = os.environ[record.VAR], record.opened(world["path"])
        head = half.raw.read(100)
    assert head + half.raw.read(10 ** 6) == world["path"].read_bytes()[:len(head) + 10 ** 6]  # from the file, from there on
    half.close()
    began = time.time()
    assert "opened again" in child(world["path"], **{record.VAR: late}).stderr and time.time() - began < 15
    assert "opened again" in child(world["path"], **{record.VAR: "not json"}).stderr


def test_without_the_key_nothing_is_handed_out_and_nobody_waits(world, monkeypatch):
    from multiprocessing.connection import Client
    with record.served(world["path"]):
        address, _, name = json.loads(os.environ[record.VAR])
        silent = Client(address)
        monkeypatch.setenv(record.VAR, json.dumps([address, "00" * 32, name]))
        with record.opened(world["path"]) as f:
            assert not hasattr(f.raw, "_conn")
        monkeypatch.undo()
        began = time.time()
        with record.opened(world["path"]) as f:
            assert isinstance(f.raw, record._Remote) and f.read(5) and time.time() - began < 3
        silent.close()


def test_claude_code_may_move_and_delete_the_file_meanwhile(world):
    with record.served(world["path"]):
        os.replace(world["path"], world["path"].with_suffix(".old"))
        world["path"].with_suffix(".old").unlink()


def test_nothing_stays_behind(world):
    before = threading.active_count()
    for _ in range(5):
        with record.served(world["path"]), record.opened(world["path"]) as f:
            f.read()
    time.sleep(0.3)
    assert threading.active_count() <= before + 1


def test_no_pipe_to_be_had_costs_nothing(world, monkeypatch):
    monkeypatch.setattr(record, "_Served", lambda p: (_ for _ in ()).throw(OSError("no socket")))
    with record.served(world["path"]):
        assert refute.search(world["path"], 10 ** 7, "306", 40)[0]


def test_a_reading_has_its_share_and_no_more(world, tmp_path):
    share = tmp_path / "share.txt"
    share.write_text("")
    world["env"][record.SHARE] = str(share)
    before = str(world["at"][3])
    assert "306" in cli(world, "evidence", SID, before, "search", "306").stdout and len(share.read_text().split()) == 1
    assert cli(world, "evidence", SID, before, "search", "(").returncode == 1 and len(share.read_text().split()) == 2
    share.write_text("10\n" * (record.CALLS - 1))
    assert "306" in cli(world, "evidence", SID, before, "read", str(world["at"][2])).stdout
    assert cli(world, "evidence", SID, before, "search", "306").stdout.strip() == record.SPENT
    share.write_text(f"{record.CHARS}\n")
    assert cli(world, "evidence", SID, before, "read", "0").stdout.strip() == record.SPENT
    del world["env"][record.SHARE]
    assert "306" in cli(world, "evidence", SID, before, "search", "306").stdout


def test_the_background_reader_gets_both(world):
    """The hook as Claude Code runs it, with a reader that runs the command it was given."""
    (world["tmp"] / "stub.py").write_text('''import json, os, re, subprocess, sys
sys.stdin.reconfigure(encoding="utf-8")
tool = re.search(r'(?m)^  (.+) search "<regex>"', sys.stdin.read()).group(1)
out = subprocess.run(tool + ' search "306"', shell=True, capture_output=True, text=True, encoding="utf-8").stdout
share = os.environ["COL_EVIDENCE_SHARE"]
open(os.environ["STUB_LOG"], "a", encoding="utf-8").write(json.dumps({"out": out, "served": bool(os.environ.get("COL_RECORD")),
    "share": share, "used": len(open(share).read().split())}) + "\\n")
print(open(os.environ["STUB_ANSWER"], encoding="utf-8").read())
''', encoding="utf-8")
    answer(world, problem(world))
    r = stop(world)
    assert r.returncode == 2 and "in 58 minutes" in r.stderr
    [seen] = asked(world)
    assert "306" in seen["out"] and seen["served"] and seen["used"] == 1 and not os.path.exists(seen["share"])


def test_a_greedy_pattern_costs_one_command_and_not_the_reading(world, tmp_path):
    """Every written file is one line of JSON in the record; "a.*b" matched all of it and used up the share at once."""
    row = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "w", "name": "Write", "input": {
        "content": "retries = 3\\n" + "x = 1\\n" * 3000 + "raise error"}}]}}
    with open(world["path"], "ab") as f:
        f.write((json.dumps(row).encode() + b"\n") * 20)
    share = tmp_path / "share.txt"
    share.write_text("")
    world["env"][record.SHARE] = str(share)
    out = cli(world, "evidence", SID, "10000000", "search", "retries.*error").stdout
    assert out.count("retries = 3") == refute.SHOWN and "raise error" in out and "[...]" in out and len(out) < 16_000
    assert "306" in cli(world, "evidence", SID, "10000000", "search", "306").stdout
    share.write_text(f"{record.CHARS - 50}\n")  # what is left is what is given
    assert len(cli(world, "evidence", SID, "10000000", "search", "retries").stdout.strip()) <= 50
    assert cli(world, "evidence", SID, "10000000", "search", "306").stdout.strip() == record.SPENT


def test_a_share_file_in_use_does_not_cost_the_reading_and_a_late_search_makes_none(tmp_path, monkeypatch):
    old = tmp_path / "share-old.txt"
    old.write_text("1")
    os.utime(old, (time.time() - 2 * 86400,) * 2)
    with record.share(tmp_path) as f:
        assert not old.exists() and record.share_left() is None
        monkeypatch.setenv(record.SHARE, str(f))
        record.share_take(7)
        assert record.share_left() == record.CHARS - 7
        monkeypatch.setattr(type(f), "unlink", lambda *a, **k: (_ for _ in ()).throw(PermissionError("in use")))
    monkeypatch.undo()
    f.unlink()
    monkeypatch.setenv(record.SHARE, str(f))
    record.share_take(5)
    assert not f.exists()


def test_a_reading_that_broke_is_on_record_as_not_read(world):
    (world["tmp"] / "stub.py").write_text("raise SystemExit('API Error: 529 overloaded')", encoding="utf-8")
    assert stop(world).returncode == 0
    rows = [json.loads(x) for x in (world["tmp"] / "data" / "refute.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(r["event"], r["why"]) for r in rows] == [("error", "RuntimeError")]

