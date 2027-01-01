"""What every part of COL shares: where things live, the language, how a turn is read from a transcript, the logs."""
from __future__ import annotations

import json
import locale
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

CONFIG = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
PROJECTS = Path(os.environ.get("COL_TRANSCRIPTS") or CONFIG / "projects")
DATA = Path(os.environ.get("COL_DATA") or CONFIG / "col")
LANGS = ("en", "tr")
INJECTED = ("<", "Caveat:", "This session is being continued", "Stop hook feedback:")
# letters only Turkish has, and its commonest small words; case-blind matching is kept to the words, because under
# it ı and İ would match every i in English text
TR_LETTERS = re.compile(r"[ğşıİĞŞ]")
TR_WORDS = re.compile(r"\b(?i:ve|bir|bu|için|icin|evet|tamam|değil|degil|neden|nasıl|nasil|devam|yap)\b")
STATE_DAYS = 30


def setting(name: str, default: str = "on") -> str:
    """COL_<NAME>: on or off; the claim check and the screen check also take log (check and record, never block)."""
    value = os.environ.get(f"COL_{name.upper()}", "").strip().lower()
    return value if value in ("on", "off", "log") else default


def system_lang() -> str:
    try:
        name = locale.getlocale()[0] or ""
    except (ValueError, TypeError):
        name = ""
    name = (name or os.environ.get("LC_ALL") or os.environ.get("LANG") or "").lower()
    return "tr" if name.startswith(("tr", "turkish")) else "en"


def lang(sample: str = "", stored: str = "") -> str:
    """The language COL writes in: COL_LANG (en or tr) when set; else the sample's, when it is long enough to tell;
    else the one this session showed last; else the machine's."""
    want = os.environ.get("COL_LANG", "").strip().lower()[:2]
    if want in LANGS:
        return want
    letters, words = len(TR_LETTERS.findall(sample)), len(TR_WORDS.findall(sample))
    if letters + words >= 3 or (len(sample) < 80 and (letters or words >= 2)):
        return "tr"
    if len(sample) >= 80:
        return "en"
    return stored if stored in LANGS else system_lang()


def iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now() -> str:
    return iso(datetime.now(timezone.utc))


def read_input() -> dict:
    try:
        sys.stdin.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    raw = sys.stdin.read()
    try:
        data = json.loads(raw) if raw.strip() else {}
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def say(text: str) -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # a record cut within an emoji is still read
    except (AttributeError, ValueError):
        pass
    print(text)


def emit(obj: dict) -> None:
    say(json.dumps(obj, ensure_ascii=False))


def log(name: str, record: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / f"{name}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": now(), **record}, ensure_ascii=False) + "\n")


def read_log(name: str) -> list:
    try:
        # a byte that is no UTF-8 costs its own row, not the log
        lines = (DATA / f"{name}.jsonl").read_text(encoding="utf-8", errors="replace").split("\n")
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def log_error(e: BaseException) -> None:
    """A hook never fails loudly; what went wrong goes to a log the user can read."""
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        with open(DATA / "errors.log", "a", encoding="utf-8") as f:
            f.write(f"{now()} {type(e).__name__}: {e}\n")
    except OSError:
        pass


def state_file(session: str) -> Path:
    name = re.sub(r"[^\w-]", "_", session)[:100] or "none"
    return DATA / "state" / f"{name}.json"


