"""What the layer did for the user, one row per thing that happened, each read from a log on this machine. The page opens
with these. Nothing is estimated, and a label says no more than its row shows: a promise brought back late is called late,
an answer that did not get shorter is not here, a recall that found nothing is not here."""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

from . import collect as c

KEPT = 300  # rows of each part whose text is on the page, newest first; the counts take every row
RECALL = ("hatirla", "recall", "lr-memory:recall")
SOURCE = re.compile(r"[0-9a-f]{8}:\d+|\bmemory:\S")  # an answer that found something names the row it read
NOT_FOUND = re.compile(r"\W*(?:not in the record|no record|nothing (?:in|on) record|(?:kayıtta|kayıtlarda)\b[^.\n]{0,60}"
                       r"\b(?:bulamadım|bulunamadı|bulunmuyor|yok)\b|bulamadım|bulunamadı)", re.I)  # said first when it found nothing
RIGHT = ("doğru", "right")
SCREEN, INTENT = ("ekran", "screen"), ("niyet", "intent")
MINOR = ("önemsiz", "minor")


def short(text, n: int) -> str:
    text = " ".join(str(text or "").encode("utf-8", "replace").decode("utf-8").split())  # half an emoji is no text
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def asked(question: str) -> str:
    """The question of a recall call, without its label and what follows it."""
    q = re.sub(r"^\s*(?:soru|question)\s*:\s*", "", str(question).strip(), flags=re.I)
    return short(re.split(r"(?<=[?])\s", q, maxsplit=1)[0], 220)


def answered(result: str) -> str | None:
    """The answer a recall reader brought back; None when the skill ran in the conversation itself, found nothing or broke
    off: an answer without a source is not one."""
    head, sep, body = result.partition("Result:\n")
    if "forked" not in head or not sep:
        return None
    body = re.sub(r"^NOTE: the agent [^\n]*\n", "", body.strip()).strip()
    return body if SOURCE.search(body) and not NOT_FOUND.match(body.lstrip("*# ")) else None


def rows(kept: dict, name: str) -> list:
    return [(ep, r) for ep, r in kept.get(name, ()) if ep is not None and isinstance(r, dict)]


def items(value) -> list:
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def _reports(cfg: dict) -> list:
    root, out = Path(cfg["sleep"]), []
    for folder in (root, root / "reports"):
        for f in sorted(folder.glob("*.json")) if folder.is_dir() else ():
            m = c.DAY_RE.match(f.name)
            if not m or "_dry" in f.stem:
                continue
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                out.append((c.parse_ts(d.get("at")) or f.stat().st_mtime, date.fromisoformat(m.group(1)), f, d))
            except (OSError, ValueError, AttributeError):
                continue
    return out


def _described(name: str, folders: list, project: str) -> str:
    """The description a memory file carries: of the project the report names, or of the only project that has the file."""
    found = [Path(x) / Path(name).name for x in folders if (Path(x) / Path(name).name).is_file()]
    if project:
        found = [f for f in found if f.parent.parent.name == project]
    if len(found) != 1:
        return ""
    try:
        m = re.search(r"^description:\s*(.+)$", found[0].read_text(encoding="utf-8", errors="replace")[:4000], re.M)
    except OSError:
        return ""
    return m.group(1).strip().strip("\"'") if m else ""


def _wrote(a: dict) -> str:
    """What the nightly pass did with one item: a rule from the user's words, a fact they stated, or a lesson."""
    basis, new = a.get("basis"), a.get("action") == "add"
    return ("said" if new else "added") if basis == "directive" else "fact" if basis == "fact" else "lesson"


