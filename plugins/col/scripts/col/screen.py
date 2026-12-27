"""Has the screen been looked at since the interface last changed? Zero model tokens.

"Done, I fixed the menu" over a page nobody rendered is a claim with nothing behind it. A model closes that way when the
last thing it did was an edit, and the tests rarely tell: they do not see a label running over a button.

The disk decides, not the tool that wrote: in the author's setup nearly every change to a page came from a script in the
shell, and a check that waited for Edit and Write saw almost none of them. A file counts when a call made since the last
picture can have written it (an edit, `sed -i`, a script that names it or its folder, a subagent) and its modification
time is later than that picture. So what git moved, a formatter or a commit hook rewrote, or the user saved in an editor
is not taken for the turn's work. Names and times are read, and of a file about to be reported its text.

Left out: the target of a copy (the page it came from is read for itself), files git ignores, build folders, tests, stories, scripts that run in Node
or drive a browser. A plain .js or .ts counts only when it draws. What the message says of it is read in handover.py.
"""
from __future__ import annotations

import json
import os
import posixpath
import re
import subprocess
import tempfile
import time
from datetime import datetime
from itertools import islice
from pathlib import Path

MARKUP = (r"tsx|jsx|vue|svelte|astro|mdx|css|scss|sass|less|styl|html?|ejs|hbs|njk|liquid|pug|erb|j2|twig|php")
SCRIPT = "js|mjs|cjs|ts"
PAGE = re.compile(r"\.(?:" + MARKUP + "|" + SCRIPT + r")$", re.I)
PICTURE = re.compile(r"\.(?:png|jpe?g|webp|gif)$", re.I)
CODE = re.compile(r"\.(?:py|[cm]js|sh|ps1|rb|pl)$", re.I)
PATCH = re.compile(r"\.(?:patch|diff)$", re.I)
SHELLS = ("Bash", "PowerShell")
EDITORS = ("Edit", "Write", "MultiEdit")
AGENTS = ("Agent", "Task", "Workflow", "SendMessage")
MCP_SHELL = re.compile(r"^mcp__.*(?:run_in_terminal|__(?:bash|shell|exec\w*|run_command))$", re.I)
MCP_WRITES = re.compile(r"^mcp__.*(?:write|edit|replace|create|insert|patch)", re.I)

# A shell command is read step by step. A step can have written a page when it edits in place, copies, applies a patch,
# sends its output to one, or runs a script; a test run, a build, a linter, a formatter and git cannot, whatever they name.
TOKEN = re.compile(r"&&|\|\||[;|\n]|&(?!\d|>)|[^@'\"&|;\n]+|.", re.S)
CLOSES = {"'": re.compile(r"'[^']*'"), '"': re.compile(r"\"(?:\\.|[^\"\\])*\"", re.S),
          "@": re.compile(r"@(['\"])[ \t]*\r?\n.*?\n\1@", re.S)}  # the last is PowerShell's text over several lines
RUNS = r"(?:python[\d.]*|py|node|deno|bun|tsx|ts-node|ruby|perl|php|bash|sh|zsh|pwsh|powershell)(?:\.exe)?"
PROGRAM = re.compile(r"[\"'](?:[^\"']*[\\/])?(" + RUNS + r")[\"']$", re.I)  # "C:/Program Files/Python312/python.exe"
HEREDOC = re.compile(r"(?<!<)<<-?[ \t]*['\"]?(\w+)")
PUTS = re.compile(r"open\([^)\n]*['\"][wax]|write_text|\.write\(|writeFile|copyFile|shutil\.|\bsed\b[^\n]*\s-i|Set-Content|Out-File|"
                  r"(?<![=-])>\s*[\"']?[^\s&>|]+\.\w", re.I)
# a script that is named for reading, checking, serving or building writes no page of its own
CHORE = (r"(?:^|[\\/_.-])(?:build|bundle|check|ci|compile|deploy|dev|e2e|export|format|lint|pack|preview|publish|release|serve|server|start|"
         r"stop|test|tests|validate|verify|watch|node_modules|prettier|eslint|stylelint|biome)(?=[\\/_.-])")
WRITES = re.compile(
    r"\b(?:g?sed|perl|ruby)\b[^|;&\n]{0,200}?\s-[A-Za-z]*i"
    r"|\b(?:tee|cp|mv|rsync|Copy-Item|Move-Item|Set-Content|Add-Content|Out-File)\s|WriteAll(?:Text|Lines)"
    r"|\bgit\b[^|;&\n]{0,200}?\s(?:apply|am)\s|(?:^|\s)patch\s"
    r"|(?:^|[\s/])(?:jscodeshift|[\w@.-]{0,60}codemod[\w@.-]{0,60}|ast-grep|comby|plop|hygen|shadcn[\w@.-]{0,20}|ng (?:g|generate))\s"
    r"|\b[gm]?awk\b[^|;&\n]{0,80}?\s-i\s+inplace\b"
    r"|(?:^|[\s/\\])(?:deno run|bun run|" + RUNS + r")\s+(?!-m\b|--?version\b|-V\b|-v\b|--check\b|--test\b|test\b|install\b|add\b|"
    r"i\b|x\b)\S"
    # $PY patch.py menu.css; ./patch.sh menu.css; codex exec "fix menu.css"
    r"|^\s*(?:&\s*)?\$\{?(?:PY\w*|PYTHON\w*|NODE|BUN|DENO|RUBY|PERL|PHP)\}?\s+(?!-m\b)[^\s=|]"
    r"|^\s*(?:&\s*)?(?:\.{1,2}[\\/]|~/|/|[A-Za-z]:[\\/])(?!\S*" + CHORE + r")[^\s'\"]{1,200}\.(?:sh|py|[cm]?js|ts|ps1|bat|cmd)\b"
    r"|\buv\s+run\s+(?:python[\d.]*\s+(?!-m\b)\S|\S+\.py\b)|\bcodex\s+(?:exec|e)\b", re.I)
