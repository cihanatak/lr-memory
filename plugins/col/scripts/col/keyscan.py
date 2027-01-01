"""Key scan before a commit or a push. Deterministic, zero tokens.

A commit is judged on what it will record: the staged diff, the tracked changes when -a is given, and the files a
`git add` earlier in the same command is about to stage (the hook runs before the command, so they are not staged
yet). A push is judged on the commits no remote has yet. Only added lines count. A hit blocks the command and names
the file, the line and the kind of key, never the key. Any failure of the scan lets the command through: a broken
scanner must not stop the user's work.

Which repository that is, the command says: `steps` reads it as its shell would, with the folder changes and the
variables it sets itself, and runs nothing of it. Cut at every `&&` instead, 41 of 478 real commits were never scanned
and nothing said so. A commit or push whose repository or files still cannot be told goes through and leaves a row in
the log.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
from bisect import bisect_left
from pathlib import Path

from col import common
from col.text import name, t

PATTERNS = {
    "anthropic": r"sk-ant-[A-Za-z0-9_\-]{20,}",
    "openai": r"(?<![\w-])sk-(?:proj-)?[A-Za-z0-9_\-]{32,}",
    "github": r"\bgh[pousr]_[A-Za-z0-9]{36,}|\bgithub_pat_[A-Za-z0-9_]{60,}",
    "gitlab": r"\bglpat-[A-Za-z0-9_\-]{20,}",
    "aws": r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    "google": r"\bAIza[0-9A-Za-z_\-]{35}\b",
    "slack": r"\bxox[abprs]-[A-Za-z0-9\-]{10,}",
    "stripe": r"\b(?:sk|rk)_live_[0-9a-zA-Z]{24,}",
    "huggingface": r"\bhf_[A-Za-z0-9]{30,}",
    "npm": r"\bnpm_[A-Za-z0-9]{36}\b",
    "kaggle": r"KAGGLE_KEY\s*[=:]\s*[\"']?[0-9a-f]{32}",
    "private": r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP |ENCRYPTED )?PRIVATE KEY-----",
}
COMPILED = {kind: re.compile(p) for kind, p in PATTERNS.items()}
# git's own prefilter for a push: only commits whose diff touches one of these are read in full (on a 66-commit image
# repository, reading every patch took about 3 s and this about 1 s); a superset of PATTERNS
PICKAXE = (r"sk-ant-|sk-proj-|sk-[A-Za-z0-9_-]{32}|AKIA[0-9A-Z]|ASIA[0-9A-Z]|gh[pousr]_|github_pat_|glpat-|AIza|"
           r"xox[abprs]-|[sr]k_live_|hf_[A-Za-z0-9]|npm_[A-Za-z0-9]|KAGGLE_KEY|PRIVATE KEY-----")
SECRET_FILE = re.compile(r"(?:^|/)(?:\.env(?:\.[\w-]+)?|id_rsa|id_ed25519|kaggle\.json|\.?credentials\.json|"
                         r"[^/]+\.pem|[^/]+\.p12|[^/]+\.pfx)$", re.I)
EXAMPLE_FILE = re.compile(r"\.env\.(?:example|sample|template|dist)$", re.I)
# what opens one: <<E, <<-E, <<\E, <<'E', <<"THE END"; inside $(...) or not
HEREDOC = re.compile(r"(?P<sub>\$\([^\n()<>]*)?"
                     r"(?P<op>(?<!<)<<-?[ \t]*(?:(['\"])(?P<quoted>[^'\"\n]+)\3|\\?(?P<word>\w[\w.-]*)))")
HERE_STRING = re.compile(r"@(['\"])[ \t\r]*\n.*?\n\1@", re.S)  # PowerShell's
QUOTED = r"(?!\$')[^()\"']|\"[^\"]*\"|'[^']*'|\$'(?:\\.|[^'\\])*'"  # or a character that opens nothing
SUBST = rf"\((?:{QUOTED})*\)"
for _ in range(4):  # brackets in brackets, five deep
    SUBST = rf"\((?:{QUOTED}|{SUBST})*\)"
SUBST = r"\$" + SUBST  # $(...) is one piece of a word; it is read for the git calls in it, and never run
PRINTED = {"Bash": re.compile(rf"(?<!\\)(?:{SUBST}|`[^`]*`)"), "PowerShell": re.compile(rf"(?<!`){SUBST}")}
# the two of them whose answer is known without running anything
FOLDER_NOW = re.compile(r"\$\(\s*(pwd|git rev-parse --show-toplevel)(?:\s+2>\s*/dev/null)?\s*\)")


def _lexer(esc: str, single: str):
    """The pieces of a command line; `esc` is the shell's escape character, `single` its '...'. A "..." whose $(...) cannot
    be read still ends at the next quote (`plain`): one quote left over turned the rest of the command inside out."""
    return re.compile(rf"""(?P<space>(?:{esc}\r?\n|[ \t\r])+|<\#.*?\#>|(?<![^\s;&|()])\#[^\n]*)
        |(?P<redir>(?:\d*|&)(?:<{{1,3}}|>>?)&?)
        |(?P<sep>&&|\|\|?|;+|&|\n|[()])
        |(?P<array>\w+)\+?=\(
        |{single}
        |"(?P<double>(?:{esc}.|{SUBST}|\$(?!\()|[^"$\\`]|(?!{esc})[\\`])*)"
        |"(?P<plain>(?:{esc}.|(?!{esc})[^"])*)"
        |(?P<raw>\$\{{[^}}]*\}}|{SUBST}|{esc}.|(?!{esc})[\\`]|[^\s;&|()'"<>$\\`]+|.)""", re.S | re.X)


LEXERS = {"Bash": _lexer(r"\\", r"'(?P<single>[^']*)'|\$'(?P<ansi>(?:\\.|[^'\\])*)'|(?P<tick>`[^`]*`)"),
          "PowerShell": _lexer("`", r"'(?P<single>(?:[^']|'')*)'")}
VAR = re.compile(r"\$(?:\{(?:env:)?(\w+)\}|(?:env:)?(\w+))")
WHOLE_LIST = re.compile(r"\$\{(\w+)\[[@*]\]\}")  # "${G[@]}"
SET = re.compile(r"(\w+)=(.*)", re.S)
SET_PS = re.compile(r"\$(?:env:)?(\w+) ?=")
LEAD = {"if", "then", "elif", "else", "while", "until", "do", "!", "{", "}", "time", "command", "builtin", "export", "local",
        "declare", "readonly"}  # what may stand before the command itself, or before an assignment
CD = {"cd", "chdir", "sl", "set-location", "pushd", "push-location"}
# what runs a script handed to it as a word, and the option the script stands after
SHELL = re.compile(r"(?:.*[\\/])?(?:(?P<sh>(?:ba|z|da|k)?sh)|(?P<ps>pwsh|powershell)|(?P<cmd>cmd))(?:\.exe)?|"
                   r"(?P<eval>eval)", re.I)
SCRIPT = {"sh": r"-\w*c", "ps": r"(?i)-c(?:o\w*)?", "cmd": r"(?i)//?[ck]"}
TURNS = 40  # of a loop; a longer one is counted as not scanned
VALUED = ("-C", "-c", "--git-dir", "--work-tree", "--namespace")  # git's own options that take the next word
# a commit's options that take the next word: the words left over are the files it names
COMMIT_VALUED = re.compile(r"-[a-zA-Z]*[mFCct]$|--(?:message|file|author|date|template|re(?:use|edit)-message|trailer|"
                           r"cleanup|fixup|squash)$")
MAX_BYTES = 4 << 20
ALLOW = "secret_allow.txt"


def redact(text: str) -> str:
    """Text with every key-shaped string replaced by its kind, for a log."""
    for kind, rx in COMPILED.items():
        text = rx.sub(f"[{kind}]", text)
    return text


def resolve(p: str, here: str) -> str:
    """The full path of `p` seen from `here`, or "" when it cannot be told: a variable nobody set, an unknown folder."""
    if not p or "$" in p or "`" in p:
        return ""
    p = re.sub(r"^~(?=[\\/]|$)", lambda m: str(Path.home()), p)
    if os.name == "nt":  # Git Bash writes /c/x for C:/x
        p = re.sub(r"^/([a-zA-Z])(?=/|$)", lambda m: f"{m.group(1).upper()}:/", p)
    if not re.match(r"[A-Za-z]:[\\/]|[\\/]", p):
        if not here:
            return ""
        p = f"{here}/{p}"
    return os.path.normpath(p.replace("\\", "/")).replace("\\", "/")


def _plain(cmd: str) -> str:
    """The command without the text of its heredocs. The rest of the opening line is still command (`git commit -F -
    <<'MSG' && git push`), and only a line with nothing but the word ends the text: `E[q] = 1` does not end <<'E'. Inside
    $(...) `EOF)` ends it too, as in bash. The closing line is looked up, not searched for from every `<<`: on 3,000 lines
    of C++ whose end was missing that search took 18 s, and the hook has 20."""
    ends, at, out = {}, 0, []
    for line in cmd.split("\n"):  # by its word: where a line begins, and where the command goes on
        word = line.strip(" \t\r")
        ends.setdefault(word, []).append((at, at + len(line)))
        if ")" in word:
            ends.setdefault(word.partition(")")[0] + ")", []).append((at, at + line.index(")")))
        at += len(line) + 1
    at = 0
    for m in HEREDOC.finditer(cmd):
        eol = cmd.find("\n", m.end())
        if m.start("op") < at or eol < 0:
            continue
        word = m["word"] or m["quoted"]
        lines = [ends.get(w, []) for w in ([word, word + ")"] if m["sub"] else [word])]
        closing = [x[k] for x in lines for k in [bisect_left(x, (eol,))] if k < len(x)]
        if closing:
            out += [cmd[at:m.start("op")], " ", cmd[m.end():eol]]
            at = min(closing)[1]
    return "".join(out) + cmd[at:]


def steps(cmd: str, cwd: str, shell: str = "Bash", turn: int = 0):
    """(folder, words) for each simple command of a shell line, in order. Follows `cd`, a subshell and the variables the
    line sets itself; "" is a folder that cannot be told. A `for` over written-out words is read once, with the word its
    variable holds at that `turn`."""
    cmd = _plain(cmd) if shell == "Bash" else HERE_STRING.sub(" '' ", cmd)
    fold = str.lower if shell == "PowerShell" else str  # $Repo and $repo are one name there
    names, lists = {fold(n): str(Path.home()) for n in ("HOME", "USERPROFILE")}, {}
    here, last = Path(cwd).as_posix() if os.path.isabs(cwd or "") else "", ""  # last: where `cd -` goes
    outer, pushed, words, printed = [], [], [], []
    word, bare, redir, array, first = None, True, False, None, ""
    for m in [*LEXERS[shell].finditer(cmd), None]:
        kind, text = (m.lastgroup, m.group(m.lastgroup)) if m else ("sep", "\n")
        if kind == "array" and word is None and not words:
            array = lists[text] = lists.get(text, []) if "+=" in m.group(0) else []
            continue
        if kind in ("double", "raw", "tick") and "git" in text:
            printed += PRINTED[shell].findall(text)
        if kind in ("single", "ansi", "double", "plain", "tick", "raw", "array"):
            bare = bare and kind == "raw"
            if kind == "single":
                text = text.replace("''", "'")
            elif shell == "Bash" and "\\" in text:  # a backslash before a letter is a Windows path, not an escape
                text = re.sub(r"\\([^\w.])", r"\1", text)
            word = (word or "") + (m.group(0) if kind == "array" else text)
            continue
        if word is not None:  # a blank, a redirect or a separator ends the word
            whole = WHOLE_LIST.fullmatch(word)
            word = FOLDER_NOW.sub(lambda v: (here if v.group(1) == "pwd" else _root(here)) or v.group(0), word)
            names[fold("PWD")] = here or "$PWD"
            known = lambda v: names.get(fold(v.group(1) or v.group(2)), v.group(0))  # noqa: E731
            full = VAR.sub(known, word)
            for inner in printed:  # `out=$(git push 2>&1)` runs before the command it stands in, in a shell of its own
                yield from steps(VAR.sub(known, inner[2 if inner[0] == "$" else 1:-1]), here, shell, turn)
            printed = []
            split = shell == "Bash" and bare and "$" in word and "$(" not in word  # PowerShell keeps a bare $r whole
            new = lists.get(whole.group(1), [word]) if whole else full.split() if split else [full]
            put = SET.fullmatch(full) if shell == "Bash" and all(w in LEAD for w in words) else None
            if array is not None:
                array += new
            elif redir:  # the file of a redirect is no word of the command
                pass
            elif put:
                names[put.group(1)] = put.group(2)[:4096]  # longer than any folder, and `a=$a$a` stays small
            else:
                words += new
                first = first or word
            word, bare, redir = None, True, redir and array is not None
        if kind == "redir":
            redir = True
        if kind != "sep":
            continue
        if array is not None:
            array = None if text == ")" or m is None else array
            continue
        while words and words[0] in LEAD:
            words.pop(0)
        put = SET_PS.match(" ".join([first, *words[1:2]])) if shell == "PowerShell" else None
        head = words[0].lower() if words else ""
        if put:  # a value of more than one word (`$r = Join-Path ...`, `$out = git commit ...`) is what a command prints
            at = 0 if "=" in first else 1
            words = [w for w in (words[at].partition("=")[2], *words[at + 1:]) if w]
            names[fold(put.group(1))] = words[0][:4096] if len(words) == 1 and text != "(" else "$"
            yield here, words
        elif head == "for" and len(words) > 3:
            names[words[1]] = words[3:][min(turn, len(words) - 4)]
            yield here, words
        elif head in ("for", "read", "unset"):  # the value is no longer the one written above
            for w in words[1:]:
                names.pop(w, None)
        elif head in CD:
            to = next((w for w in words[1:] if w == "-" or not w.startswith("-")), "")
            pushed += [here] if head.startswith("push") else []
            if to == "-":
                here, last = last, here
            elif to or not head.startswith("push"):  # a bare `pushd` stays, a bare `cd` goes home
                here, last = resolve(to or ("~" if shell == "Bash" else ""), here), here
        elif head in ("popd", "pop-location"):
            here = pushed.pop() if pushed else ""
        elif words:
            yield here, words
        words, redir, first = [], False, ""
        if shell == "Bash" and text == "(":
            outer.append((here, last))
        elif shell == "Bash" and text == ")" and outer:
            here, last = outer.pop()


def git_call(here: str, words: list):
    """(folder, subcommand, args) when these words call git, else None."""
    i = next((k for k, w in enumerate(words) if re.split(r"[\\/]", w)[-1].lower() in ("git", "git.exe")), None)
    if i is None:
        return None
    repo, i = here, i + 1
    while i < len(words) and words[i].startswith("-"):
        opt, given, value = words[i].partition("=")
        if opt in VALUED and not given:
            i += 1
            value = words[i] if i < len(words) else ""
        if opt == "-C":
            repo = resolve(value, repo)
        elif opt == "--git-dir":
            repo = re.sub(r"/\.git$", "", resolve(value, repo))
        i += 1
    if i < len(words) and "$" in words[i]:  # options in a variable nobody read: the folder may be among them
        repo, i = "", next((k for k in range(i, len(words)) if words[k] in ("add", "commit", "push")), i)
    return (repo, words[i].lower(), words[i + 1:]) if i < len(words) else None


def _inner(here: str, words: list) -> list:
    """The git calls of a script handed to another shell as a word: `bash -lc "git add . && git commit -m x"`, `cmd /c`,
    `pwsh -Command`, `eval`."""
    k, kind = next(((k, m.lastgroup) for k, m in enumerate(map(SHELL.fullmatch, words)) if m), (len(words), "eval"))
    if kind != "eval":
        k = next((j for j in range(k + 1, len(words)) if re.fullmatch(SCRIPT[kind], words[j])), len(words))
    script = " ".join(words[k + 1:k + 2] if kind == "sh" else words[k + 1:])  # all but sh read every word that is left
    if kind == "cmd":
        script = re.sub(r"(?i)\b(cd|chdir) /d\b", r"\1", script)
    return git_calls(script, here, "PowerShell" if kind == "ps" else "Bash") if "git" in script else []


def git_calls(cmd: str, cwd: str, shell: str = "Bash") -> list:
    """(folder, subcommand, args) for each git call in a shell command; folder "" when it cannot be told. Of calls written
    alike an `add` stands at its first place, a commit or push at its last: `git commit -F -` twice in one command, or
    once in each turn of a loop, still comes after every file added before it."""
    calls, turn, turns, most, cut = [], 0, 1, min(TURNS, max(9, 400_000 // (len(cmd) + 1))), False
    while turn < turns:  # `for d in api web; do cd ~/x/$d; git push; done` pushes from each of them
        for here, words in steps(cmd, cwd, shell, turn):
            if words[:1] == ["for"]:
                turns, cut = min(max(turns, len(words) - 3), most), cut or len(words) - 3 > most
                continue
            call = git_call(here, words)
            for c in [call] if call else _inner(here, words):
                if c[1] != "add" and c in calls:
                    calls.remove(c)
                if c not in calls:
                    calls.append(c)
        turn += 1
    return calls + [("", c[1], []) for c in calls if cut and c[1] in ("commit", "push")][:1]


def _root(folder: str) -> str:
    """The repository `folder` lies in, or "". Looked up on disk: no process, and never the hook's own folder."""
    here = Path(folder)
    try:
        if folder and here.is_dir():
            for p in (here, *here.parents):
                if (p / ".git").exists() or (p / "HEAD").is_file() and (p / "objects").is_dir():
                    return p.as_posix()
    except OSError:  # a folder this user may not enter must not end the scan of the others
        pass
    return ""