def collect(cfg: dict, kept: dict, files: dict, recalls: list, cut: float | None) -> dict:
    """{"events": rows with their text, newest first, KEPT of each part; "ticks": [time, part, kind, how many] of every
    row; "read": when the independent reader read an answer; "asks": when a repeated
    failure made scnc ask for another cause; "trend": corrections per week; "truth": [time, what became of it] of each
    closing answer the reader should have read: "clean", "misled", "caught" (in the draft, before it was sent) or
    "unread"}. An answer that was not read is never counted as clean."""
    events, reads, trend, asks, truth = [], [], {}, [], []

    def add(ep, part, kind, text="", more="", source="", n=1):
        if ep is not None and (cut is None or ep < cut):
            events.append({"at": c.iso(ep), "part": part, "kind": kind, "text": short(text, 260), "more": short(more, 700),
                           "source": source, "n": n})

    def src(name, row=None):
        return c.tilde((row or {}).get("_file") or (files.get(name) or [f"{name}.jsonl"])[0])

    def remembered():
        for ep, question, answer, path in recalls:
            add(ep, "LR", "recall", question, answer, path)

    def nightly():
        for ep, day, f, d in _reports(cfg):
            for p in items(d["projects"]) if isinstance(d.get("projects"), list) else [d]:
                for a in items(p.get("applied")):
                    if a.get("action") != "retire":
                        name = str(a.get("file") or "")
                        text = a.get("title") or _described(name, cfg["memory"], str(p.get("project") or "")) or name
                        add(ep, "LR", _wrote(a), text, name, c.tilde(f))
            said, fixed = d.get("messages"), d.get("corrections")
            if isinstance(said, int) and isinstance(fixed, list) and (cut is None or ep < cut):
                week = trend.setdefault((day - timedelta(days=day.weekday())).isoformat(), [0, 0, 0])
                week[0], week[1], week[2] = week[0] + said, week[1] + len(fixed), week[2] + 1

    def promises():
        made = {}
        for ep, r in rows(kept, "promises"):
            key = (str(r.get("session")), str(r.get("due")))
            if r.get("event") == "made":
                made.setdefault(key, r.get("quote") or "")
            elif r.get("event") == "delivered" and re.fullmatch(r"\d{4}-\d\d-\d\d", key[1]):
                on = c.day(ep) <= key[1]
                late = "" if on else f"{(date.fromisoformat(c.day(ep)) - date.fromisoformat(key[1])).days}"
                add(ep, "LR", "promise" if on else "late", made.get(key, ""), late, src("promises", r))

    def scheduled():
        for ep, r in rows(kept, "resume"):
            if r.get("event") == "woke":
                add(ep, "LR", "resumed", "", str(r.get("session") or "")[:8], src("resume", r))
        skip, days = tuple(cfg.get("idle_skip") or ()), {}
        for ep, r in rows(kept, "ended"):
            if not any(s in str(r.get("why")) for s in skip):
                days.setdefault((c.day(ep), str(r.get("why") or "")), []).append((ep, r))
        for (_, why), got in days.items():
            add(max(ep for ep, _ in got), "LR", "idle", str(got[-1][1].get("task") or ""), why, src("ended", got[0][1]), len(got))

    def reader():
        for ep, r in rows(kept, "refute"):
            if cut is not None and ep >= cut:
                continue
            state = judged(r)
            if state:
                truth.append([c.iso(ep), state])
            if "told" not in r:
                continue
            reads.append(c.iso(ep))
            for p in items(r.get("problems")) if r["told"] else ():
                if (p.get("etki") or p.get("effect")) not in MINOR:
                    add(ep, "COL", "sentence", p.get("alinti") or p.get("quote"), p.get("dogrusu") or p.get("correct"),
                        src("refute", r))

    def checks():
        for ep, r in rows(kept, "outcomes"):  # only a stop whose answer showed that it was right
            if r.get("label") in RIGHT and r.get("kind") not in INTENT:
                add(ep, "COL", "screen" if r.get("kind") in SCREEN else "claim", r.get("what"), "", src("outcomes", r))
        for ep, r in rows(kept, "guard"):
            if stopped(r, cfg):
                add(ep, "COL", "guard", str(r.get("rule") or ""), "", src("guard", r))
        for ep, r in rows(kept, "secrets"):
            if items(r.get("found")):
                add(ep, "COL", "key", ", ".join(str(x.get("kind")) for x in items(r["found"])), "", src("secrets", r))
        for ep, r in rows(kept, "language"):
            if r.get("held"):
                add(ep, "COL", "language", "", "", src("language", r))

    def lengths():
        last = {}  # session -> the reply that was held for its length, until the next one there is measured
        for ep, r in sorted(rows(kept, "brevity"), key=lambda x: x[0]):
            s, words = r.get("session"), r.get("words")
            if not isinstance(words, int):
                continue
            if s in last:
                before, was = last.pop(s)
                if words < was["words"]:
                    add(before, "COL", "short", f"{was['words']} → {words}", "", src("brevity", was))
            if r.get("held"):
                last[s] = (ep, r)

    def causes():
        for ep, r in rows(kept, "predictions"):
            if r.get("type") in c.RESULT_TYPE and r.get("kind") in ("hipotez", "hypothesis") and r.get("verdict") in c.MISSED:
                add(ep, "scnc", "ruled_out", r.get("prediction") or r.get("key"), r.get("text"), src("predictions", r))
        for ep, r in rows(kept, "inquiry"):  # COL's reflex: a fix that did not hold, the question, the check that passed
            if r.get("event") == "passed" and r.get("nudged"):
                add(ep, "scnc", "solved", r.get("check"), "", src("inquiry", r))
        # when it asked for another cause; what came of that is not known here, so these are counted and not listed
        asks.extend(c.iso(ep) for ep, r in rows(kept, "scnc_cue") if "again" not in r and (cut is None or ep < cut))
        asks.extend(c.iso(ep) for ep, r in rows(kept, "inquiry") if r.get("event") == "nudge" and (cut is None or ep < cut))

    broken = []
    for part in (remembered, nightly, promises, scheduled, reader, checks, lengths, causes):
        try:
            part()
        except (TypeError, ValueError, KeyError, AttributeError) as e:  # one odd row must not cost the page
            broken.append(f"{part.__name__}: {type(e).__name__}: {e}"[:160])
    events.sort(key=lambda e: e["at"], reverse=True)
    room, shown = {}, []
    for e in events:
        room[e["part"]] = room.get(e["part"], 0) + 1
        if room[e["part"]] <= KEPT:
            shown.append(e)
    return {"truth": sorted(truth), "events": shown, "ticks": [[e["at"], e["part"], e["kind"], e["n"], e["source"]] for e in events], "read": reads, "asks": asks,
            "trend": [{"week": w, "messages": m, "corrections": k, "nights": n} for w, (m, k, n) in sorted(trend.items())],
            "broken": broken}


def judged(row: dict) -> str | None:
    """What one row of the reader's log says about an answer; None when it is about something else."""
    if row.get("event") in ("skipped", "error") or row.get("limited"):
        return None if row.get("draft") else "unread"  # the answer itself comes after its draft, with its own row
    if not row.get("claims"):  # nothing in the answer could be checked, or the row is not a reading
        return None
    found = [p for p in items(row.get("problems")) if (p.get("etki") or p.get("effect")) not in MINOR]
    return "clean" if not found else "caught" if row.get("draft") else "misled"


def stopped(row: dict, cfg: dict) -> bool:
    """A write the guard stopped, and not one of the tries its author made to see whether it works."""
    return row.get("rule") not in (cfg.get("probe_rules") or ())