SENDS = re.compile(r"(?<![0-9&=-])>{1,2}\s*(['\"]?)([^\s'\"&|;<>]+|(?<=['\"])[^'\"\n]+)")
# cp a.css b/a.css
COPY = re.compile(r"\s*(?:do\s+|then\s+)?(?:cp|rsync|Copy-Item|copy|install)[ \t]+(?=\S)", re.I)
ARGUMENT = re.compile(r"(?:'[^'\n]*'|\"[^\"\n]*\"|[^\s'\"<>#])+|\S")
LOOP = re.compile(r"\bfor\s+(\w+)\s+in\s+([^;\n]{1,2000})")
PATCHES = re.compile(r"\bgit\b[^|;&\n]{0,200}?\s(?:apply|am)\s|(?:^|\s)patch\s")
SCRIPTED = re.compile(r">[ \t]*[\"']?(?:[^\s\"'<>|;&]*[\\/])?([\w.-]{1,80}\.(?:py|[cm]?js|ts|sh|ps1|rb|pl))[\"']?")
LOADS = re.compile(r"\s*(?:npm|npx|pnpm|yarn|bunx|pnpx|uvx?)\s+(?!\S*(?:codemod|jscodeshift|shadcn|plop|hygen|tsx|ts-node)|"
                   r"run\s+(?:python|\S+\.py\b))", re.I)
# what may stand before the program of a step
BEFORE = re.compile(r"(?:^|\|)\s*(?:&\s*|(?:do|then|time|nohup|env)\s+|timeout\s+\S+\s+|nice\s+(?:-n\s*\d+\s+)?|\w+=\S*\s+)*$")
GOES = re.compile(r"(?:\b(?:cd|pushd|Set-Location)|\s-C|\s-d)\s+(?:'([^'\n]{1,240})'|\"([^\"\n]{1,240})\"|"
                  r"([^\s'\"<>|;&]{1,240}))", re.I)
SETS = re.compile(r"(?:^|[;&\s(])\$?([A-Za-z_]\w{0,40})[ \t]?=[ \t]?(?:'([^'\n]{1,240})'|\"([^\"\n]{1,240})\"|"
                  r"([^\s'\";&()]{1,240}))", re.M)
# a space or a bracket that belongs to a name: My\\ Pages/a.html, app/\\(shop\\)/page.tsx, app/(shop)/page.tsx
HIDE = {" ": "\ue000", "(": "\ue001", ")": "\ue002", "&": "\ue003", "'": "\ue004"}
SHOW = {ord(v): k for k, v in HIDE.items()}
SPLIT = re.compile(r"[\s'\"`<>|;&(),=?]+")
QUOTED = re.compile(r"(['\"`])([^'\"`\n<>|?]{1,240})\1")

# a script that does not run in the page: Node's, a server's, or one that drives a browser. A game of one file that is
# tested in Node too holds its require("fs") behind a guard, so that one counts only at the start of a line.
NOT_IN_PAGE = re.compile(r"\A#!|\b(?:page|frame|browser|context|tab)\.evaluate\(|remote-debugging|"
                         r"^(?:const|let|var)\b[^\n]*(?:\brequire\(\s*['\"](?:fs|path|os)(?:/promises)?['\"]|\bprocess\.argv\b)|"
                         r"\bfrom\s*['\"](?:fs|path|os)(?:/promises)?['\"]|(?:\bfrom\s*|\brequire\(\s*|\bimport\(?\s*)"
                         r"['\"](?:(?:[^'\"\n]*/)?(?:@?playwright|puppeteer)|node:\w+|child_process|electron|jsdom|@?xmldom|@xmldom|cheerio|"
                         r"node-html-parser|gulp|canvas|linkedom|exceljs|pdfkit|express|fastify|koa|hono|@nestjs|@opentelemetry|"
                         r"next/server|next/og|satori|vitest|jest|@testing-library|eslint)(?:[/'\"-])", re.I | re.M)