def _named(args: list) -> list:
    """The files a commit names. It records those as they are on disk, whether they are staged or not."""
    out, k = [], 0
    while k < len(args):
        if args[k] == "--":
            return out + args[k + 1:]
        out += [] if args[k].startswith("-") else [args[k]]
        k += 2 if COMMIT_VALUED.match(args[k]) else 1
    return out


def _git(repo: str, *args: str) -> str:
    try:  # the hook has 20 s in all; one slow repository must not use them up
        r = subprocess.run(["git", "-C", repo, *args], capture_output=True, timeout=7)
    except subprocess.TimeoutExpired:
        common.log("secrets", {"timeout": " ".join(args[:3])})
        return ""
    return r.stdout[:MAX_BYTES].decode("utf-8", errors="replace") if r.returncode == 0 else ""


def _added_lines(diff: str):
    """(file, line, text) for every added line of a unified diff or of `git log -p` output."""
    path, line = None, 0
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            path = None if raw.endswith("/dev/null") else raw[4:].removeprefix("b/")
        elif raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            line = int(m.group(1)) if m else 0
        elif raw.startswith("+") and path:
            yield path, line, raw[1:]
            line += 1
        elif not raw.startswith("-") and path:
            line += 1


def _untracked(repo: str, paths: list) -> list:
    return [p for p in _git(repo, "ls-files", "--others", "--exclude-standard", "-z", "--", *paths).split("\0") if p]


