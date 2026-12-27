"""Has the screen been looked at since the interface last changed? Zero model tokens.

"Done, I fixed the menu" over a page nobody rendered is a claim with nothing behind it. A model closes that way when the
last thing it did was an edit, and the tests rarely tell: they do not see a label running over a button.

The disk decides, not the tool that wrote: in the author's setup nearly every change to a page came from a script in the
shell, and a check that waited for Edit and Write saw almost none of them. A file counts when a call made since the last
picture can have written it (an edit, `sed -i`, a script that names it or its folder, a subagent) and its modification
time is later than that picture. So what git moved, a formatter or a commit hook rewrote, or the user saved in an editor
is not taken for the turn's work. Names and times are read, and of a file about to be reported its text.

Left out: a copy of a page that was looked at, files git ignores, build folders, tests, stories, scripts that run in Node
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
PATCH = re.compile(r"\.(?:patch|diff)$", re.I)
SHELLS = ("Bash", "PowerShell")
EDITORS = ("Edit", "Write", "MultiEdit")
AGENTS = ("Agent", "Task", "Workflow", "SendMessage")
MCP_WRITES = re.compile(r"^mcp__.*(?:write|edit|replace|create|insert|patch)", re.I)

# A shell command is read step by step. A step can have written a page when it edits in place, copies, applies a patch,
# sends its output to one, or runs a script; a test run, a build, a linter, a formatter and git cannot, whatever they name.
TOKEN = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"|&&|\|\||[;|\n]|&(?!\d|>)|[^'\"&|;\n]+|.", re.S)
HEREDOC = re.compile(r"(?<!<)<<-?[ \t]*['\"]?(\w+)")
STRING = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", re.S)
WRITES = re.compile(
    r"\b(?:g?sed|perl|ruby)\b[^|;&\n]{0,200}?\s-[A-Za-z]*i"
    r"|\b(?:tee|cp|mv|rsync|Copy-Item|Move-Item|Set-Content|Add-Content|Out-File)\s|WriteAll(?:Text|Lines)"
    r"|\bgit\b[^|;&\n]{0,200}?\s(?:apply|am)\s|(?:^|\s)patch\s"
    r"|(?:^|[\s/])(?:jscodeshift|[\w@.-]{0,60}codemod[\w@.-]{0,60}|ast-grep|comby|plop|hygen|shadcn[\w@.-]{0,20}|ng (?:g|generate))\s"
    r"|(?:^|[\s/\\])(?:python[\d.]*|py|node|deno run|bun run|bun|tsx|ts-node|ruby|perl|php|bash|sh|zsh|pwsh|powershell)"
    r"(?:\.exe)?\s+(?!-m\b|--?version\b|-V\b|-v\b|--check\b|--test\b|test\b|install\b|add\b|i\b|x\b)\S", re.I)
SENDS = re.compile(r"(?<![0-9&=-])>{1,2}\s*(['\"]?)([^\s'\"&|;<>]+|(?<=['\"])[^'\"\n]+)")
PATCHES = re.compile(r"\bgit\b[^|;&\n]{0,200}?\s(?:apply|am)\s|(?:^|\s)patch\s")
LOADS = re.compile(r"\s*(?:npm|npx|pnpm|yarn|bunx|pnpx|uvx?)\s+(?!\S*(?:codemod|jscodeshift|shadcn|plop|hygen|tsx|ts-node))",
                   re.I)
GOES = re.compile(r"(?:\b(?:cd|pushd|Set-Location)|\s-C|\s-d)\s+(?:'([^'\n]{1,240})'|\"([^\"\n]{1,240})\"|"
                  r"([^\s'\"<>|;&]{1,240}))", re.I)
SETS = re.compile(r"(?:^|[;&\s(])\$?([A-Za-z_]\w{0,40})[ \t]?=[ \t]?(?:'([^'\n]{1,240})'|\"([^\"\n]{1,240})\"|"
                  r"([^\s'\";&()]{1,240}))", re.M)
# a space or a bracket that belongs to a name: My\\ Pages/a.html, app/\\(shop\\)/page.tsx, app/(shop)/page.tsx
HIDE = {" ": "\ue000", "(": "\ue001", ")": "\ue002", "&": "\ue003", "'": "\ue004"}
SHOW = {ord(v): k for k, v in HIDE.items()}
SPLIT = re.compile(r"[\s'\"`<>|;&(),=?]+")
QUOTED = re.compile(r"(['\"`])([^'\"`\n<>|?]{1,240})\1")

# a script that does not run in the page: Node's, a server's, or one that drives a browser
NOT_IN_PAGE = re.compile(r"\A#!|\bprocess\.argv\b|page\.evaluate|remote-debugging|(?:\bfrom\s*|\brequire\(\s*|\bimport\(?\s*)"
                         r"['\"](?:node:\w+|fs|path|os|child_process|playwright|@playwright|puppeteer|jsdom|@?xmldom|@xmldom|cheerio|"
                         r"linkedom|exceljs|pdfkit|express|fastify|koa|hono|@nestjs|@opentelemetry|next/server|next/og|"
                         r"satori|vitest|jest|@testing-library|eslint)(?:[/'\"-])", re.I)
DRAWS = re.compile(r"getContext\(\s*['\"]|(?:inner|outer)HTML\s*\+?=|insertAdjacentHTML\(|\b(?:document|React)\.createElement|classList\.|className\s*=|showModal\(|\bnew Chart\(|\.style\.\w+\s*=|"
                   r"\.style\[|fillRect|fillText|drawImage|appendChild\(|textContent\s*=|\.setAttribute\(|"
                   r"\bthis\.add\.\w+\(|@Component\(|\bstyled[.(]|\b(?:html|css|svg)`|\bnew (?:THREE|PIXI|Phaser)\.|\$\(['\"]|"
                   r"\bfrom\s*['\"](?:three|pixi\.js|phaser|chart\.js|echarts|gsap|leaflet|p5|konva|d3|lit|styled-components|@emotion|"
                   r"@vanilla-extract)[/'\"-]")
TAGS = re.compile(r"</\w|/>|<>|<(?:h[1-6]|p|div|span|img|ul|li|a|b|body|html|section|main|form|table|button)\b")
# what an edit can change without changing the page: comments, console output, spaces
UNSEEN = re.compile(r"\{?/\*.*?\*/\}?|<!--.*?-->|(?<!:)//[^\n]*|\bconsole\.\w+\([^\n]*\);?|\s+", re.S)
LOOKS = re.compile(r"(?:^|/)(?:tailwind\.config|theme|design-tokens)\.\w+$|\.(?:styles?|css|component)\.(?:js|ts|mjs)$", re.I)
TESTS = re.compile(r"(?:^|/)(?:tests?|specs?|__\w+__|e2e|cypress|playwright|fixtures|testdata|testing|mocks?|node_modules|"
                   r"bower_components|site-packages|\.(?!vitepress|vuepress)[\w-]+)/"
                   r"|(?:^|/)(?:tests?|spec|setupTests)(?:[-_.][\w.-]*)?\.\w+$"
                   r"|[-_.](?:test|spec|test-d|stories|story|setup|min|d)\.\w+$|(?<!tailwind)[-_.]config\.\w+$", re.I)
BUILT = re.compile(r"(?:^|/)(?:dist|build|out|target|coverage|htmlcov|_site|vendor|third_party|playwright-report|"
                   r"storybook-static)/", re.I)
SOURCES = re.compile(r"(?:^|/)(?:src|app|pages|components|routes|views)/", re.I)

CALLS = 600       # the newest calls of a turn whose text is read; a turn can hold thousands
TEXT = 200000     # characters read of one call
FOLDER = 3000     # entries read below one folder that a command names
FOLDERS = 20000   # and below all of them in one stop
REPORT = 40       # files looked into once their times say they may be reported
SECONDS = 6       # after which the folders are left alone; Claude Code gives the hook 30
TAIL = 6 << 20    # bytes read of one subagent's record
RECORDS = 48 << 20  # and of all of them


def epoch(at: str) -> float:
    try:
        return datetime.fromisoformat(str(at).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _input(call: dict) -> dict:
    return call["input"] if isinstance(call.get("input"), dict) else {}


def looked(call: dict) -> bool:
    """A call that put a picture of the page in front of the model or the user: a result with an image in it, a
    screenshot, a picture sent to the user. Not one that failed, and not a design out of Figma."""
    name, inp = str(call.get("name", "")).lower(), _input(call)
    if call.get("failed") or "figma" in name:
        return False
    if call.get("image") or "screenshot" in name:
        return True
    if name == "senduserfile":
        return any(PICTURE.search(str(f)) for f in inp.get("files") or [])
    return name.endswith(("computer", "browser_batch")) and bool(re.search(r'"(?:screenshot|zoom)"', json.dumps(inp)))


def last_look(turn: dict) -> float:
    """When a picture was last there in this turn; 0 when there was none."""
    return max((epoch(c.get("done") or c.get("at", "")) for c in turn["calls"] if looked(c)), default=0.0)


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
        self.files, self.folders, self.walks, self.lists = {}, {}, {}, {}
        self.until, self.left = time.monotonic() + SECONDS, FOLDERS

    def file(self, p: str):
        """(full path, modification time), or None when it is no file here."""
        if p not in self.files:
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


def _steps(command: str) -> list:
    """The steps of a shell command, a pipeline being one; a separator inside quotes does not end a step."""
    out = [""]
    for m in TOKEN.finditer(command):
        t = m.group(0)
        if t in ("&&", "||", ";", "\n", "&"):
            out.append("")
        else:
            out[-1] += t
    return out


def _writes(step: str) -> bool:
    parts = STRING.sub("''", step).split("|")
    return any(WRITES.search(x) and not LOADS.match(x) for x in parts) or any(
        PAGE.search(m.group(2)) or "$" in m.group(2) for m in SENDS.finditer(step))


def written_part(command: str) -> str:
    """The steps of a command that can have written a page, as text; all of it when a script is typed into it."""
    command = command[:TEXT]
    if "<<" in command:
        return command if any(_writes(x) for x in _steps(_typed(command))) else ""
    steps = _steps(command)
    writers = [x for x in steps if _writes(x)]
    if any("$" in x for x in writers):  # for f in src/*.css; do sed -i ... $f; done
        writers += [x for x in steps if re.match(r"\s*for\s", x)]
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
    """Scripts that an edit tool wrote in the turn: name to text. What `node fix.mjs` changes is named in fix.mjs."""
    out = {}
    for c in calls:
        inp = _input(c)
        if c.get("name") == "Write" and isinstance(inp.get("content"), str):
            out[re.split(r"[\\/]", str(inp.get("file_path", "")))[-1]] = inp["content"][:TEXT]
    return out


def named(call: dict, cwd: str, disk: Disk, scripts: dict | None = None, walk: bool = True) -> dict:
    """Interface files on this disk that a call can have written: full path to modification time. `walk` looks into the
    folders it names too."""
    name, inp = call.get("name", ""), _input(call)
    if name in EDITORS or MCP_WRITES.search(name):
        paths = [str(inp[k]) for k in ("file_path", "path", "filePath", "relative_path", "file") if inp.get(k)]
        return dict(filter(None, (disk.file(os.path.join(cwd, _here(p))) for p in paths if PAGE.search(p))))
    if name in SHELLS:
        command = re.sub(r"\$\(pwd\)|`pwd`", lambda m: cwd, str(inp.get("command", "")))
        text = written_part(command)
        if not text:
            return {}
        text += "".join("\n" + t for n, t in (scripts or {}).items() if n and n in command)
    elif name in AGENTS:
        if inp.get("subagent_type") in ("Explore", "Plan"):  # they have no tool that writes
            return {}
        command = text = "\n".join(str(v) for v in inp.values() if isinstance(v, str))[:TEXT]
    else:
        return {}
    values = {"HOME": os.path.expanduser("~"), "PWD": cwd}
    values.update((m.group(1), m.group(2) or m.group(3) or m.group(4)) for m in SETS.finditer(command))
    fill = lambda t: re.sub(r"\$\{?(\w{1,40})\}?", lambda m: values.get(m.group(1)) or m.group(0), t)  # noqa: E731
    command, text = fill(command), fill(text)[:TEXT]
    roots = [cwd] if cwd else []
    for m in list(GOES.finditer(_hide(command)))[:20]:
        roots.append(os.path.join(cwd, _here((m.group(1) or m.group(2) or m.group(3)).translate(SHOW))))
    files, folders, patches, globs = _names(text)
    for f in sorted(folders)[:200]:
        if os.path.isabs(_here(f)) and len(roots) < 40:
            roots.append(_here(f))
    roots = [d for d in dict.fromkeys(roots) if disk.folder(d)][:16]
    for p in sorted(patches)[:4]:
        files |= _patched(p, roots, disk)
    found = [disk.file(p) for f in sorted(files)[:300]
             for p in ([_here(f)] if os.path.isabs(_here(f)) else [os.path.join(d, f) for d in roots])]
    start, end = epoch(call.get("at", "")) - 2, epoch(call.get("done", "")) + 2
    if walk and end > start > 0 and name in SHELLS:  # a folder it names: the pages in it that changed while the command ran
        below = [disk.below(d, f) for f in sorted(folders)[:400] if not os.path.isabs(_here(f)) for d in roots]
        below += [_here(f) for f in sorted(globs) if os.path.isabs(_here(f)) and ".." not in f and disk.folder(_here(f))]
        for d in [d for d in dict.fromkeys(below) if d][:8]:
            found += [x for x in disk.pages(d) if start <= x[1] <= end]
    return dict(filter(None, found))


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


def is_screen(p: str, cwd: str = "") -> bool:
    """A file that decides what is on the screen: markup and style, or a script that draws."""
    inner = _in_project(p, cwd)
    if TESTS.search(inner) or BUILT.search(SOURCES.split(inner, maxsplit=1)[0]) or _loose(p):
        return False
    kind = "blade" if p.lower().endswith(".blade.php") else p.rsplit(".", 1)[-1].lower()
    if kind not in ("tsx", "jsx", "php", *SCRIPT.split("|")) or LOOKS.search(inner):
        return True
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            text = f.read(1 << 20)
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
    left = []
    for old, new in ((e["old_string"], e["new_string"]) for e in edits):
        if (new, old) in left:
            left.remove((new, old))
        elif UNSEEN.sub("", old) != UNSEEN.sub("", new):
            left.append((old, new))
    return not left


def _seen_copy(p: str, others: dict, look: float) -> bool:
    """The same bytes in a file older than the last look: what was looked at, then copied here (or a backup of it)."""
    try:
        size, kind, data = os.path.getsize(p), os.path.splitext(p)[1].lower(), None
        for q, m in others.items():
            if q != p and m <= look and q.lower().endswith(kind) and os.path.getsize(q) == size:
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
    known, fresh, by = {}, {}, {}
    others = agents(transcript, look)
    scripts = _scripts(calls)
    for c in calls:
        later = bool(c.get("name") in AGENTS or _input(c).get("run_in_background")
                     or epoch(c.get("done") or c.get("at", "")) > look)
        if c.get("name") in AGENTS and others is not None:
            continue  # their own records say what they changed
        found = named(c, str(c.get("cwd") or cwd), disk, scripts, later)
        known.update(found)
        if later:
            fresh.update(found)
            for p in found:
                by.setdefault(p, []).append(_input(c) if c.get("name") == "Edit" else {})
    for a in others or []:
        mine, scripts = {}, _scripts(a["calls"])
        for c in a["calls"][-CALLS:] if time.monotonic() < disk.until else []:
            mine.update(named(c, str(c.get("cwd") or cwd), disk, scripts))
        a["mine"] = mine
        fresh.update(mine)
        for p in mine:
            by.setdefault(p, []).append({})
    late = [(p, m) for p, m in sorted(fresh.items(), key=lambda x: -x[1]) if m > look + 1 and is_screen(p, cwd)
            and not _no_effect(by[p])][:REPORT]
    # a subagent that started before the change goes on with the version it was given, unless it made the change itself
    late = [(p, m) for p, m in late if not any(a["seen"] > m and (a["started"] > m or p in a["mine"]) for a in others or [])]
    ignored = _ignored([p for p, _ in late])
    return {p: m for p, m in late if p not in ignored and not _seen_copy(p, {**known, **fresh}, look)}


def may_ask(state: dict, turn: dict) -> bool:
    """Once per turn, and again only when the screen was looked at after that and then changed once more. A session that
    has never shown the model a picture may have no way to: it is asked once in all."""
    asked = state.get("screen_asked")
    if not asked:
        return True
    if asked.get("turn") == turn["user_at"]:
        return last_look(turn) > asked.get("look", 0.0)
    return bool(state.get("screen_seen"))


def names(paths, most: int = 4) -> str:
    short = list(dict.fromkeys(os.path.basename(p) for p in paths))
    return ", ".join(short[:most]) + (f" +{len(short) - most}" if len(short) > most else "")