# what a script does to a page: it writes text, attributes, styles or elements, or it paints
DRAWS = re.compile(r"getContext\(\s*['\"]|(?:inner|outer)HTML\s*\+?=|insertAdjacentHTML\(|\b(?:document|React)\.createElement|"
                   r"classList\.|className\s*\+?=|showModal\(|\bnew Chart\(|\.style\.\w+\s*(?:\+?=(?!=)|\()|\.style\[|Object\.assign\(\s*[\w.]+\.style\s*,|"
                   r"(?:querySelector(?:All)?|getElementById)\([^)\n]{0,120}\)[!?]?\.(?:\w+\s*\+?=(?!=)|append|prepend|before|after|remove|"
                   r"replace|toggleAttribute|animate)|replaceChildren\(|innerText\s*\+?=|\.hidden\s*=(?!=)|beginPath\(|fillRect|fillText|"
                   r"drawImage|appendChild\(|textContent\s*\+?=|\.setAttribute\(|"
                   r"\bthis\.add\.\w+\(|@Component\(|\bstyled[.(]|\b(?:html|css|svg)`|\bnew (?:THREE|PIXI|Phaser)\.|\$\(['\"]|"
                   r"\bfrom\s*['\"](?:three|pixi\.js|phaser|chart\.js|echarts|gsap|leaflet|p5|konva|d3|lit|styled-components|@emotion|"
                   r"@vanilla-extract)[/'\"-]")
TAGS = re.compile(r"</\w|/>|<>|<(?:h[1-6]|p|div|span|img|ul|li|a|b|body|html|section|main|form|table|button)\b")
# what an edit can change without changing the page: comments, console output
UNSEEN = re.compile(r"\{?/\*.*?\*/\}?|<!--.*?-->|(?<!:)//[^\n]*|\bconsole\.\w+\([^\n]*\);?", re.S)
LOOKS = re.compile(r"(?:^|/)(?:tailwind\.config|theme|design-tokens)\.\w+$|\.(?:styles?|css|component)\.(?:js|ts|mjs)$", re.I)
TESTS = re.compile(r"(?:^|/)(?:tests?|specs?|__\w+__|e2e|cypress|playwright|fixtures|testdata|testing|mocks?|node_modules|"
                   r"bower_components|site-packages|\.(?!vitepress|vuepress)[\w-]+)/"
                   r"|(?:^|/)(?:tests?|spec|setupTests)(?:[-_.][\w.-]*)?\.\w+$"
                   r"|[-_.](?:test|spec|test-d|stories|min)\.\w+$|[-_.](?:story|setup)\.(?:[cm]?[jt]sx?|mdx|vue|svelte)$|\.d\.[cm]?ts$|(?<!tailwind)[-_.]config\.\w+$", re.I)
BUILT = re.compile(r"(?:^|/)(?:dist|build|out|target|coverage|htmlcov|_site|vendor|third_party|playwright-report|"
                   r"storybook-static)/", re.I)
SOURCES = re.compile(r"(?:^|/)(?:src|app|pages|components|routes|views)/", re.I)

CALLS = 600       # the newest calls of a turn whose text is read; a turn can hold thousands
TEXT = 200000     # characters read of one call
FOLDER = 3000     # entries read below one folder that a command names
FOLDERS = 20000   # and below all of them in one stop
REPORT = 40       # files looked into once their times say they may be reported
SECONDS = 5       # after which the disk is left alone and what was found so far counts; Claude Code gives the hook 30
TAIL = 6 << 20    # bytes read of one subagent's record
RECORDS = 48 << 20  # and of all of them


def epoch(at: str) -> float:
    try:
        return datetime.fromisoformat(str(at).replace("Z", "+00:00")).timestamp()
    except (ValueError, OSError, OverflowError):
        return 0.0


def _files(call: dict) -> list:
    """The files a call shows: the one it reads, those it sends to the user."""
    inp = _input(call)
    held = [inp.get("file_path")] if call.get("name") == "Read" else inp.get("files")
    return [str(f) for f in held if f] if isinstance(held, list) else []


def _input(call: dict) -> dict:
    return call["input"] if isinstance(call.get("input"), dict) else {}


def looked(call: dict) -> bool:
    """A call that put a picture of the page in front of the model or the user: a result with an image in it, a
    screenshot, a picture sent to the user. Not one that failed, and not a design out of Figma."""
    name, inp = str(call.get("name", "")).lower(), _input(call)
    if "figma" in name:
        return False
    if call.get("image"):  # also of a batch whose later step failed
        return True
    if call.get("failed"):
        return False
    if "screenshot" in name:
        return True
    if name == "senduserfile":
        return any(PICTURE.search(f) for f in _files(call))
    return name.endswith(("computer", "browser_batch")) and bool(re.search(r'"(?:screenshot|zoom)"', json.dumps(inp)))


def last_look(turn: dict) -> float:
    """When a picture was last there in this turn; 0 when there was none."""
    return max((_taken(c) for c in turn["calls"] if looked(c)), default=0.0)


def _taken(call: dict) -> float:
    """When the picture of a call was taken. One read from a file or sent to the user shows the page as it was when the
    file was written, which can be before the last change."""
    at, times = epoch(call.get("done") or call.get("at", "")), []
    for f in _files(call) if call.get("name") in ("Read", "SendUserFile") else []:
        p = os.path.join(str(call.get("cwd") or ""), _here(f))
        if PICTURE.search(f) and not _remote(p):
            try:
                times.append(os.path.getmtime(p))
            except (OSError, ValueError):
                pass
    return min(at, max(times)) if times else at


