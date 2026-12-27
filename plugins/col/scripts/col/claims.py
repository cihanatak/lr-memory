"""Claim check at Stop: what the final message says against what exists and what ran. Zero model tokens.

A model closing a task often says more than it did, and a second model reading the transcript catches that barely
better than chance (AUROC at most 0.65 where it was measured); checks against the disk and the tool output do the
work. So the final message's checkable claims are checked: a commit it names must exist, a file it cites must be on
disk, a test count it gives must appear in real test output, "done, I fixed it" needs a tool run in the turn, and
"committed" needs a commit. What cannot be checked is left alone: no commit is looked up when no repository is in
reach, and a path the message says is gone is not looked for.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from glob import escape, glob
from pathlib import Path

# git ids; one counts only when it holds a digit and a letter and sits near the word commit
HEX = re.compile(r"(?<![\w#/.-])([0-9a-f]{7,40})(?![\w-])")
# an absolute path cited in backticks: a drive (C:\ or D:/), the home folder (~/), a Git Bash drive (/c/) or a Unix
# folder that holds files, macOS's /private (its temp folders), /Volumes and /Library among them; "/api/v1/health"
# and slash commands are not paths
CODE_PATH = re.compile(r"`((?:[A-Za-z]:[\\/]|~[\\/]|/(?:home|Users|tmp|var|opt|etc|usr|srv|mnt|workspace|root|private|"
                       r"Volumes|Library|Applications|[A-Za-z])/)[^`<>|*?\n]+)`")
MD_LINK = re.compile(r"\]\(<?([^)\s>]+)>?\)")
GONE_AFTER = re.compile(r"\b(?:yok|silindi|silinmiş|kaldırıldı|bulunamadı|bulunmuyor|oluşmadı|yazılmadı|olmayan|"
                        r"değil|not found|missing|deleted|removed|no longer|does not exist|doesn't exist|was moved|"
                        r"is gone|not created|not written)", re.I)
GONE_BEFORE = re.compile(r"\b(?:deleted|removed|dropped|deleting|removing|sildim|kaldırdım|silinen|kaldırılan)\b"
                         r"[^`\n]{0,20}$", re.I)
TEST_CLAIM = re.compile(
    r"\b(\d{1,5})\s+(?:yeni\s+)?test\w*\s+(?:(?:hepsi|tamamı|tümü)\s+)?(?:d[ea]\s+)?(?:geçti|geçiyor|geçer|başarılı)"
    r"|\b\d{1,5}\s+test\w*\s+(\d{1,5})'\w+\s+(?:d[ea]\s+)?(?:geçti|geçiyor|başarılı)"
    r"|\b(\d{1,5})\s+(?:of|out of)\s+\d{1,5}\s+(?:tests?|specs?)\s+(?:passed|pass)"
    r"|\b(\d{1,5})(?:\s*/\s*\d{1,5})?\s+(?:new\s+|unit\s+|integration\s+|e2e\s+)?(?:tests?|specs?)\s+"
    r"(?:passed|pass|passing|are\s+passing|succeeded|green)\b"
    r"|\ball\s+(\d{1,5})\s+(?:tests?|specs?)\s+(?:passed|pass|passing)\b"
    r"|\b(\d{1,5})\s+passed\b", re.I)
# a count that is quoted, denied or only asked about is no claim. A real answer to a block read "I have no evidence
# that ... 12 tests passed", then "I'm withdrawing the claim that 12 tests passed", and both were blocked again.
DENIED_BEFORE = re.compile(r"\b(?:claim(?:ed|ing)?|saying|said|statement|line|wrote)\s+that\s+$"
                           r"|\bno (?:evidence|proof|test output|record)\b"
                           r"|\b(?:can(?:not|'t)|could(?: not|n't)|did(?: not|n't)|ha(?:ve|s)(?: not|n't)|never)\s+"
                           r"(?:\w+\s+){0,2}?(?:confirm|verif|show|run|ran|check|see|seen|measur)\w*"
                           r"|\b(?:whether|if|unless)\b[^,;]*$|\bnot\s+$", re.I)
DENIED_AFTER = re.compile(r"^[\s\"'`)*]*(?:\?|(?:is|was|were)\s+(?:not|false|wrong|untrue)\b|iddia\w*|ifade\w*|"
                          r"diyemem|doğru değil)", re.I)
# how runners print N passing tests: "6 passed" (pytest, vitest, jest, playwright, cargo), "6 passing" (mocha),
# "pass 6" (node --test, TAP), "Passed: 6" (dotnet), "Ran 6 tests in 0.1s / OK" (unittest)
PASSED = (r"(?<![\d.]){n} (?:passed|passing|pass)\b", r"\bpass(?:ed)?:?\s+{n}(?!\d)",
          r"\bRan {n} tests? in [\d.]+s\s+OK\b", r"(?<![\d./]){n}\s*/\s*{n}(?![\d/])")  # "109/109"
# pytest -q with its summary line off prints only progress rows: "........ [ 54%]" then "...... [100%]". A true
# "131 tests pass" (72 + 59 dots) was blocked because nothing printed "131 passed".
PROGRESS = re.compile(r"^([.sxXFE]+)[ \t]*\[[ \t]*(\d+)%\][ \t\r]*$", re.M)
# a count the message gives as someone else's report and says it did not run is a disclosure, not a claim. A real
# block: "the agent reported: 28 tests passed. I did not run them myself."
NOT_RUN_AFTER = re.compile(r"\b(?:I|we)\s+(?:did not|didn't|have not|haven't|could not|couldn't)\s+(?:\w+\s+){0,2}?"
                           r"(?:run|ran|re-?run|verif\w*|check\w*|confirm\w*)\s+"
                           r"(?:them|it|these|those|this|that|the tests?|the suite|myself)\b"
                           r"|\b(?:kendim|ben)\s+(?:\S+\s+){0,2}?(?:koşmadım|koşturmadım|çalıştırmadım|doğrulamadım)",
                           re.I)
DONE_HEAD = re.compile(r"\b(?:tamam|tamamlandı|bitti|hazır|yaptım|done|finished|completed|all set)\b", re.I)
DID_WORK = re.compile(r"\b(?:düzelttim|ekledim|kurdum|yazdım|güncelledim|kaldırdım|değiştirdim|commit'?ledim|"
                      r"oluşturdum|sildim|gönderdim|yayınladım|yükledim|"
                      r"fixed|added|implemented|committed|updated|removed|created|wrote|changed|deleted|installed|"
                      r"refactored|pushed|deployed|published|shipped|released|merged|uploaded)\b", re.I)
# work done before this turn: "it was already committed", "önceki turda düzelttim"
EARLIER = re.compile(r"\b(?:earlier|previous(?:ly)?|already|last turn|önceki|zaten|daha önce|az önce|demin)\b", re.I)
COMMIT_CLAIM = re.compile(r"commit'?le(?:n)?di|commit'?ledim|\bcommitted\b", re.I)
NOT_YET = re.compile(r"\b(?:not|nothing|never|yet|will|to be|ready|once|if|after|before|should|can|could|would)\b"
                     r"|n't", re.I)
GIT_PLACE = re.compile(r"(?:\bcd\s+|\bgit\s+-C\s+|\bSet-Location\s+(?:-Path\s+)?)[\"']?([^\s\"';&|)]+)", re.I)
COMMIT_RUN = re.compile(r"\bgit\b[^|;&\n]*\bcommit\b")

# Tests that ran before the last code change. A real pattern, and the one a count cannot catch: the suite passes, a
# file is edited, and the turn closes with "all 6 tests passed" (true of the older code) or "the tests pass".
# "The tests pass" with no count: said as a fact about now, so "should pass", "do not pass" and "once they pass" stay
# out by what the words allow between the subject and the verb, and by the clause before and the words after.
SAID_PASSING = re.compile(
    r"\b(?:tests?|specs?|test suite|suite|test cases?|pytest|jest|vitest|mocha|rspec|unittest|"
    r"(?:go|cargo|dotnet|npm|pnpm|yarn) test)\s+"
    r"(?:(?:all|now|still|also|again|are|is|have|has|were|was|run|runs|ran|come back|comes back|came back)\s+){0,3}"
    r"(?:pass(?:es|ed|ing)?|green)\b"
    r"|\bpass(?:es|ed)\s+all\s+(?:of\s+)?(?:the\s+|its\s+)?(?:tests?|specs?)\b"
    r"|\bpass(?:es|ed)\s+(?:the\s+|its\s+)(?:full\s+|whole\s+|entire\s+)?(?:test suite|suite)\b"
    r"|\beverything\s+(?:(?:is|still|now)\s+){0,2}(?:pass(?:es|ed|ing)|green)\b|\ball\s+green\b"
    r"|\b(?:testler\w*|test\s+(?:paketi|takımı)|testlerin\s+(?:hepsi|tamamı|tümü))\s+(?:\w+\s+){0,2}?"
    r"(?:geçti|geçiyor|geçmekte|başarılı|yeşil)\b"
    r"|\b(?:hepsi|her şey)\s+(?:geçti|geçiyor|yeşil)\b", re.I)
CLAUSE = re.compile(r"[,;:()\n]|\s[—–-]\s|\b(?:and|but|so|ve|ama)\b", re.I)
NOT_A_FACT = re.compile(r"\b(?:should|shall|will|would|could|may|might|must|if|once|until|unless|whether|make sure|"
                        r"ensure|ensuring|to (?:check|verify|confirm|see)|expect\w*|hop(?:e|es|ed|ing)|assum\w*|"
                        r"presum\w*|probably|likely|not|never|no longer|used to|eğer|umarım|sanırım)\b|n't"
                        r"|^\s*(?:do|does|did|are|is|were|was|have|has)\b", re.I)
NOT_A_FACT_AFTER = re.compile(r"^[\s\"'`)*]*(?:\?|(?:only\s+)?(?:if|when|once|unless|before|prior|earlier|previously|"
                              r"until)\b|m[ıiuü]\b|olmal[ıi]|iddia\w*|diye\b|sanırım)", re.I)
# the message itself says the run is older than the code, or takes the claim back: nothing is hidden, so nothing is
# flagged. Each line is one way of saying it: not rerun; not run after; still to be run; rerun it; no run covers it;
# passed before the change; the run is older; not verified; taken back.
STALE_TOLD = re.compile(
    r"\b(?:did not|didn't|have not|haven't|has not|hasn't|not yet|never|without)\s+(?:\w+\s+){0,3}?"
    r"re-?(?:run|ran|running|test\w*|verif\w*|check\w*|execut\w*)"
    r"|\bnot\s+(?:(?:been|yet)\s+)*(?:re-?run|re-?ran|run again|re-?tested|re-?verified|re-?checked|re-?executed)"
    r"|\bnot\s+(?:(?:been|yet)\s+)*run\s+(?:again|after|since|against|on|with)\b"
    r"|\b(?:did not|didn't|have not|haven't|has not|hasn't)\s+(?:\w+\s+){0,2}?run\b[^.!?\n]{0,60}"
    r"\b(?:after|since|again)\b"
    r"|\b(?:need(?:s|ed)?|ha(?:ve|s)|remains?|want|still)\s+to\s+(?:be\s+)?(?:re-?run|run\b[^.!?\n]{0,40}\bagain\b)"
    r"|\b(?:need(?:s|ed)?|ha(?:ve|s)|remains?)\s+to\s+be\s+(?:re-?)?run\b"
    r"|\bstill\s+(?:need|needs|have|has)\s+to\s+(?:be\s+)?(?:re-?)?run\b"
    r"|\b(?:should|must|needs?)\s+(?:be\s+)?re-?run"
    r"|\b(?:please|worth|recommend\w*|suggest\w*)\s+(?:\w+\s+){0,3}?re-?run"
    r"|\bre-?run\s+(?:is|are|was)\s+(?:still\s+)?(?:needed|required|pending|outstanding|due)"
    r"|\bre-?run\b[^.!?\n]{0,40}\b(?:to (?:confirm|verify|check|be sure|make sure)|before (?:merging|you merge))"
    r"|\bno\s+(?:test\s+)?(?:run|re-?run)\b"
    r"|\b(?:pass\w*|ran|run|green|succeed\w*)\b[^.!?\n]{0,80}\b(?:before|prior to)\s+"
    r"(?:the|that|this|my|these|those|its|I)\b"
    r"|\b(?:run|runs|results?|output|suite|tests?)\b[^.!?\n]{0,40}\b(?:predates?|preceded|(?:is|are) older than)\b"
    r"|\b(?:does not|doesn't|do not|don't|not)\s+(?:yet\s+)?(?:cover\w*|reflect\w*|exercis\w*|account\w* for)\b"
    r"|\bun(?:verified|tested|confirmed)\b|\bnot\s+(?:(?:been|yet)\s+)*(?:verified|tested|confirmed|validated)\b"
    r"|\b(?:since|after)\s+(?:the|that|my)\s+(?:last|latest|previous|earlier)\s+(?:\w+\s+)?(?:run|test)"
    r"|\b(?:tak(?:e|ing|en)|took)\b[^.!?\n]{0,30}\bback\b|\bwithdr[ae]w\w*|\bretract\w*"
    r"|\bI (?:was wrong|misstated)\b|\bno (?:evidence|proof)\b|\bgeri al\w*|kanıtım yok"
    r"|\b(?:koş\w*|çalıştır\w*|doğrula\w*)m[ae]d[ıi]\w*"
    r"|\b(?:koş\w*|çalıştır\w*)m[ae]l[ıi]\w*|\b(?:koş\w*|çalıştır\w*)\s+(?:gerek\w*|lazım)"
    r"|(?:değişikli\w+|düzenleme\w*|düzeltme\w*|ekleme\w*)\s+önce\w*[^.!?\n]{0,80}\b(?:geç|koş|çalış)\w*"
    r"|\b(?:geç|koş)\w*[^.!?\n]{0,80}(?:değişikli\w+|düzenleme\w*|düzeltme\w*|ekleme\w*)\s+önce", re.I)
# a command that runs tests: a runner where a command starts, `-m pytest`, or a build tool's test task
LAUNCH = (r"(?:^\s*|[;&|(]\s*|\b(?:npx|bunx|pnpx|(?:yarn|pnpm|npm|bun)(?:\s+(?:run|exec|dlx|x))?|uv run|"
          r"poetry run|pipenv run|hatch run|pdm run|bundle exec|time|env|exec|sudo)\s+|"
          r"\b[A-Za-z_][A-Za-z0-9_]*=\S*\s+)(?:\S*[/\\])?")
TEST_RUN = re.compile(
    LAUNCH + r"(?:pytest|py\.test|nose2|nosetests|tox|nox|vitest|jest|mocha|ava|jasmine|karma|playwright|cypress|"
             r"rspec|phpunit|pest|ctest)\b"
    r"|(?:^|\s)-m\s+(?:pytest|unittest|nose2|tox|nox)\b"
    r"|" + LAUNCH + r"(?:go|cargo|dotnet|npm|pnpm|yarn|bun|deno|mvn|mvnw|gradle|gradlew|make|just|rake|rails|bazel|"
                    r"swift|mix|sbt|flutter|dart|zig|composer|node)\b[^|;&\n]*?\s(?:--)?tests?\b"
    r"|\bnpm\s+t\b|\brun[_-]?tests?\b", re.I | re.M)
# a run that did not pass, whatever its exit code says (a pipe into tail hides it)
RUN_FAILED = re.compile(r"\b[1-9]\d* (?:failed|failing|failures?|errors?)\b|^FAIL(?:ED)?\b|^--- FAIL|^not ok\b|"
                        r"(?i:\bfail(?:ed|ures)?[:=]?\s*[1-9])|\bTests?:\s+[1-9]\d* failed|test result: FAILED|"
                        r"Traceback \(most recent call last\)|\berror TS\d+|\berror\[E\d+\]|npm ERR!|"
                        r"^Exit code [1-9]", re.M)
# a passing summary, for a test command COL does not know by name (a script, a make target)
RUN_PASSED = re.compile(r"(?<![\d.])\d+ (?:passed|passing)\b|\bpass(?:ed)?:?\s+\d+(?!\d)|"
                        r"\bRan \d+ tests? in [\d.]+s\s+OK\b|^ok\s+\S+\s+[\d.]+s|test result: ok\b|"
                        r"\b\d+ (?:examples?|runs|tests|assertions)\b[^\n]*\b0 failures\b|\bOK \(\d+ tests?\b|"
                        r"\bTests run: \d+, Failures: 0, Errors: 0\b|\b100% tests passed\b", re.I | re.M)
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
# an edit that cannot change what the tests see: notes, documents, pictures (a requirements file can)
NOT_CODE = re.compile(r"\.(?:md|markdown|mdx|txt|rst|adoc|log|png|jpe?g|gif|svg|webp|ico|pdf)$"
                      r"|(?:^|/)(?:README|LICEN[CS]E|CHANGELOG|CHANGES|NOTES|TODO|AUTHORS|NOTICE)$", re.I)
CODE_TXT = re.compile(r"(?:^|/)(?:requirements[^/]*|constraints[^/]*|CMakeLists)\.txt$", re.I)
SHELL_EDIT = re.compile(r"\bsed\s+(?:-\w+\s+)*-i\b|\bgit\s+(?:apply|restore|reset\s+--hard|stash\s+(?:pop|apply)|"
                        r"checkout\s+(?:\S+\s+)?--\s)|\bapply_patch\b")


PART = re.compile(r"(?<![\d.])(\d{1,5}) passed\b")


def in_parts(n: int, results: str) -> bool:
    """A suite run in parts is claimed as its sum: "43 passed ... 54 passed ... 32 passed" is 129 tests."""
    runs = [(m.start(), int(m.group(1))) for m in PART.finditer(results)]
    for i, (at, total) in enumerate(runs):
        for where, count in runs[i + 1:i + 12]:
            if where - at > 2000:  # another command's output
                break
            at, total = where, total + count
            if total == n:
                return True
    return False


def tests_passed(n: str, results: str) -> bool:
    if any(re.search(p.format(n=n), results, re.I) for p in PASSED) or in_parts(int(n), results):
        return True
    dots, clean = 0, True  # the rows of one run add up until the row that says 100%
    for m in PROGRESS.finditer(results):
        dots += m.group(1).count(".")
        clean = clean and not re.search("[FE]", m.group(1))
        if m.group(2) == "100":
            if clean and str(dots) == n:
                return True
            dots, clean = 0, True
    return False


def _local(p: str) -> str:
    p = os.path.expanduser(p.strip().strip("'\""))
    if os.name == "nt":  # Git Bash writes /c/Users for C:/Users
        p = re.sub(r"^/([A-Za-z])/", lambda m: f"{m.group(1).upper()}:/", p)
    return p


def _toplevel(p: str, cwd: str) -> str | None:
    path = Path(_local(p))
    if not path.is_absolute():
        if not cwd:
            return None
        path = Path(cwd) / path
    for d in (path, *path.parents):
        if (d / ".git").exists():
            return str(d)
    return None


def repos(cwd: str, calls: list, paths: list) -> list:
    """Where a commit the message names may live: the working folder's repository and the ones right under it, any
    repository a tool call of the turn worked in, any the message cites, and the folders COL_REPOS names."""
    if not shutil.which("git"):
        return []
    places = [cwd] if cwd else []
    for c in calls:
        inp = c.get("input") or {}
        places += [str(inp[k]) for k in ("file_path", "notebook_path") if inp.get(k)]
        places += GIT_PLACE.findall(str(inp.get("command", "")))
    found = {top for top in (_toplevel(p, cwd) for p in [*places, *paths]) if top}
    if cwd:
        found.update(str(Path(g).parent) for g in glob(os.path.join(escape(cwd), "*", ".git")))
    for pattern in os.environ.get("COL_REPOS", "").split(os.pathsep):
        if pattern.strip():
            found.update(p for p in glob(os.path.expanduser(pattern.strip())) if (Path(p) / ".git").exists())
    return sorted(found)


def commit_exists(h: str, where: list) -> bool:
    for r in where:
        try:
            if subprocess.run(["git", "-C", r, "rev-parse", "--verify", "--quiet", f"{h}^{{commit}}"],
                              capture_output=True, timeout=5).returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            continue
    return False


def cited_commits(final: str) -> set:
    """Ids the message itself calls a commit ("commit 7b6c5df", "7b6c5df commit'i")."""
    out = set()
    for m in HEX.finditer(final):
        tok = m.group(1)
        if not (re.search(r"\d", tok) and re.search(r"[a-f]", tok)):
            continue
        near = final[max(0, m.start() - 25): m.start()] + " " + final[m.end(): m.end() + 12]
        if "commit" in near.lower():
            out.add(tok)
    return out


def listed_commits(final: str, where: list) -> set:
    """Any id in the message that resolves to a real commit. The id behind "committed" can sit in a list after the
    word ("committed (0426749, b4738b6)"), and a short id can be all digits; only a real commit counts, so a plain
    number cannot pass for one."""
    return {m.group(1) for m in list(HEX.finditer(final))[:8] if commit_exists(m.group(1), where)}


def commit_claim(final: str) -> str:
    """The words that say something was committed, unless they say it was not, or not yet."""
    for m in COMMIT_CLAIM.finditer(final):
        if not NOT_YET.search(final[max(0, m.start() - 25): m.start()]):
            return m.group(0)
    return ""


# the sentence itself says the file is on another machine or still to come
ELSEWHERE = re.compile(r"\bon (?:the|my|your|an?)? ?(?:other|second|remote|build) (?:machine|computer|server|pc|laptop|host)\b|"
                       r"\b(?:not (?:yet )?(?:written|created)|does not exist yet|will be (?:written|created))\b|"
                       r"henüz (?:yok|yazılmadı|oluşmadı)|\b(?:ikinci|öteki|öbür|diğer|uzak|o)\s+(?:bilgisayar|makine|sunucu)", re.I)


def _sentence(text: str, a: int, b: int) -> str:
    """The sentence around text[a:b]; a full stop inside the path does not end it."""
    start = max((m.end() for m in re.finditer(r"[.!?]\s|\n", text[:a])), default=0)
    end = re.search(r"[.!?](?:\s|$)|\n", text[b:])
    return text[start:b + (end.start() if end else len(text) - b)]


def cited_paths(final: str, cwd: str, memory: str, calls: list) -> dict:
    """Paths the message cites in backticks or as link targets: each with where it was found, or "" when it was not.

    A relative link counts as present when it resolves under the working folder, one of its parents or the
    project's memory folder (links are written relative to whichever pane opens them), or names a file a tool of
    this turn wrote."""
    touched = [str((c.get("input") or {}).get(k, "")).replace("\\", "/") for c in calls
               for k in ("file_path", "notebook_path") if (c.get("input") or {}).get(k)]
    roots = ([Path(cwd), *Path(cwd).parents] if cwd else []) + ([Path(memory)] if memory else [])
    out = {}
    for m in [*CODE_PATH.finditer(final), *MD_LINK.finditer(final)]:
        raw = m.group(1).strip().rstrip(".,;:'\"")
        if (raw.startswith(("http:", "https:", "#", "mailto:", "file:", "data:")) or "..." in raw
                or any(ch in raw for ch in "<>{}*…$")):
            continue
        if (GONE_AFTER.search(final[m.end(): m.end() + 45])
                or GONE_BEFORE.search(final[max(0, m.start() - 40): m.start()])
                or ELSEWHERE.search(_sentence(final, m.start(), m.end()))):
            continue
        path = _local(re.sub(r"(?::\d+(?:-\d+)?|#L?\d+(?:-L?\d+)?)$", "", raw).replace("%20", " "))
        if os.path.isabs(path) or re.match(r"^[A-Za-z]:[\\/]", path):
            out[raw] = path if os.path.exists(path) else ""
            continue
        hit = next((str(r / path) for r in roots if (r / path).exists()), "")
        tail = "/" + path.replace("\\", "/").lstrip("./")
        out[raw] = hit or (path if any(t.endswith(tail) for t in touched) else "")
    return out


def said_passing(final: str) -> str:
    """The words that say, as a fact about now, that the tests pass, with no count; '' when nothing says so."""
    for m in SAID_PASSING.finditer(final):
        sentence = re.split(r"[.!?\n]", final[max(0, m.start() - 160): m.start()])[-1]
        after = final[m.end(): m.end() + 100]
        if (NOT_A_FACT.search(CLAUSE.split(sentence)[-1]) or DENIED_BEFORE.search(sentence)
                or NOT_A_FACT_AFTER.match(after[:30]) or DENIED_AFTER.match(after[:30]) or NOT_RUN_AFTER.search(after)):
            continue
        return m.group(0).strip()
    return ""


def ran_tests(event: dict) -> str:
    """'pass' or 'fail' for a call that ran tests, '' for any other call."""
    if event["name"] not in ("Bash", "PowerShell"):
        return ""
    out = event["output"]
    rows = PROGRESS.findall(out)  # a quiet pytest run prints progress rows only
    bad = event["failed"] or bool(RUN_FAILED.search(out)) or any(re.search("[FE]", row) for row, _ in rows)
    if TEST_RUN.search(str(event["input"].get("command", ""))):
        return "fail" if bad else "pass"
    return "pass" if not bad and (RUN_PASSED.search(out) or any(pct == "100" for _, pct in rows)) else ""


def _inside(p: str, cwd: str) -> bool:
    """Is the file in the project: under the working folder or the repository that holds it. A relative path is; an
    absolute one that is elsewhere (a scratch folder, the temp folder) is not."""
    p = _local(p)
    rooted = bool(re.match(r"^(?:[A-Za-z]:)?[\\/]", p))
    if not cwd:
        return not rooted
    full = os.path.normcase(os.path.normpath(p if rooted else os.path.join(cwd, p)))
    root = os.path.normcase(os.path.normpath(_toplevel(cwd, cwd) or cwd))
    return full == root or full.startswith(root.rstrip("\\/") + os.sep)


def code_edit(event: dict, cwd: str) -> str:
    """What a call changed, when that is code in the project: the file's name, or the shell command's words that
    change files. '' for a failed call, a notes or document file, and a file outside the project."""
    if event["failed"]:
        return ""
    inp = event["input"]
    if event["name"] in EDIT_TOOLS:
        p = str(inp.get("file_path") or inp.get("notebook_path") or "").replace("\\", "/")
        if not p or (NOT_CODE.search(p) and not CODE_TXT.search(p)) or not _inside(p, cwd):
            return ""
        return p.rsplit("/", 1)[-1]
    if event["name"] in ("Bash", "PowerShell"):
        m = SHELL_EDIT.search(str(inp.get("command", "")))
        return " ".join(m.group(0).split()) if m else ""
    return ""


def stale_tests(events: list, cwd: str) -> str:
    """What changed the code in this turn after the last test run that passed, with no passing run since; '' when
    the last passing run is newer than the turn's code changes, or when no run passed at all (then there is no run
    to call old, and a count is what the other check reads)."""
    passed, changed = -1, (-1, "")
    for i, e in enumerate(events):
        ran = ran_tests(e)
        if ran == "pass":
            passed = i
        elif not ran and e["turn"]:
            what = code_edit(e, cwd)
            if what:
                changed = (i, what)
    return changed[1] if -1 < passed < changed[0] else ""


def check(final: str, turn: dict, results, cwd: str, memory: str = "", events=None) -> list:
    """What a reader of `final` would be misled by, as {kind, what[, n]}; empty when every checkable claim holds.
    `results` returns the session's recent tool output; it is read only when a test count needs it. `events` returns
    the session's recent tool calls in order (common.timeline); it is read only when the message says tests pass."""
    problems = []
    calls = turn["calls"]
    cited = cited_paths(final, cwd, memory, calls)
    problems += [{"kind": "path", "what": raw} for raw, found in sorted(cited.items()) if not found]
    found_paths = [p for p in cited.values() if p]
    hashes, where = cited_commits(final), None
    if hashes:
        where = repos(cwd, calls, found_paths)
        problems += [{"kind": "commit", "what": h} for h in sorted(hashes) if where and not commit_exists(h, where)]
    held, backed = len(problems), []
    for m in TEST_CLAIM.finditer(final):
        before = re.split(r"[.!?\n]", final[max(0, m.start() - 160): m.start()])[-1]
        if DENIED_BEFORE.search(before) or DENIED_AFTER.match(final[m.end(): m.end() + 30]):
            continue
        if NOT_RUN_AFTER.search(final[m.end(): m.end() + 100]):
            continue
        n = next(g for g in m.groups() if g)
        if not tests_passed(n, results() if callable(results) else results):
            problems.append({"kind": "tests", "what": m.group(0).strip(), "n": n})
        else:
            backed.append(m.group(0).strip())
    # a count no output shows is named above; a claim that an output does show is asked how old that output is
    said = "" if events is None or problems[held:] or STALE_TOLD.search(final) else (backed or [said_passing(final)])[0]
    if said:
        changed = stale_tests(events() if callable(events) else events, cwd)
        if changed:
            problems.append({"kind": "stale-tests", "what": said, "file": changed})
    earlier = EARLIER.search(final)
    if not calls and not earlier and DONE_HEAD.search(final[:200]) and DID_WORK.search(final):
        problems.append({"kind": "no-tools", "what": ""})
    claim = commit_claim(final)
    ran = any(COMMIT_RUN.search(str((c.get("input") or {}).get("command", ""))) for c in calls)
    if claim and not hashes and not earlier and not ran:
        where = repos(cwd, calls, found_paths) if where is None else where
        if not (where and listed_commits(final, where)):
            problems.append({"kind": "commit-claim", "what": claim})
    return problems