def _file_lines(repo: str, rel: str):
    f = Path(repo) / rel
    try:
        if f.stat().st_size > MAX_BYTES:
            return
        data = f.read_bytes()
    except OSError:
        return
    if b"\0" in data[:8000]:  # binary
        return
    for n, text in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
        yield rel, n, text


def _changes(calls: list) -> tuple:
    """The added lines and the new file names that the commits and pushes in this command would send."""
    lines, files, staged_soon = [], set(), {}
    for repo, sub, args in calls:
        if sub == "add":
            # a commit takes what was added from any folder of the repository; -A and -u without a path add the whole tree
            paths = [a for a in args if not a.startswith("-")]
            tracked, whole = {"-u", "--update"} & set(args), {"-A", "--all", "-u", "--update"} & set(args)
            where = _root(repo) if whole and not paths else repo
            soon = staged_soon.setdefault(_root(repo), {}).setdefault((where, not tracked), set())
            soon.update(["."] if not paths or whole and any("$" in p for p in paths) else paths)
        elif sub == "commit":
            diff = _git(repo, "diff", "--cached", "-U0", "--no-color", "--no-ext-diff")
            if any(a in ("-a", "--all") or re.match(r"^-[a-zA-Z]*a[a-zA-Z]*$", a) for a in args):
                diff += "\n" + _git(repo, "diff", "-U0", "--no-color", "--no-ext-diff")
            elif _named(args):
                diff += "\n" + _git(repo, "diff", "-U0", "--no-color", "--no-ext-diff", "--", *_named(args))
            for (where, new), soon in staged_soon.pop(_root(repo), {}).items():
                diff += "\n" + _git(where, "diff", "-U0", "--no-color", "--no-ext-diff", "--", *sorted(soon))
                for rel in _untracked(where, sorted(soon)) if new else []:
                    files.add(rel)
                    lines.extend(_file_lines(where, rel))
            lines.extend(_added_lines(diff))
            files.update(re.findall(r"^\+\+\+ b/(.+)$", diff, re.M))
        elif sub == "push":
            pos = [a for a in args if not a.startswith("-")]
            src = pos[1].lstrip("+").split(":")[0] if len(pos) > 1 and pos[1].lstrip("+").split(":")[0] else "HEAD"
            rng = [src, "--not", "--remotes", "-n", "200"]
            for c in _git(repo, "log", "--format=%H", "-E", "-G" + PICKAXE, *rng).split()[:20]:
                lines.extend(_added_lines(_git(repo, "show", "-U0", "--no-color", "--no-ext-diff", "--format=", c)))
            files.update(n for n in _git(repo, "log", "--format=", "--name-only", "--diff-filter=A", *rng)
                         .splitlines() if n.strip())
    return lines, files