def _here(p: str) -> str:
    """A path as this system knows it: ~ is the home folder, and Git Bash writes C:/x as /c/x and the temporary folder
    as /tmp."""
    p = os.path.expanduser(p.strip())
    if os.name == "nt":
        p = re.sub(r"^/([A-Za-z])/", lambda m: m.group(1).upper() + ":/", p.replace("\\\\", "\\"))
        if p.startswith("/tmp/"):
            p = os.path.join(tempfile.gettempdir(), p[5:])
    return p


def _remote(p: str) -> bool:
    """//host/x, /net/host/x: asking for it opens a connection to a host that some text named, and waits long for one
    that is gone."""
    p = p.replace("\\", "/")
    return p.startswith("//") or bool(re.match(r"/+(?:net|network|misc)(?:/|$)", posixpath.normpath(p), re.I))


class Disk:
    """What the disk says, asked once a stop."""

    def __init__(self):
        self.files, self.folders, self.walks, self.lists, self.scripts = {}, {}, {}, {}, {}
        self.until, self.left = time.monotonic() + SECONDS, FOLDERS

    def file(self, p: str):
        """(full path, modification time), or None when it is no file here."""
        if p not in self.files:
            if time.monotonic() > self.until:
                return None
            try:
                self.files[p] = (os.path.realpath(p), os.path.getmtime(p)) if not _remote(p) and os.path.isfile(p) else None
            except (OSError, ValueError):
                self.files[p] = None
        return self.files[p]

    def folder(self, p: str) -> bool:
        if p not in self.folders:
            try:
                self.folders[p] = not _remote(p) and os.path.isdir(p)
            except (OSError, ValueError):
                self.folders[p] = False
        return self.folders[p]

    def script(self, p: str) -> set:
        """The pages that a script on the disk names, when it can write one."""
        if p not in self.scripts:
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    body = f.read(TEXT // 4)
            except OSError:
                body = ""
            self.scripts[p] = _names(body)[0] if PUTS.search(body) else set()
        return self.scripts[p]

    def below(self, root: str, name: str) -> str:
        """The folder of that name below root, or ''. Most words of a command name none: the first part is looked up in
        the root's listing, read once."""
        if root not in self.lists:
            try:
                with os.scandir(root) as it:
                    self.lists[root] = {os.path.normcase(e.name) for e in it if e.is_dir()}
            except (OSError, ValueError):
                self.lists[root] = set()
        parts = [x for x in re.split(r"[\\/]+", name) if x not in ("", ".")]
        if not parts or ".." in parts or os.path.normcase(parts[0]) not in self.lists[root]:
            return ""
        full = os.path.join(root, *parts)
        return full if self.folder(full) else ""

    def pages(self, folder: str) -> list:
        """The interface files below a folder, as (full path, modification time)."""
        if folder not in self.walks:
            out, todo, seen = [], [folder], 0
            while todo and seen < FOLDER and self.left > 0 and time.monotonic() < self.until:
                try:
                    with os.scandir(todo.pop()) as it:
                        here = list(islice(it, FOLDER - seen))
                except (OSError, ValueError):
                    continue
                seen, self.left = seen + len(here) + 1, self.left - len(here) - 1
                for e in here:
                    if e.is_dir(follow_symlinks=False):
                        if not TESTS.search(e.name + "/") and not BUILT.search(e.name + "/"):
                            todo.append(e.path)
                    elif PAGE.search(e.name):
                        out.append(self.file(e.path))
            self.walks[folder] = [x for x in out if x]
        return self.walks[folder]


def _typed(command: str) -> str:
    """The command without the texts typed into it (<<EOF ... EOF)."""
    out, end = [], ""
    for line in command.split("\n"):
        if end:
            end = "" if line.strip() == end else end
            continue
        out.append(line)
        m = HEREDOC.search(line)
        end = m.group(1) if m else ""
    return "\n".join(out)


def _tokens(command: str):
    """(is it a quoted text, the token). A quote that nothing closes is a letter like any other, and so is every later one
    of its kind: looking for the end again from each of them held the hook 31 s on 40 KB."""
    at, open_ = 0, set()
    while at < len(command):
        q = command[at]
        m = CLOSES[q].match(command, at) if q in CLOSES and q not in open_ else None
        if q in CLOSES and not m and (q != "@" or command[at + 1:at + 2] in ("'", '"')):
            open_.add(q)
        quoted, m = bool(m), m or TOKEN.match(command, at)
        yield quoted, m.group(0)
        at = m.end()


def _steps(command: str) -> list:
    """The steps of a shell command, a pipeline being one; a separator inside quotes does not end a step."""
    out = [[]]
    for quoted, t in _tokens(command):
        if not quoted and t in ("&&", "||", ";", "\n", "&"):
            out.append([])
        else:
            out[-1].append(t)
    return ["".join(x) for x in out]


def _writes(step: str) -> bool:
    bare = ""
    for quoted, t in _tokens(step):
        bare += _bare(t, bool(BEFORE.search(bare[-200:]))) if quoted else t
    parts = bare.split("|")
    return any(WRITES.search(x) and not LOADS.match(x) for x in parts) or any(
        PAGE.search(m.group(2)) or re.search(r"\$\{?\w+\}?$", m.group(2)) for m in SENDS.finditer(step))


def _bare(text: str, first: bool) -> str:
    """A quoted text as the reading of a step needs it: nothing of it, but the program that a step starts with, by its
    name or by a variable."""
    m = PROGRAM.match(text) if first else None
    return m.group(1) if m else text[1:-1] if first and re.fullmatch(r"\"\$\{?\w+\}?\"", text) else "''"


def _uncopied(command: str, stale) -> str:
    """The command without the targets of its copies: the bytes are those of what they came from, which is judged for
    itself, so a build or a shown page put where it is served or handed over is no new work. `stale(source, target)`
    says when that holds."""
    parts = re.split(r"([;&|(\n])", command)
    for n, part in enumerate(parts):
        m = COPY.match(part)
        if not m:
            continue
        words = []
        for w in ARGUMENT.finditer(part, m.end()):
            if w.group(0) in "<>#":  # what follows is no argument; neither is the 2 of 2>
                words = words[:-1] if words and re.fullmatch(r"\d", words[-1].group(0)) and words[-1].end() == w.start() else words
                break
            if not w.group(0).startswith("-"):
                words.append(w)
        if len(words) > 1 and stale(*(w.group(0).replace("'", "").replace('"', "") for w in words[-2:])):
            parts[n] = part[:words[-1].start()] + part[words[-1].end():]
    return "".join(parts)


def written_part(command: str) -> str:
    """The steps of a command that can have written a page, as text; all of it when a script is typed into it."""
    command = command[:TEXT]
    if "<<" in command:
        return command if any(_writes(x) for x in _steps(_typed(command))) else ""
    steps = _steps(command)
    writers = [x for x in steps if _writes(x)]
    if any("$" in x for x in writers):  # for f in src/*.css; do sed -i ... $f; done
        writers += [x for x in steps if re.search(r"^\s*for(?:each)?\b|\|\s*while\b", x, re.I)]
    if any(PATCHES.search(x) for x in writers):  # a patch may be gone by now; the next steps often name its files
        return command
    return "\n".join(writers)


def _hide(text: str) -> str:
    """Spaces and brackets that belong to a name, put out of the way of the splitting."""
    return re.sub(r"\\([ ()&'])|(?<=/)\((\w+)\)(?=/)",
                  lambda m: HIDE.get(m.group(1)) or f"\ue001{m.group(2)}\ue002", text)


def _names(text: str) -> tuple:
    """(interface files, folders, patches, folders of a pattern) that a text names. Linear in its length: a page with a picture written into
    it is one word of a hundred thousand letters."""
    text = _hide(text)
    words = {m.group(2).strip() for m in QUOTED.finditer(text)} | {w.strip("[]{}") for w in SPLIT.split(text) if len(w) <= 240}
    files, folders, patches, globs = set(), set(), set(), set()
    for w in (w.translate(SHOW).rstrip(".,:") for w in words):
        joined = re.split(r"[*$]|\{", w, maxsplit=1)[0]
        if joined != w:  # src/**/*.css, src/$f.js, src/{a,b}.css
            globs.add(joined.replace("\\", "/").rpartition("/")[0] or ".")
        elif PAGE.search(w):
            files.add(w)
        elif PATCH.search(w):
            patches.add(w)
        elif w and ("/" in w or "\\" in w or re.fullmatch(r"\w[\w.-]{1,40}", w)):
            folders.add(w)
    return files, folders | globs, patches, globs


def _scripts(calls: list) -> dict:
    """Scripts written in the turn, by an edit tool or typed into the shell: name to text. What `node fix.mjs` changes is
    named in fix.mjs."""
    out = {}
    for c in calls:
        inp = _input(c)
        if c.get("name") == "Write" and isinstance(inp.get("content"), str):
            out[re.split(r"[\\/]", str(inp.get("file_path", "")))[-1]] = inp["content"][:TEXT]
        elif c.get("name") in SHELLS and "<<" in str(inp.get("command", "")):  # cat > fix.py <<'E'
            command = str(inp["command"])[:TEXT]
            out.update((m.group(1), command) for m in SCRIPTED.finditer(command))
    return out


def _stale(source: str, target: str, roots: list, disk: Disk, look: float, end: float, made: set) -> bool:
    """Is what was copied judged by its source? Not when the source is gone (a temporary file), is a draft in the
    temporary folder written since the look, or a folder that no build made, nor when the target was changed once more
    after the copy."""
    def at(p):
        return [_here(p)] if os.path.isabs(_here(p)) else [os.path.join(d, p) for d in roots]
    to = next(filter(None, map(disk.file, at(target))), None)
    if to and to[1] > end > 2:
        return False
    base = re.split(r"[*$]|\{", source, maxsplit=1)[0]
    if not base and source.startswith("$"):  # T=$(mktemp); make > $T; cp $T index.html
        return False
    if base != source:
        source = base.replace("\\", "/").rpartition("/")[0] or "."
    for p in at(source):
        found = disk.file(p)
        if found:
            return bool(PAGE.search(p)) and not (found[1] > look and (_loose(found[0]) or found[0] in made))
        if disk.folder(p):  # of a folder only a build is known to be nothing new
            return bool(BUILT.search(os.path.abspath(p).replace("\\", "/")[-240:] + "/"))
    return False


def named(call: dict, cwd: str, disk: Disk, scripts: dict | None = None, walk: bool = True, look: float = 0.0,
          made: set = frozenset()) -> dict:
    """Interface files on this disk that a call can have written: full path to modification time. `walk` looks into the
    folders it names too."""
    name, inp = str(call.get("name") or ""), _input(call)
    if name in EDITORS or MCP_WRITES.search(name):
        paths = [str(inp[k]) for k in ("file_path", "path", "filePath", "relative_path", "file") if inp.get(k)]
        return dict(filter(None, (disk.file(os.path.join(cwd, _here(p))) for p in paths if PAGE.search(p))))
    values = {"HOME": os.path.expanduser("~"), "PWD": cwd}
    fill = lambda t: re.sub(r"\$\{?(\w{1,40})\}?", lambda m: values.get(m.group(1)) or m.group(0), t)  # noqa: E731
    start, end = epoch(call.get("at", "")) - 2, epoch(call.get("done", "")) + 2
    shell = name in SHELLS or bool(MCP_SHELL.search(name))
    if shell:
        command = re.sub(r"\$\(pwd\)|`pwd`", lambda m: cwd, str(inp.get("command", "")))[:TEXT]
        command = re.sub(r"[\\`]\r?\n[ \t]*", " ", command) if "<<" not in command else command
        values.update(_set(command))
        near = _entered(fill(command), cwd, disk)
        loops = {m.group(1): [w for w in m.group(2).split() if PAGE.search(w)] for m in LOOP.finditer(command)}

        def stale(source: str, target: str) -> bool:
            for var, words in loops.items():  # for f in a.css b.css; do cp src/$f site/$f; done
                if words and re.search(r"\$\{?" + var + r"\b", source):
                    each = [[re.sub(r"\$\{?" + var + r"\b\}?", lambda m: w, x) for x in (source, target)] for w in words[:40]]
                    return all(_stale(fill(a), fill(b), near, disk, look, end, made) for a, b in each)
            return _stale(fill(source), fill(target), near, disk, look, end, made)
        text = written_part(fill(_uncopied(command, stale)))
        if not text:
            return {}
        text += "".join("\n" + t for n, t in (scripts or {}).items() if n and n in command)
    elif name in AGENTS:
        if inp.get("subagent_type") in ("Explore", "Plan"):  # they have no tool that writes
            return {}
        command = text = "\n".join(str(v) for v in inp.values() if isinstance(v, str))[:TEXT]
        values.update(_set(command))
        near = _entered(fill(command), cwd, disk)
    else:
        return {}
    text, roots = fill(text)[:TEXT], list(near)
    files, folders, patches, globs = _names(text)
    files |= _on_disk(text, near, disk, scripts or {}) if shell else set()
    for f in sorted(folders)[:200]:
        if os.path.isabs(_here(f)) and len(roots) < 40:
            roots.append(_here(f))
    roots = [d for d in dict.fromkeys(roots) if disk.folder(d)][:16]
    for p in sorted(patches)[:4]:
        files |= _patched(p, roots, disk)
    found = [disk.file(p) for f in sorted(files)[:300]
             for p in ([_here(f)] if os.path.isabs(_here(f)) else [os.path.join(d, f) for d in roots])]
    if walk and end > start > 0 and shell:  # a folder it names: the pages in it that changed while the command ran
        below = [disk.below(d, f) for f in sorted(folders)[:400] if not os.path.isabs(_here(f)) for d in roots]
        below += [_here(f) for f in sorted(globs) if os.path.isabs(_here(f)) and ".." not in f and disk.folder(_here(f))]
        for d in [d for d in dict.fromkeys(below) if d][:8]:
            found += [x for x in disk.pages(d) if start <= x[1] <= end]
    return dict(filter(None, found))


def _on_disk(text: str, roots: list, disk: Disk, known: dict) -> set:
    """The pages named in the scripts that a command names and that are older than the turn: `python fix.py`. Not of one
    that writes no file, or that builds, serves or checks; and never its words as folders."""
    out = set()
    names = [w for w in dict.fromkeys(SPLIT.split(text[:4000])) if CODE.search(w) and re.split(r"[\\/]", w)[-1] not in known
             and not re.search(CHORE, w, re.I)]
    for w in names[:4]:
        for p in [_here(w)] if os.path.isabs(_here(w)) else [os.path.join(d, w) for d in roots]:
            if disk.file(p):
                out |= disk.script(p)
                break
    return out


def _set(command: str) -> dict:
    values = {m.group(1): m.group(2) or m.group(3) or m.group(4) for m in SETS.finditer(command)}
    return {k: v for k, v in values.items() if v not in ("@", "$")}  # the start of @'...'@ and of $(...)


def _entered(command: str, cwd: str, disk: Disk) -> list:
    """The folders a relative name of the command can start from: the call's own, and those it goes into."""
    out = [cwd] if cwd else []
    for m in list(GOES.finditer(_hide(command)))[:20]:
        out.append(os.path.join(cwd, _here((m.group(1) or m.group(2) or m.group(3)).translate(SHOW))))
    return [d for d in dict.fromkeys(out) if disk.folder(d)]


def _patched(patch: str, roots: list, disk: Disk) -> set:
    """The files that a patch writes."""
    out = set()
    for p in dict.fromkeys(os.path.join(d, _here(patch)) for d in roots):
        if disk.file(p):
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    out |= set(re.findall(r"^\+\+\+ (?:b/)?([^\t\r\n]{1,240})", f.read(2 << 20), re.M))
            except OSError:
                pass
    return out


def _in_project(p: str, cwd: str) -> str:
    """The path below its project, with forward slashes, so that a project kept under a folder called test or build is
    still a project: below its repository, else below the working folder, else below the folder of its index.html."""
    path = Path(p)
    root = next((d for d in path.parents if (d / ".git").exists()), None)
    if not root and cwd and Path(os.path.realpath(cwd)) in path.parents:
        root = Path(os.path.realpath(cwd))
    root = root or next((d for d in path.parents if (d / "package.json").exists() or (d / "index.html").exists()), None)
    return (path.relative_to(root) if root else path).as_posix()


def _loose(p: str) -> bool:
    """A page in the temporary folder that belongs to no project there: saved to be read, not made."""
    temps = {os.path.normcase(os.path.realpath(t)).rstrip("\\/") + os.sep for t in (tempfile.gettempdir(), "/tmp")}
    inside = [d for d in Path(p).parents if os.path.normcase(str(d)).startswith(tuple(temps))]
    return os.path.normcase(p).startswith(tuple(temps)) and not (
        any((d / "index.html").is_file() for d in inside[:4])
        or any((d / mark).exists() for d in inside for mark in ("package.json", ".git")))


def _handed(calls: list) -> set:
    """The files that a turn publishes or sends to the user: a page among them is made, wherever it was written."""
    out = set()
    for c in calls:
        if re.search(r"^SendUserFile$|^Artifact$|artifacts?__publish|publish_files$", str(c.get("name") or "")):
            held = _input(c).get("files") or [_input(c).get("file_path")]
            for f in held if isinstance(held, list) else []:
                f = f.get("path") if isinstance(f, dict) else f
                if f and not _remote(_here(str(f))):
                    out.add(os.path.realpath(os.path.join(str(c.get("cwd") or ""), _here(str(f)))))
    return out


def is_screen(p: str, cwd: str = "", handed: set = frozenset()) -> bool:
    """A file that decides what is on the screen: markup and style, or a script that draws."""
    inner = _in_project(p, cwd)
    if TESTS.search(inner) or BUILT.search(SOURCES.split(inner, maxsplit=1)[0]) or p not in handed and _loose(p):
        return False
    kind = "blade" if p.lower().endswith(".blade.php") else p.rsplit(".", 1)[-1].lower()
    if kind not in ("tsx", "jsx", "php", *SCRIPT.split("|")) or LOOKS.search(inner):
        return True
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            text = f.read(1 << 18)
    except OSError:
        return False
    if kind in ("tsx", "jsx", "php"):  # one without a tag holds types or logic
        return bool(TAGS.search(text))
    return bool(DRAWS.search(text)) and not NOT_IN_PAGE.search(text)


def _ignored(paths: list) -> set:
    """Those of `paths` that git ignores; one call for each folder's repository."""
    groups, out = {}, set()
    for p in paths:
        root = next((d for d in Path(p).parents if (d / ".git").exists()), None)
        if root:
            groups.setdefault(str(root), []).append(p)
    for root, held in groups.items():
        try:
            r = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", root, "check-ignore", "-z", "--stdin"],
                               input="\0".join(held).encode(), capture_output=True, timeout=5)
            out |= set(r.stdout.decode("utf-8", "replace").split("\0"))
        except (OSError, subprocess.SubprocessError):
            pass
    return out