def load_state(session: str) -> dict:
    try:
        data = json.loads(state_file(session).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_state(session: str, state: dict) -> None:
    f = state_file(session)
    f.parent.mkdir(parents=True, exist_ok=True)
    text, part = json.dumps(state, ensure_ascii=False), f.with_suffix(f".{os.getpid()}.tmp")
    part.write_text(text, encoding="utf-8")
    try:
        os.replace(part, f)  # whole or not at all
    except OSError:  # Windows: something else has the old file open for a moment
        try:
            f.write_text(text, encoding="utf-8")
        finally:
            part.unlink()


def prune_state(days: float = STATE_DAYS) -> None:
    cutoff = time.time() - days * 86400
    for f in (DATA / "state").glob("*.*"):
        try:
            if f.stat().st_mtime < cutoff:
                f.unlink()
        except OSError:
            pass


def resolve(path: str, session: str) -> Path | None:
    """The session's transcript: the path the hook was given, or the newest file of that session id."""
    p = Path(path) if path else None
    if p and p.is_file() and p.stat().st_size > 2000:
        return p
    found = sorted(PROJECTS.glob(f"*/{session}.jsonl"), key=lambda q: q.stat().st_mtime) if session else []
    return found[-1] if found else (p if p and p.is_file() else None)


def tail_rows(path: Path, max_bytes: int, must: bytes = b"") -> list:
    """The rows in the last max_bytes of a transcript (sessions grow to hundreds of MB); with `must`, only the lines
    that hold it are parsed."""
    size = path.stat().st_size
    with open(path, "rb") as f:
        f.seek(max(0, size - max_bytes))
        data = f.read()
    lines = data.split(b"\n")
    if size > max_bytes:
        lines = lines[1:]  # the first line is cut
    rows = []
    for ln in lines:
        if must and must not in ln:
            continue
        try:
            row = json.loads(ln)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _content(row: dict):
    message = row.get("message")
    return message.get("content") if isinstance(message, dict) else None


def blocks(row: dict) -> list:
    content = _content(row)
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def plain(row: dict) -> str:
    content = _content(row)
    if isinstance(content, str):
        return content
    return " ".join(str(b.get("text") or "") for b in blocks(row) if b.get("type") == "text")


def _dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def result_text(block: dict) -> str:
    c = block.get("content")
    if isinstance(c, list):
        return " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
    return str(c or "")


def user_text(row: dict) -> str | None:
    """The user's own words in a transcript row, or None for anything injected, tool-made or a subagent's."""
    if row.get("type") != "user" or row.get("isMeta") or row.get("isSidechain"):
        return None
    origin = row.get("origin")
    if isinstance(origin, dict) and origin and origin.get("kind") != "human":
        return None
    if any(b.get("type") == "tool_result" for b in blocks(row)):
        return None
    text = re.sub(r"<system-reminder>.*?</system-reminder>", "", plain(row), flags=re.S).strip()
    # a message that opens with the user's own paste starts with "<" too, yet it is theirs
    pasted = text.startswith("<pasted_content")
    return None if not text or (text.startswith(INJECTED) and not pasted) else text  # "y" is a message too


def opening(row: dict) -> str | None:
    """What opens a turn: the user's own words, or a slash command they typed, as "/name its words"."""
    text = user_text(row)
    if text or row.get("type") != "user" or row.get("isMeta") or row.get("isSidechain"):
        return text
    m = re.search(r"<command-name>\s*(/?[^<\s]+)\s*</command-name>", plain(row))
    args = re.search(r"<command-args>(.*?)</command-args>", plain(row), re.S)
    return f"{m.group(1)} {args.group(1) if args else ''}".strip() if m else None


def turn(path: Path) -> dict:
    """The user's last message and everything the assistant did after it: the tool calls, every text, the final
    message (the text after the last tool call) and what was said after the last block of a Stop hook. A call carries
    when it was made and done, its folder, and whether it failed or gave a picture."""
    rows = []
    for max_bytes in (2 << 20, 16 << 20, 1 << 40):
        rows = tail_rows(path, max_bytes)
        if any(opening(r) for r in rows):
            break
    start, words, at = len(rows), "", ""
    for i in range(len(rows) - 1, -1, -1):
        text = opening(rows[i])
        if text:
            start, words, at = i, text, str(rows[i].get("timestamp", ""))
            break
    calls, final, said, said_at, after_hook, by_id = [], [], [], [], None, {}
    for r in rows[start + 1:]:
        if r.get("isSidechain"):
            continue
        if r.get("type") == "user" and plain(r).lstrip().startswith("Stop hook feedback:"):
            # what the assistant says next is its answer to the block, and the message the next check reads
            after_hook, final = [], []
            continue
        for b in blocks(r):
            if r.get("type") == "assistant" and b.get("type") == "tool_use":
                calls.append({"name": str(b.get("name") or ""), "input": _dict(b.get("input")),
                              "at": str(r.get("timestamp", "")), "cwd": str(r.get("cwd", ""))})
                by_id[str(b.get("id"))] = calls[-1]
                final = []
            elif r.get("type") == "assistant" and b.get("type") == "text":
                final.append(str(b.get("text") or ""))
                said.append(str(b.get("text") or ""))
                said_at.append(str(r.get("timestamp", "")))
                if after_hook is not None:
                    after_hook.append(str(b.get("text") or ""))
            elif b.get("type") == "tool_result":
                final = []
                call = by_id.get(str(b.get("tool_use_id")))
                if call is not None:
                    call["done"] = str(r.get("timestamp", ""))
                    out = b.get("content")
                    if isinstance(out, list) and any(isinstance(x, dict) and x.get("type") == "image" for x in out):
                        call["image"] = True  # whatever the tool, the model was given a picture
                    if b.get("is_error"):
                        call["failed"] = True
    return {"user": words, "user_at": at, "calls": calls, "final": "\n".join(final).strip(), "said": said,
            "said_at": said_at, "after_hook": after_hook or []}


def timeline(path: Path, max_bytes: int = 16 << 20) -> list:
    """The recent tool calls of the session in the order they finished, each with its output: {name, input, output,
    failed, turn}. `turn` marks the calls made after the user's last message; a call with no result is left out."""
    rows = [r for r in tail_rows(path, max_bytes) if not r.get("isSidechain")]
    start = max((i for i, r in enumerate(rows) if opening(r)), default=-1)
    waiting, done = {}, []
    for i, r in enumerate(rows):
        for b in blocks(r):
            if r.get("type") == "assistant" and b.get("type") == "tool_use":
                waiting[str(b.get("id"))] = {"name": str(b.get("name") or ""), "input": _dict(b.get("input")),
                                             "turn": i > start}
            elif b.get("type") == "tool_result" and str(b.get("tool_use_id")) in waiting:
                done.append({**waiting.pop(str(b["tool_use_id"])), "output": result_text(b),
                             "failed": bool(b.get("is_error"))})
    return done


def results_text(path: Path, max_bytes: int = 16 << 20) -> str:
    """The tool outputs of the recent part of the session: the evidence a final message may restate."""
    return "\n".join(result_text(b) for r in tail_rows(path, max_bytes, b'"tool_result"') for b in blocks(r)
                     if b.get("type") == "tool_result")
