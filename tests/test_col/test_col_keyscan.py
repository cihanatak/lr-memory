"""The key scan before a commit or a push: a key on its way into a repository stops the command, and the reason names
the file, the line and the kind of key, never the key. A broken scan lets the command through, and so does a commit
whose repository cannot be told from the command, which leaves a row in the log."""
import json
import os
import subprocess
import time
from pathlib import Path

import pytest

from col import hooks, keyscan, report
from .colkit import bash, hook, logged

# built at run time, so that no key-shaped string sits in this file
KEY = "sk-" + "ant-" + "api03-" + "A1b2C3d4" * 6
AWS = "AKIA" + "ABCDEFGHIJ234567"
PUSH = "Push. Prediction [push]: 1 commit ahead (~1 min)"


def test_a_staged_key_stops_the_commit_and_is_never_repeated(col_data, repo):
    r, _, git = repo
    (r / "ok.py").write_text("print('hello')\n")
    (r / "conf.py").write_text(f"name = 'x'\nkey = '{KEY}'\n")
    git("add", "ok.py")
    assert bash(r, "git commit -m ok") is None  # conf.py is not staged
    git("add", "conf.py")
    reason = bash(r, 'git commit -m "add config"')
    assert "Anthropic key" in reason and "conf.py:2" in reason and keyscan.fingerprint(KEY) in reason
    assert KEY not in reason and KEY[8:] not in reason
    found = logged(col_data, "secrets")[0]["found"]
    assert [(f["kind"], f["file"], f["line"]) for f in found] == [("anthropic", "conf.py", 2)]
    assert KEY not in (col_data / "secrets.jsonl").read_text(encoding="utf-8")


def test_what_the_same_command_is_about_to_stage_is_scanned(repo):
    r, _, _ = repo
    (r / "conf.py").write_text(f"key = '{KEY}'\n")
    for cmd in ("git add . && git commit -m wip", "git add -A; git commit -m wip", "git commit -am wip",
                f"cd {r.as_posix()} && git add conf.py && git commit -m wip",
                f"git -C {r.as_posix()} add . && git -C {r.as_posix()} commit -m wip"):
        reason = bash(r.parent if r.as_posix() in cmd else r, cmd)
        if cmd == "git commit -am wip":
            assert reason is None, cmd  # -a stages tracked files only, and conf.py is new
        else:
            assert "conf.py:1" in reason, cmd
    assert bash(r, "git add other.py && git commit -m wip") is None  # conf.py stays out


def test_a_push_is_judged_on_the_commits_no_remote_has(repo, tmp_path):
    r, _, git = repo
    (r / "conf.py").write_text(f"key = '{AWS}'\n")
    git("add", "conf.py")
    git("commit", "-q", "-m", "config")
    assert "AWS access key" in bash(r, "git push -u origin HEAD", PUSH)
    (r / "conf.py").write_text("key = os.environ['KEY']\n")
    git("commit", "-q", "-am", "env")
    assert "conf.py:1" in bash(r, "git push -u origin HEAD", PUSH)  # the history still carries the key
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    git("remote", "add", "origin", str(bare))
    git("push", "-q", "origin", "HEAD")  # straight through git: the key has left already
    (r / "readme.md").write_text("hi\n")
    git("add", "readme.md")
    git("commit", "-q", "-m", "readme")
    assert bash(r, "git push origin HEAD", PUSH) is None


def test_taking_a_key_out_is_not_stopped(repo):
    r, _, git = repo
    (r / "conf.py").write_text(f"key = '{KEY}'\n")
    git("add", "conf.py")
    git("commit", "-q", "-m", "oops")
    (r / "conf.py").write_text("key = os.environ['KEY']\n")
    assert bash(r, "git add conf.py && git commit -m fix") is None  # only added lines count