def _no_effect(edits: list) -> bool:
    """Edits that leave the page as it was: only comments, console output or spaces, or each one undone by another."""
    if not edits or not all(isinstance(e.get("old_string"), str) and isinstance(e.get("new_string"), str) for e in edits):
        return False
    # a space is seen between two words ("her şey", "0 auto"), not beside a bracket or at the end of a line
    left, plain = [], lambda t: re.sub(r"(?<!\w) | (?!\w)", "", " ".join(UNSEEN.sub(" ", t).split()))  # noqa: E731
    for old, new in ((e["old_string"], e["new_string"]) for e in edits):
        if (new, old) in left:
            left.remove((new, old))
        elif plain(old) != plain(new):
            left.append((old, new))
    return not left


def _copied(p: str, m: float, others: dict, drafts: set) -> bool:
    """The same bytes in an older file that the turn names: a page that was looked at, then put here, or one built from
    the sources. When that older file is itself new work it is the one that is reported; `drafts` are those that never
    are: in the temporary folder, or edited by hand in a folder that git ignores."""
    try:
        size, kind, data = os.path.getsize(p), os.path.splitext(p)[1].lower(), None
        for q, at in others.items():
            if (at, q) < (m, p) and q.lower().endswith(kind) and os.path.getsize(q) == size and q not in drafts:
                data = Path(p).read_bytes() if data is None else data
                if Path(q).read_bytes() == data:
                    return True
    except OSError:
        pass
    return False