def fingerprint(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()[:16]


def _allowed() -> set:
    try:
        lines = (common.DATA / ALLOW).read_text(encoding="utf-8").splitlines()
    except OSError:
        return set()
    return {x.strip() for x in lines if x.strip() and not x.strip().startswith("#")}


def scan(cmd: str, cwd: str, lang: str = "en", shell: str = "Bash", session: str = "") -> list:
    """Findings as {kind, file, line, mask, fp}. The secret itself never leaves this function."""
    calls = [c for c in git_calls(cmd, cwd, shell) if c[1] in ("add", "commit", "push")]
    lost = [c for c in calls if c[1] != "add" and not _root(c[0])]
    why = "no repository there" if all(c[0] for c in lost) else "folder not known"
    away = any(c[1] == "add" and not _root(c[0]) for c in calls)  # `mkdir x && cd x && git add ../y`: no such folder yet
    calls = [c for c in calls if _root(c[0])]
    if not lost and (away or any("$" in a for c in calls if c[1] != "push" for a in (c[2] if c[1] == "add" else _named(c[2])))):
        lost, why = [c for c in calls if c[1] == "commit"], "files not known"  # `git add $(...)`: scanned, but for those
    if lost:  # counted, so that what the scan cannot see is itself seen; the command's own words stay out of the log
        common.log("secrets", {"session": session, "unscanned": sorted({c[1] for c in lost}), "why": why})
    if not any(c[1] in ("commit", "push") for c in calls):
        return []
    allowed = _allowed()
    lines, files = _changes(calls)
    found, seen = [], set()
    for rel in sorted(files):
        if SECRET_FILE.search(rel) and not EXAMPLE_FILE.search(rel) and fingerprint(rel) not in allowed:
            found.append({"kind": "file", "file": rel, "line": 0, "mask": rel, "fp": fingerprint(rel)})
    for rel, n, text in lines:
        for kind, rx in COMPILED.items():
            for m in rx.finditer(text):
                fp = fingerprint(m.group(0))
                if fp in allowed or (rel, fp) in seen:
                    continue
                seen.add((rel, fp))
                found.append({"kind": kind, "file": rel, "line": n, "fp": fp,
                              "mask": t(lang, "mask", head=m.group(0)[:4], n=len(m.group(0)))})
    return found


def gate(session: str, tool: str, inp: dict, cwd: str, lang: str = "en"):
    """The reason to refuse a commit or a push that would carry a key, else None."""
    cmd = str(inp.get("command", ""))
    if tool not in ("Bash", "PowerShell") or "git" not in cmd or not re.search(r"\b(?:commit|push)\b", cmd):
        return None
    found = scan(cmd, cwd, lang, tool, session)
    if not found:
        return None
    common.log("secrets", {"session": session, "found": [{k: f[k] for k in ("kind", "file", "line", "fp")}
                                                         for f in found]})
    lines = [t(lang, "secrets_line", where=f"{f['file']}:{f['line']}" if f["line"] else f["file"],
               kind=name(lang, "kinds", f["kind"]), mask=f["mask"], fp=f["fp"]) for f in found[:8]]
    return "\n".join([t(lang, "secrets_head"), *lines, t(lang, "secrets_tail", allow=common.DATA / ALLOW)])