def test_a_secrets_file_is_named_and_an_example_file_is_not(repo):
    r, _, _ = repo
    (r / ".env").write_text("DEBUG=1\n")
    (r / ".env.example").write_text("DEBUG=1\n")
    reason = bash(r, "git add .env .env.example && git commit -m env")
    assert "- .env: a file that holds secrets" in reason and ".env.example" not in reason


def test_an_allowed_fingerprint_passes(col_data, repo):
    r, _, _ = repo
    (r / "conf.py").write_text(f"key = '{KEY}'\n")
    assert keyscan.fingerprint(KEY) in bash(r, "git add . && git commit -m wip")
    col_data.mkdir(parents=True, exist_ok=True)
    (col_data / "secret_allow.txt").write_text(f"# a test key\n{keyscan.fingerprint(KEY)}\n", encoding="utf-8")
    assert bash(r, "git add . && git commit -m wip") is None


def test_the_scan_can_be_turned_off(repo, monkeypatch):
    r, _, _ = repo
    (r / "conf.py").write_text(f"key = '{KEY}'\n")
    monkeypatch.setenv("COL_SECRETS", "off")
    assert bash(r, "git add . && git commit -m wip") is None


def test_logs_keep_only_the_shape_of_a_key(col_data, tmp_path):
    assert keyscan.redact(f"curl -H 'x-api-key: {KEY}' -d id={AWS}") == "curl -H 'x-api-key: [anthropic]' -d id=[aws]"
    assert bash(tmp_path, f"curl -H 'x-api-key: {KEY}' https://api.example.com > out.json", "fetch", True)
    text = (col_data / "gate.jsonl").read_text(encoding="utf-8")
    assert KEY not in text and "[anthropic]" in text


def test_a_broken_scan_lets_the_command_through(col_data, monkeypatch, capsys):
    def broken(*args, **kwargs):
        raise RuntimeError("the scanner broke")

    monkeypatch.setattr(keyscan, "scan", broken)
    hooks.pre_tool({"tool_name": "Bash", "session_id": "s", "cwd": ".", "tool_input": {"command": "git commit -m x"}})
    assert capsys.readouterr().out == ""
    assert "the scanner broke" in (col_data / "errors.log").read_text(encoding="utf-8")