def _stamp(line: bytes) -> float:
    m = re.findall(rb'"timestamp":\s?"([^"]{1,40})"', line)
    return epoch(m[-1].decode("ascii", "replace")) if m else 0.0


def agents(transcript: str, look: float) -> list | None:
    """What subagents did, from their own records: [{started, seen, calls}] for each that wrote to its record after the
    last look; None when Claude Code keeps none here."""
    folder = Path(transcript).with_suffix("") / "subagents" if transcript else None
    if not folder or not folder.is_dir():
        return None
    out, left = [], RECORDS
    for written, f in sorted(((f.stat().st_mtime, str(f)) for f in folder.glob("**/*.jsonl")), reverse=True):
        if written <= look or left <= 0:
            break
        with open(f, "rb") as g:
            started = _stamp(g.readline(1 << 20))
            g.seek(max(0, os.fstat(g.fileno()).st_size - TAIL))
            data = g.read()
        left -= len(data)
        seen, calls = 0.0, []
        for line in data.split(b"\n"):
            if re.search(rb'"type":\s?"image"', line):
                seen = max(seen, _stamp(line))
            elif b'"tool_use"' in line and len(line) < 1 << 20 and _stamp(line) > look - 120:  # an older one is past
                try:
                    row = json.loads(line)
                    calls += [{"name": b.get("name", ""), "input": b.get("input"), "at": row.get("timestamp", ""),
                               "cwd": row.get("cwd", "")} for b in row["message"]["content"] if b.get("type") == "tool_use"]
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
        out.append({"started": started, "seen": seen, "calls": calls})
    return out


def unseen(turn: dict, cwd: str = "", transcript: str = "") -> dict:
    """Interface files whose last change is later than the turn's last look, newest first: full path to when. The turn
    starts with a look: what the user had in front of them when they wrote."""
    look = max(epoch(turn.get("user_at", "")), last_look(turn))
    if not look:
        return {}
    disk, calls = Disk(), turn["calls"][-CALLS:]
    known, fresh, by, made = {}, {}, {}, set()
    others = agents(transcript, look)
    scripts = _scripts(calls)
    for c in calls:
        if c.get("name") in EDITORS and epoch(c.get("done") or c.get("at", "")) > look:
            made |= set(named(c, str(c.get("cwd") or cwd), disk))
    for c in reversed(calls):  # the newest first: they are the ones that count when the time runs out
        if time.monotonic() > disk.until:
            break
        later = bool(c.get("name") in AGENTS or _input(c).get("run_in_background")
                     or epoch(c.get("done") or c.get("at", "")) > look)
        if c.get("name") in AGENTS and others is not None:
            continue  # their own records say what they changed
        found = named(c, str(c.get("cwd") or cwd), disk, scripts, later, look, made)
        known.update(found)
        if later:
            fresh.update(found)
            for p in found:
                by.setdefault(p, []).append(_input(c) if c.get("name") == "Edit" else {})
    for a in others or []:
        mine, scripts = {}, _scripts(a["calls"])
        for c in a["calls"][-CALLS:]:
            if time.monotonic() > disk.until:
                break
            mine.update(named(c, str(c.get("cwd") or cwd), disk, scripts, True, look))
        a["mine"] = mine
        fresh.update(mine)
        for p in mine:
            by.setdefault(p, []).append({})
    late, until, handed = [], time.monotonic() + SECONDS / 2, _handed(calls)
    for p, m in sorted(fresh.items(), key=lambda x: -x[1]):
        if m <= look + 1 or len(late) == REPORT or late and time.monotonic() > until:
            break
        if not _no_effect(by[p]) and is_screen(p, cwd, handed):
            late.append((p, m))
    # a subagent that started before the change goes on with the version it was given, unless it made the change itself
    late = [(p, m) for p, m in late if not any(a["seen"] > m and (a["started"] > m or p in a["mine"]) for a in others or [])]
    ignored = _ignored([p for p, _ in late])
    late = {p: m for p, m in late if p not in ignored}
    drafts = {q for q, m in fresh.items() if m > look and q not in late and (q in made or _loose(q))} if late else set()
    return {p: m for p, m in late.items() if not _copied(p, m, {**known, **fresh}, drafts)}


def last_shown(turn: dict) -> float:
    """When the last call that gave a picture ended, whatever the age of the picture."""
    return max((epoch(c.get("done") or c.get("at", "")) for c in turn["calls"] if looked(c)), default=0.0)


def may_ask(state: dict, turn: dict) -> bool:
    """Once per turn, and again only when the screen was looked at after that and then changed once more, three times at
    most. A session that has never shown the model a picture may have no way to: it is asked once in all."""
    asked = state.get("screen_asked")
    if not asked:
        return True
    if asked.get("turn") == turn["user_at"]:
        return asked.get("times", 1) < 3 and last_shown(turn) > asked.get("shown", asked.get("look", 0.0))
    return bool(state.get("screen_seen"))


def names(paths, most: int = 4) -> str:
    short = list(dict.fromkeys(os.path.basename(p) for p in paths))
    return ", ".join(short[:most]) + (f" +{len(short) - most}" if len(short) > most else "")