@pytest.fixture
def keyed(tmp_path):
    """A repository whose a.txt (tracked) and sub/b.txt (new) carry a key, in a folder with a blank in its name."""
    r = tmp_path / "my work" / "repo"
    (r / "sub").mkdir(parents=True)
    (r.parent / "other").mkdir()

    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=r, check=True, capture_output=True)

    git("init", "-q")
    (r / "a.txt").write_text("one\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "one")
    (r / "a.txt").write_text(f"one\n{AWS}\n", encoding="utf-8")
    (r / "sub" / "b.txt").write_text(f"{AWS}\n", encoding="utf-8")
    return r


def gate(command, cwd, tool="Bash"):
    return keyscan.gate("s1", tool, {"command": command}, str(cwd))


@pytest.mark.parametrize("command", [
    'R="{r}"; cd "$R" && git add . && git commit -q -m x',
    'UP="{up}"\ncd "$UP/repo" && git add -A && git commit -q -m x',
    'UP="{up}"; cd "${{UP}}/repo/sub"; cd "$UP/repo"; git add . ; git commit -m x',
    'R="{r}"; git -C "$R" add . && git -C "$R" commit -q -m x',
    'UP="{up}" R="$UP/repo"; git -C "$R" add . && git -C "$R" commit -q -m x',
    'for d in other repo; do git -C "{up}/$d" commit -q -a -m x; done',
    'for d in repo other; do cd "{up}/$d"; git add .; git commit -q -m x; done',
    'cd "{r}" && git add . && git -c user.name="A B" -c user.email="$(git log -1 --format="%ae")" commit -q -m x',
    'cd "{r}"\nG=(-c user.name="A B" -c user.email=a@b.invalid)\ngit add .\ngit "${{G[@]}}" commit -q -m x',
    'git --git-dir="{r}/.git" --work-tree="{r}" add . && git --git-dir "{r}/.git" --work-tree "{r}" commit -a -m x',
    '(cd "{r}" && git add . && git commit -q -m x)',
    'if [ -d "{r}" ]; then cd "{r}"; git commit -am x; fi',
    'cd "{r}" && git commit -q -m x -- a.txt',
    'cd "{r}" && git commit -q -m "two words" a.txt',
    'cd "{r}" && bash -lc "git add . && git commit -q -m x"',
    'bash -c \'cd "{r}" && git add . && git commit -q -m x\'',
    'cd "{r}"\nfor f in none.txt sub/b.txt; do git add "$f"; done; git commit -q -m x',
    'cd "{r}" && git add . && git commit -m "$(cat <<\'EOF\'\nA title; it\'s (one\n\ncd /nowhere\nEOF\n)" && git status',
    "cd \"{r}\" && git add . && git commit -q -F - <<'M' && git push\nM[0] = 1; it's fine\nM\ngit log -1",
    # a quote or a bracket read wrongly used to swallow the commit behind it
    "echo $'don\\'t' && cd \"{r}\" && git commit -am 'x'",
    'N="$(grep -c \'def (\' none.txt)"; cd "{r}" && git commit -am "x"',
    'cd "{r}" && N="$(echo $(echo $(echo "a; cd /nowhere; b")))" && git commit -am "x"',
    'N="$(a $(b $(c $(d $(e $(f))))))" && cd "{r}" && git commit -am "x"',  # deeper than the scan reads: still one word
    "cat > n.txt <<\\E\nit's\nE\ncd '{r}' && git commit -am 'x'",
    "cat > n.txt <<'THE END'\nit's\nTHE END\ncd '{r}' && git commit -am 'x'",
    "echo \"$(cat <<'E'\nit's \"a (b\nE)\" && cd '{r}' && git commit -am 'x'",
    # the folder the line stands in
    'cd "{r}/sub" && cd "$PWD/.." && git commit -am x',
    'cd "{r}/sub" && R="$(git rev-parse --show-toplevel 2>/dev/null)" && cd "{up}" && git -C "$R" commit -am x',
    'cd "{r}" && cd "{up}" && cd - >/dev/null && git commit -am x',
    'cd "{r}/sub" && R=$(pwd)/..; cd /; cd "$R" && git commit -am x',
    'cd "{r}" && pushd; git commit -am x',
    'pushd "{r}" && pushd / && popd && git commit -am x',
    'cd "{r}" && (cd / && ls) && git commit -am x',
    'builtin cd "{r}" && git commit -am x',
    # what was added from another folder of the same repository
    'cd "{r}/sub" && git add b.txt && cd .. && git commit -m x',
    '(cd "{r}/sub" && git add .); git -C "{r}" commit -m x',
    'cd "{r}"; for f in 1 2 3 4 5 6 7 8 9 10 11 a.txt; do git add "$f"; done; git commit -m x',
    # a commit whose output goes into a word
    'R="{r}"; OUT="$(cd "$R" && git add . && git commit -m "a b" 2>&1)"; echo "$OUT"',
    'cd "{r}" && if ! OUT=$(git commit -am x); then echo "$OUT"; fi',
    'cd "{r}"; OUT=`git add . && git commit -m x`',
    "cd '{r}'; OUT=\"$(git commit -am $'it\\'s' 2>&1)\"; echo 'done'",
    # a script handed to another shell
    'cd "{r}" && eval "git add . && git commit -m x"',
    'cd "{up}" && cmd //c "cd /d repo/sub && git add . && git commit -m x"',
    'powershell.exe -NoProfile -Command "Set-Location \'{r}\'; git add .; git commit -m \'x y\'"',
    'pwsh -c \'$r = "{r}"; git -C $r commit -am x\'',
])
def test_the_scan_finds_the_repository_however_the_command_names_it(keyed, tmp_path, command):
    reason = gate(command.format(r=keyed.as_posix(), up=keyed.parent.as_posix()), tmp_path)
    assert reason and "AWS access key" in reason and AWS not in reason


@pytest.mark.parametrize("command", [
    "$r = '{r}'; Set-Location $r; git add .; git commit -m 'it''s'",
    '$up = "{up}"\n$r = "$up\\repo"\ngit -C "$r" add . ; git -C $R commit -m x',
    "Set-Location -LiteralPath '{r}'\ngit add .\ngit commit -m @'\ncd /nowhere; x\n'@",
    "Push-Location \"{r}\"; git add .; & 'C:/Program Files/Git/cmd/git.exe' -c user.name=\"A B\" commit -m x 2>$null",
    "Set-Location \"{r}\"; git add .; $out = git commit -m x",
    "<# it's a \"note #> Set-Location '{r}'; git commit -am 'x'",
    "Set-Location '{r}'; Push-Location; git commit -am 'x'",
    "$m = @'\nit's\n'@; Set-Location '{r}'; git commit -am $m",
    "cmd /c 'cd /d \"{r}\" & git add . & git commit -m x'",
    "Set-Location '{r}'; Write-Host \"$(git add .; git commit -m x)\"",
])
def test_the_powershell_tool_is_read_as_powershell(keyed, tmp_path, command):
    back = lambda p: str(p).replace("/", "\\")  # noqa: E731
    reason = gate(command.format(r=back(keyed), up=back(keyed.parent)), tmp_path, "PowerShell")
    assert reason and "AWS access key" in reason


def test_the_hook_itself_refuses_both_shells(keyed, tmp_path):
    """The whole way, as Claude Code calls it: a new process with the event on stdin."""
    for tool, command in (("Bash", f'R="{keyed.as_posix()}"; cd "$R" && git add . && git commit -m x'),
                          ("PowerShell", f'$r = "{keyed}"; Set-Location $r; git add .; git commit -m x')):
        out = hook("PreToolUse", tool_name=tool, cwd=str(tmp_path), tool_input={"command": command, "description": "x"})
        assert "a.txt:2: AWS access key" in out["hookSpecificOutput"]["permissionDecisionReason"], tool


def test_a_folder_is_read_as_its_system_writes_it(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    home = tmp_path.as_posix()
    assert keyscan.resolve("/c/work/x", "") == ("C:/work/x" if os.name == "nt" else "/c/work/x")  # Git Bash only
    assert keyscan.resolve("~/x", "") == keyscan.resolve("x/y/..", home) == f"{home}/x"
    for command in ("cd ~/x && git push", 'cd "$HOME/x" && git push', "cd ~ && cd x && git push"):
        assert keyscan.git_calls(command, "") == [(f"{home}/x", "push", [])], command


@pytest.mark.parametrize("command, why", [
    ('cd "$NOT_SET_HERE" && git add . && git commit -m "private words"', "folder not known"),
    ('cd "$(dirname "$0")/x" && git push origin main', "folder not known"),
    ('cd - && git push', "folder not known"),
    ('R=.; read -r R < where.txt; git -C "$R" commit -am "private words"', "folder not known"),
    ("for d in " + ". " * 50 + "; do git status; git push; done", "folder not known"),  # the turns past the fortieth
    ('cd "$(git rev-parse --show-toplevel)/no-such-folder" && git push origin main', "no repository there"),
    ('git add $(cat private-list.txt) && git commit -m x', "files not known"),
    ('git commit -m x $PRIVATE_FILES', "files not known"),
    ('mkdir new && cd new && git add ../sub/b.txt && cd .. && git commit -m x', "files not known"),
    ('git $OPTIONS commit -m "private words"', "folder not known"),
    ('R=$(cat where.txt); git -C "$R" commit -am "private words"', "folder not known"),
    ('cd no-such-folder && git commit -am "private words"', "no repository there"),
])
def test_a_repository_that_cannot_be_told_leaves_a_row_and_the_command_runs(keyed, col_data, command, why):
    """The session's own folder holds a key, but the commit goes elsewhere: refusing it would be a false alarm."""
    assert gate(command, keyed) is None
    (row,) = logged(col_data, "secrets")
    assert set(row) == {"at", "session", "unscanned", "why"} and (row["session"], row["why"]) == ("s1", why)
    assert row["unscanned"] in (["commit"], ["push"])
    assert not any(w in json.dumps(row) for w in ("private", "$", "no-such", "git "))  # the command stays out of the log


def test_a_scanned_commit_and_a_command_that_commits_nothing_leave_no_row(keyed, col_data):
    assert gate("git add nothing.txt && git commit -m x", keyed) is None
    assert gate('cd "$X"; git log --oneline | grep commit; git stash push', keyed) is None
    assert gate("echo 'git commit' # git push\ncat <<'E'\ngit push\nE", keyed) is None
    assert logged(col_data, "secrets") == []


@pytest.mark.parametrize("command", [
    "cd sub && git add t.txt && cd .. && git commit -m x",  # only what was added from there
    "git add -u sub && git commit -m x",  # -u leaves new files out, and takes only the path it names
    "git add -A sub/t.txt && git commit -m x",
    "git add sub/t.txt && git commit -m x && git add .",
    "echo 'say $(git commit -am x)' \"and \\$(git commit -am x) or \\`git commit -am x\\`\"; git commit -m x",
    "git commit -m \"$(cat <<'E'\nrun $(git add . && git commit -am x)\nE\n)\"",
    "(OUT=$(cd '{up}/other' && git commit -am x)); git commit -m x",
    "git commit -m a.txt",  # a message, and the file of a redirect, are no files of the commit
    "git commit -m x > a.txt",
    'cd "{up}/other" && git add . && cd - && git commit -m x',
    "pwsh -c 'git status'; git commit -m x",
    'echo "$(cat <<\'E\'\nE) git add . \nE\n)"; git commit -m x',
])
def test_what_the_commit_does_not_take_is_no_reason_to_refuse(keyed, command):
    (keyed / "sub" / "t.txt").write_text("nothing here\n", encoding="utf-8")
    assert gate(command.format(up=keyed.parent.as_posix()), keyed) is None


def test_an_add_without_a_path_takes_the_whole_tree(keyed, col_data):
    """`git add -A` in a subfolder stages every folder's changes, `git add .` only its own."""
    (keyed / "sub" / "b.txt").unlink()
    assert "a.txt:2" in gate("cd sub && git add -A && git commit -m x", keyed)
    assert "a.txt:2" in gate('git add -A "$SOME" && git commit -m x', keyed)
    assert gate("cd sub && git add . && git commit -m x", keyed) is None


def test_a_powershell_value_that_a_command_prints_is_not_known(keyed, col_data):
    assert gate("$r = Join-Path . sub; git -C $r commit -am x", keyed, "PowerShell") is None
    assert [r["why"] for r in logged(col_data, "secrets")] == ["folder not known"]


def test_a_folder_that_may_not_be_entered_does_not_end_the_scan(keyed, monkeypatch):
    is_dir = Path.is_dir

    def entered(p):
        if p.name == "locked":
            raise PermissionError("no")
        return is_dir(p)

    monkeypatch.setattr(Path, "is_dir", entered)
    assert "a.txt:2" in gate("git -C /locked push; git commit -am x", keyed)


def test_the_report_counts_what_was_not_scanned(keyed):
    for command in ('cd "$X" && git push', 'cd "$Y" && git commit -m x && git push'):
        gate(command, keyed)
    assert "Key scan: 2 commits or pushes let through unscanned" in report.report(30, "en")
    assert "Anahtar taraması: 2 commit ya da push taranmadan ya da eksik taranarak geçti" in report.report(30, "tr")
    gate("git commit -am x", keyed)
    assert "1 commits or pushes stopped (AWS access key 1).\nKey scan: 2 commits" in report.report(30, "en")


def test_two_commits_written_alike_are_both_scanned(keyed, tmp_path):
    """`git commit -F -` twice in one command: the text of a message is no part of the call, the files before it are."""
    text = "git add none.txt && git commit -q -F - <<'M'\none\nM\ngit add sub/b.txt && git commit -q -F - <<'M'\ntwo\nM"
    assert "sub/b.txt" in gate(f'cd "{keyed.as_posix()}"\n{text}', tmp_path)
    calls = keyscan.git_calls("git add a; git commit; git add b; git commit; git add a", str(tmp_path))
    assert [(c[1], *c[2]) for c in calls] == [("add", "a"), ("add", "b"), ("commit",)]


@pytest.mark.parametrize("command, left", [
    ("cat <<'E'\nE[q] = 1\nE\ngit push", "cat  \ngit push"),
    ("a <<'E' && git push\nx\n  E \t\r\nb", "a   && git push\nb"),  # the rest of the opening line is still command
    ("a <<'MY-END.1'\nit's; git push\nMY-END.1", "a  "),
    ("a <<E\nb <<F\nF\nE\nc <<F\nd\nF\n", "a  \nc  \n"),  # what a text holds opens nothing
    ("echo $((1<<2)); a <<E\nx\nE\nb", "echo $((1<<2)); a  \nb"),
    ("a <<< word\nword\nb", "a <<< word\nword\nb"),
    ("a <<E\nno end\nb", "a <<E\nno end\nb"),
    ("a <<\\E\nx\nE\nb", "a  \nb"),
    ("a <<'THE END'\nEND\nTHE END\nb", "a  \nb"),
    ("$(a <<E\nx\nE) b", "$(a  ) b"),  # inside $(...) the bracket may close the text
    ("a <<E\nE) x\nE\nb", "a  \nb"),  # and nowhere else
    ("a <<E", "a <<E"),
])
def test_the_text_of_a_heredoc_is_no_command(command, left):
    assert keyscan._plain(command) == left


def test_the_scan_runs_nothing_of_the_command(keyed, tmp_path):
    mark = (tmp_path / "ran").as_posix()
    gate(f'R="$(touch {mark})"; cd "$R$(touch {mark})" && git commit -m "`touch {mark}`"', keyed)
    assert not Path(mark).exists()


def test_a_variable_that_doubles_itself_stays_small(tmp_path):
    for shell, line in (("Bash", "a=/xx; " + "a=$a$a; " * 18 + "git -C $a push"),
                        ("PowerShell", "$a = '/xx'; " + '$a = "$a$a"; ' * 18 + "git -C $a push")):
        ((folder, *_),) = keyscan.git_calls(line, str(tmp_path), shell)
        assert 2000 < len(folder) < 10000


def test_reading_a_long_broken_command_stays_fast(tmp_path):
    """The hook has 20 s in all. Until each `<<` stopped looking for its own end, the first of these took 18."""
    began, code = time.time(), "  cout << x << endl;\n" * 3000
    for text in ("cat <<'CPP'\n" + code, "python -c '" + code + "'", '"a" ' * 60000, '"$(' * 4000, "'" + '"\\' * 9000,
                 "a=( " * 5000, "x <<'E'\n" * 3000, "$(" * 6000, '"' + "$(a) " * 6000, "$('" * 6000, "$((" * 6000, '"$(git a) " ' * 6000,
                 "for f in " + "w " * 50 + "; do :; done; echo " + "w " * 20000):
        for shell in ("Bash", "PowerShell"):
            keyscan.git_calls(text + "; git commit", str(tmp_path), shell)
    assert time.time() - began < 15
