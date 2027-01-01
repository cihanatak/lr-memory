"""Prediction ledger: the expected result is written before a long job or a step that cannot be taken back, and
compared with the result when it comes.

Asked to predict in writing and check itself, a model skips the ritual (in the setup COL comes from, a gate the model
filled in itself was skipped 10,420 times) and rates its own success far too high (agents that succeed 22% of the time
predict 77%: arXiv 2602.06948). So the parts that matter are mechanical:
- a background job, or a command that cannot be taken back, does not start without a measurable prediction in its
  description (gate);
- the comparison is computed here from the numbers, like with like, never taken from the model's word, and a result
  counts as grounded only when its number appears in real tool output;
- the record goes back to the model: a due result is asked for at the next prompt, and a new session in a folder
  starts with that folder's track record.

Lines: "Prediction [key]: <what> <number | range | at least / at most number> (~<time>)" and "Result [key]: <what was
observed>"; the Turkish "Öngörü [anahtar]: …" and "Sonuç [anahtar]: …" read the same. A "Hypothesis [key]: …" is a
rival explanation under test: its miss rules it out and is not counted as a calibration error. A prediction on a
command that needs none waits beside the ledger (set_aside) and enters it with its result.
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from datetime import datetime, timedelta, timezone

from col import common
from col.text import t

LEDGER = "predictions.jsonl"
# not glued to a letter, a digit or @: "RL4" and "v2" are names and "validation@30" a parameter, not values
NUM = r"(?<![\w@])-?\d+(?:[.,]\d+)*"
KIND = {"öngörü": "prediction", "beklenti": "prediction", "prediction": "prediction", "hipotez": "hypothesis",
        "hypothesis": "hypothesis", "sonuç": "result", "result": "result"}
_WORD = "|".join(KIND)
# a marker opens a line ("**Prediction [t1]:** ..."), or, carrying a [key], sits anywhere in it ("The run is done.
# Result [t1]: 41"); an unkeyed one inside a sentence is prose
MARK = re.compile(rf"^(?:(?!\n)[\W_])*(?P<w1>{_WORD})\*{{0,3}}\s*(?:\[(?P<k1>[^\]\n]{{1,24}})\]\s*)?(?:\*{{1,3}}\s*)?:\s*\*{{0,3}}"
                  rf"|(?<![\w`])(?P<w2>{_WORD})\s*\[(?P<k2>[^\]\n]{{1,24}})\]\s*:", re.I | re.M)
IN_DESC = re.compile(r"(?:öngörü|beklenti|prediction|expected|expectation)\s*(?:\[([^\]]{1,24})\])?\s*:\s*(.+)",
                     re.I)
# an older job's result, to the end of its sentence: "Result [t1]: 53.5 (prediction: 48-52). Push it"
RESULT = re.compile(r"\b(?:result|sonuç)\s*\[[^\]\n]*\]\s*:(?:(?![.;!?]\s|\n).)*", re.I)
READ = 2000  # of a result line: more than anyone writes in one, and little enough for every pattern here
REMIND_DAYS = 2  # an open prediction older than this is not brought back any more
CLOCK = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")  # "22:00"; "22.00" would swallow decimals like 1.25
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b")
# a version or a list ("col 0.1.0", "v2.1.308", "steps 1,2,3") is no quantity, and float() cannot read it; a
# thousands grouping ("1.234.567") is one
SERIES = re.compile(r"(?<![\w@.,])v?\d+([.,])\d+(?:\1\d+)+(?![.,]?\d)", re.I)
# waits, watchers and servers run in the background too, but they have no result to predict
NOT_A_JOB = re.compile(r"\bsleep\b|Start-Sleep|^\s*(?:until|while)\b|tail\s+-f|-Wait\b|http\.server|"
                       r"\b(?:npm|pnpm|yarn|bun)\b[^|;&\n]*?\s(?:run\s+)?(?:dev|preview|start|serve)(?=\s|$)|\bvite\b|"
                       r"expo start|\bserve\b|\b(?:uvicorn|gunicorn|jupyter|tensorboard|ngrok)\b|flask\s+run|"
                       r"docker(?:-compose|\s+compose)\s+up|bek[cç]i|bekle|watch|monitor", re.I)
_GIT = r"\bgit\b(?:\s+-[Cc]\s+\S+|\s+--?[\w.-]+(?:=\S+)?)*\s+"
# steps that cannot be taken back or that reach the outside world; they need a prediction even in the foreground
IRREVERSIBLE = re.compile(
    rf"{_GIT}push\b(?![^|;&\n]*--dry-run)|{_GIT}reset\s+--hard\b|{_GIT}clean\s+-\w*f|"
    r"\bgh\s+(?:release\s+create|pr\s+merge|repo\s+delete)\b|"
    r"\b(?:npm|pnpm|cargo|poetry)\s+publish\b(?![^|;&\n]*--dry-run)|\byarn\s+npm\s+publish\b|\btwine\s+upload\b|"
    r"\bdocker\s+push\b|\bterraform\s+(?:apply|destroy)\b|\bkubectl\s+(?:apply|delete)\b(?![^|;&\n]*--dry-run)|"
    r"\bfirebase\s+deploy\b|\bvercel\b[^|;&\n]*--prod|\bnetlify\s+deploy\b[^|;&\n]*--prod|\bgh-pages\s+-\w*d\b|"
    r"\bkaggle\s+(?:competitions\s+submit|kernels\s+push|datasets\s+(?:create|version))\b", re.I)
STOP = {"sonuç", "öngörü", "beklenti", "ortalama", "için", "ile", "olarak", "kadar", "sonra", "önce", "arası",
        "civarı", "yaklaşık", "result", "prediction", "the", "and", "with", "for", "from", "about", "than", "that",
        "this", "was", "were", "are", "will"}
# a quantity is compared like with like: a time with a time (in seconds), a percentage with a percentage, a count
# with a count of the same thing; "4-9 min" against "168 s" once produced a rule that was 60 times wrong
TIME_UNIT = {"ms": 0.001, "milisaniye": 0.001, "s": 1, "sn": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1,
             "saniye": 1, "min": 60, "mins": 60, "minute": 60, "minutes": 60, "dk": 60, "dakika": 60, "h": 3600,
             "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600, "sa": 3600, "saat": 3600, "day": 86400,
             "days": 86400, "gün": 86400}
INFLECTED = re.compile(r"(?:mili)?saniye|dakika|saat")  # "8 dakikada", "90 saniyelik": the unit with a Turkish ending
DURATION = re.compile(rf"~\s*({NUM})\s*({'|'.join(sorted(TIME_UNIT, key=len, reverse=True))})\b", re.I)
QTY = re.compile(rf"(?P<apx>[~≈]\s*)?(?P<p1>%\s*)?(?P<apx2>[~≈]\s*)?(?P<a>{NUM})(?:\s*(?:–|—|-|ile|ila|to)\s*(?P<b>{NUM}))?"
                 rf"(?:\s*/\s*\d+)?(?P<p2>\s*%)?(?:'[^\W\d_]+)?(?:\s*(?P<word>[^\W\d_]+))?", re.I)
WITHIN = re.compile(r"^\s*(?:'?[^\W\d_]*\s+)?(?:içinde|altında|altı|veya az|en çok|or less|or fewer|at most)\b", re.I)
AT_MOST = re.compile(r"(?:en çok|en fazla|at most|no more than|(?<!no )less than|fewer than|below|within|under|≤|<=)\s*$", re.I)
AT_LEAST = re.compile(r"(?:en az|en düşük|at least|no less than|more than|above|≥|>=)\s*$", re.I)
BETWEEN = re.compile(rf"\bbetween\s+({NUM})\s+and\s+({NUM})", re.I)
CODES = {"exit", "code", "status", "http", "kodu"}  # "exit 0" counts nothing
LINKS = {"after", "in", "over", "on", "at"}  # "0.84 after 31 min": the word that follows the number does not name it
OR_MORE = re.compile(r"\s*(?:ve üstü|ve üzeri|üstünde|veya fazla|or more|and up|\+)", re.I)
# "(the 35-45 min prediction missed)" repeats the forecast inside a result; it is not an observation
ECHO = re.compile(r"\([^)]*(?:öngörü|tahmin|beklenti|predict|forecast|expected)[^)]*\)", re.I)
# and so does "expected 34 files, got 30" without one, where another number takes its place (_first_hand); "34 files, as
# expected", "3 expected failures" and "the expected 34 files, 3 min" are observations
_SOME = rf"(?:[~≈]\s?)?(?:%\s?)?{NUM}(?:\s*(?:–|—|-|to)\s*{NUM})?(?:\s*%)?"
AGAIN = re.compile(rf"(?<!as )\b(?:expected|predicted|beklenen|öngörülen)\s*:?\s+{_SOME}(?:\s+[^\W\d_]+)?|"
                   rf"{_SOME}(?:\s+[^\W\d_]+)?\s+(?:(?:expected|predicted)(?=\s*(?:[,;.:–—]|$|(?:but|and|got)\b))|"
                   r"bekleniyordu|beklenmişti|öngörülmüştü)", re.I)
# how long the job takes, not what it shows: minutes and hours, or a bracket with nothing but a duration ("(~40 s)"). Seconds
# are mostly the thing measured: counted as the job's, they hid 8 real misses in two months of the setup COL comes from, a
# page that opened in 2.66 s against a goal of 2.5 among them. So are days ("logs kept 14 days")
JOB_BEFORE = re.compile(r"\(\s*(?:yaklaşık|tahminen|en çok|toplam|about|around|roughly|at most|[~≈<≤])?\s*$", re.I)
JOB_AFTER = re.compile(r"\s*(?:sürer|içinde|civarı|in all|total)?\s*\)", re.I)
IN_TIME = re.compile(r"süre(?:si)?", re.I)  # "süre 300": a duration without a unit
# the verdict a result line gives itself, and what stands around one that judges the line: "(held)", "; the prediction
# missed by 3". "2 missed", "3 results missed", "missed: none", "held 5 locks" and "34 dosya tuttu" count or describe
SAYS = re.compile(r"\b(?:(?P<held>held|tuttu)|(?P<missed>missed|did(?: not|n['’]t) hold|tutmadı)|not comparable|"
                  r"(?:can(?:not|['’]t)|could(?: not|n['’]t)) be compared|karşılaştırılama[zd]\w*)\b", re.I)
# a colon needs a number or the forecast before it: "36 files: held", "prediction: missed", not "deadline: missed"
SAYS_BEFORE = re.compile(r"(?:^|[(\[,.;!?*–—→]|\s-|(?<!\w)\d\S{0,9}(?:\s[^\W\d_]{1,20})?:|(?<!\d )\b(?:and|but|so|it|both|all|"
                         r"(?:results?|predictions?|forecasts?|estimates?|expectations?|hypothesis|range|verdict|sonuç|"
                         r"öngörü\w*|tahmin\w*|beklenti\w*|hipotez\w*|aralık|hüküm):?|ve|ama|yani|ikisi|hepsi))"
                         r"(?:\s+(?:has|was|is|clearly|also|again|da|de|yine))?\s*$", re.I)
SAYS_AFTER = re.compile(r"(?:$|[)\],.;!?*–—→]|-\s|by\s+[~≈]?\d|(?:because|but|again|ama|çünkü|yine|"
                        r"the\s+(?:range|prediction|forecast|estimate))\b)", re.I)


def num(s: str, tr: bool = False) -> float:
    """A written number as a value; of one nobody could mean ("0.5,0.7", "0.1,0.2,0.3") its first part, so that one odd
    figure costs neither its line nor the gate."""
    try:
        return _num(s, tr)
    except ValueError:
        m = re.search(r"-?\d+(?:[.,]\d+)?", s)
        return _num(m.group(0), tr) if m else 0.0


def _num(s: str, tr: bool = False) -> float:
    """A written number as a value. With both marks the last one is the decimal mark ('1.234,5', '1,234.5'). One mark
    that repeats, or that every group after it follows with exactly three digits, groups thousands in the writer's
    convention: Turkish with dots ('51.713' is 51713), English with commas ('1,234' is 1234); otherwise it is the
    decimal mark ('49,88' and '49.88' are both 49.88)."""
    s = s.strip()
    sign, s = (-1.0, s[1:]) if s.startswith("-") else (1.0, s)
    if "," in s and "." in s:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if dec == "," else ",", "").replace(",", ".")
    elif "," in s or "." in s:
        mark = "," if "," in s else "."
        parts = s.split(mark)
        grouped = all(len(p) == 3 for p in parts[1:]) and (len(parts) > 2 or mark == ("." if tr else ","))
        s = s.replace(mark, "") if grouped else s.replace(",", ".")
    return sign * float(s)


def _plain(text: str) -> str:
    text = SERIES.sub(lambda m: m.group(0) if all(len(p) == 3 for p in re.split(r"[.,]", m.group(0))[1:]) else " ",
                      text)
    return BETWEEN.sub(r"\1-\2", CLOCK.sub(" ", DATE.sub(" ", text)))


def _unit(word: str):
    """The seconds in one of a time unit, or None for any other word."""
    m = INFLECTED.match(word)
    return TIME_UNIT.get(word) or (TIME_UNIT[m.group(0)] if m else None)


def expectation(text: str, tr: bool = False) -> tuple:
    """(low, high) a prediction allows overall, or (None, None) when it names no number. The '(~<time>)' that says
    when the result is due is not the value: '41 passed (~1 sec)' expects 41."""
    s = re.sub(r"\(\s*~[^)]*\)", " ", _plain(text))
    ranges = re.findall(rf"({NUM})\s*(?:–|—|-|ile|ila|to)\s*({NUM})", s)
    if ranges:  # the last one: the subject ("v1.1", "3 runs") comes before the expected value
        a, b = num(ranges[-1][0], tr), num(ranges[-1][1], tr)
        return min(a, b), max(a, b)
    m = re.search(rf"(?:en az|en düşük|at least|≥|>=|>)\s*%?\s*({NUM})"
                  rf"|({NUM})\s*(?:ve üstü|ve üzeri|veya fazla|or more)", s, re.I)
    if m:
        return num(m.group(1) or m.group(2), tr), float("inf")
    m = re.search(rf"(?:en çok|en fazla|at most|≤|<=|<)\s*%?\s*({NUM})|({NUM})\s*(?:ve altı|veya az|or less|or fewer)",
                  s, re.I)
    if m:
        return float("-inf"), num(m.group(1) or m.group(2), tr)
    found = re.findall(NUM, s)
    if found:  # one value: the last number, allowing 10%
        v = num(found[-1], tr)
        return v - abs(v) * 0.1, v + abs(v) * 0.1
    return None, None


def quantities(text: str, expected: bool, tr: bool = False) -> list:
    """The numbers of a line with what they measure: kind 'time' (in seconds), '%', or a count labelled by the word
    after it; `name` is the word before, which pairs percentages and durations ("test-id %40-70")."""
    s = ECHO.sub(" ", _plain(" ".join(text.split())))  # one blank is enough, and keeps the patterns quick
    said_again = [] if expected else [m.span() for m in AGAIN.finditer(s)]
    out = []
    for m in QTY.finditer(s):
        a, b, word = num(m.group("a"), tr), m.group("b"), (m.group("word") or "").lower()
        low, high = (min(a, num(b, tr)), max(a, num(b, tr))) if b else (a, a)
        before = re.findall(r"[^\W\d_]+", s[:m.start()].lower())
        near = re.findall(r"[^\W\d_]+", s[max(0, m.start() - 30):m.start()].lower())
        unit = _unit(word)
        if unit:
            kind, label, low, high = "time", "time", low * unit, high * unit
        elif m.group("p1") or m.group("p2"):
            kind, label = "%", "%"
        else:
            named = word if word not in LINKS or not before else before[-1]
            kind, label = "count", "times" if word == "time" else named or (before[-1] if before else "")
            if IN_TIME.fullmatch(label):
                label = "time"
        if expected and not b:
            rest, head = s[m.end():], s[:m.start()]
            if m.group("apx") or m.group("apx2") or re.search(r"(?:yaklaşık|civarı|about|around|roughly)\s*$", head, re.I):
                low, high = low - abs(low) * 0.1, high + abs(high) * 0.1
            elif WITHIN.search(rest) or AT_MOST.search(head):
                low = float("-inf")
            elif AT_LEAST.search(head) or OR_MORE.match(rest):
                high = float("inf")
            elif not float(a).is_integer() or abs(a) > 1000:
                low, high = low - abs(low) * 0.1, high + abs(high) * 0.1
        job = label == "time" and (60 <= (unit or 60) <= 3600
                                   or bool(JOB_BEFORE.search(s[:m.start()]) and JOB_AFTER.match(s, m.end())))
        label = label[:5 if label.startswith("time") else 4]  # "5 times" and "3 timeouts" are no "time"
        out.append({"kind": kind, "label": label, "low": low, "high": high, "written": m.group("a"),
                    "name": near[-1] if near else "", "job": job, "noun": bool(word) and word not in LINKS,
                    "again": any(i <= m.start("a") < j for i, j in said_again)})
    return _first_hand(out)


def _first_hand(found: list) -> list:
    """Without the numbers that only repeat the forecast: those with another of the same kind and thing beside them,
    which in "expected 34 files, got 30" is named by the one it replaces."""
    out = []
    for q in found:
        new = next((o for o in found if q["again"] and not o["again"] and o["kind"] == q["kind"] and o["name"] not in CODES
                    and (not (o["noun"] and q["noun"]) or o["label"][:3] == q["label"][:3])), None)
        if new is None:
            out.append(q)
        elif q["noun"] and not new["noun"]:
            new["label"] = q["label"]
    return out


def _deciding(details: list) -> list:
    """The pairs the verdict rests on: the job's own duration only where nothing else was compared. In two weeks of the setup COL
    comes from, 38 of 143 misses had failed on their duration alone, 32 of them because the job was done sooner than
    the "(~3 min)" beside the forecast."""
    return [d for d in details if not d.get("job")] or details


def _stated(text: str, details: list) -> str:
    """The verdict the result line states itself, or "" when it states none or says more than one of the words. One
    right after a duration ("34 files, 3 min (missed, faster)") speaks of the duration, which decides nothing beside
    another pair."""
    said, whole, jobs = set(), False, {d["written"] for d in details if d.get("job")}
    for m in SAYS.finditer(text):
        said.add("held" if m.group("held") else "missed" if m.group("missed") else "not comparable")
        if SAYS_BEFORE.search(text[:m.start()]) and SAYS_AFTER.match(text[m.end():].lstrip()):
            before = quantities(text[:m.start()], False)
            last = before[-1] if before else {}  # "34 files, 55 s (missed)" answers "34 files (~40 s)"
            whole = whole or not (_deciding(details) != details and (
                last.get("job") or last.get("label") == "time" and last["written"] in jobs))
    return said.pop() if whole and len(said) == 1 else ""


def compare(prediction: str, result: str, tr: bool = False) -> tuple:
    """(verdict, details). Every expected quantity that has a like-for-like observation is checked, and the
    prediction held only if all that decide (_deciding) held. Percentages and durations pair first by the word before
    them, then in the order written; an observation is used once. Without any such pair: 'not comparable', never a
    guess."""
    exp, obs = quantities(prediction, True, tr), quantities(result, False, tr)

    def fits(e, o):  # three letters keep the stem across tenses: "geçer" and "geçti", "passes" and "passed"
        return o["kind"] == e["kind"] and (e["kind"] in ("time", "%") or e["label"][:3] == o["label"][:3])

    paired, used = {}, set()
    for named in (True, False):
        for k, e in enumerate(exp):
            # a count is named by its own label already ("227 segments"); the word before is for % and durations
            i = next((i for i, o in enumerate(obs) if k not in paired and i not in used and fits(e, o)
                      and (not named or (e["kind"] != "count" and e["name"] and e["name"] == o["name"]))), None)
            if i is not None:
                paired[k] = i
                used.add(i)
    pairs = [(exp[k], obs[i]) for k, i in sorted(paired.items())]
    if not pairs and len(exp) == 1 and [o for o in obs if o["kind"] == exp[0]["kind"]]:
        pairs = [(exp[0], next(o for o in obs if o["kind"] == exp[0]["kind"]))]  # one number each: compare them
    details = []
    for e, o in pairs:
        v = o["low"]
        held = e["low"] <= v <= e["high"]
        details.append({"label": e["label"], "expected": [e["low"], e["high"]], "observed": v, "written": o["written"],
                        "held": held, **({"name": e["name"]} if e["kind"] == "%" and e["name"] else {}),
                        **({"job": True} if e["job"] else {}),
                        **({} if held else {"direction": "low" if v < e["low"] else "high"})})
    if not details:
        return "not comparable", []
    return ("held" if all(d["held"] for d in _deciding(details)) else "missed"), details


def _due(text: str, at: datetime) -> str | None:
    """When the result should be in: a clock time in this machine's time zone ("~22:00"), else a duration ("~2 min")
    after the prediction."""
    m = CLOCK.search(text)
    if m:
        local = at.astimezone()
        due = local.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
        return common.iso(due if due >= local else due + timedelta(days=1))
    m = DURATION.search(text)
    if m:
        return common.iso(at + timedelta(seconds=num(m.group(1)) * TIME_UNIT[m.group(2).lower()]))
    return None


def rows() -> list:
    return common.read_log(LEDGER[:-6])


def _append(record: dict) -> None:
    common.DATA.mkdir(parents=True, exist_ok=True)
    with open(common.DATA / LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": common.now(), **record}, ensure_ascii=False) + "\n")


def open_predictions(session: str, ledger: list | None = None) -> list:
    ledger = rows() if ledger is None else ledger
    closed = {r.get("key") for r in ledger if r.get("type") == "result" and r.get("session") == session}
    return [r for r in ledger if r.get("type") == "prediction" and r.get("session") == session
            and r.get("key") not in closed]


def _words(text: str) -> set:
    return {w for w in re.findall(r"[^\W\d_]{3,}", text.lower()) if w not in STOP}


def record_prediction(session: str, cwd: str, key: str, body: str, source: str, ledger: list,
                      kind: str = "prediction", lang: str = "en", ts: float = 0) -> None:
    """`ts`: when it was written, for one that waited beside the ledger (set_aside)."""
    text = body.strip()[:300]
    mine = [r for r in ledger if r.get("type") == "prediction" and r.get("session") == session]
    waiting = {r.get("key") for r in open_predictions(session, ledger)}
    if source == "command" and kind == "prediction" and not ts:  # met, though its result waits for the next Stop
        for r in held(session)[0]:
            met = _open_for(r["key"], r["ts"], mine) if r["word"] == "result" else None
            waiting.discard(met and met.get("key"))
    # a message that names an open prediction restates it ("I retried with `Prediction [check]: 41 passed`")
    named = (key or "").strip().lower()
    same = [r for r in mine if r.get("text") == text and named in ("", str(r.get("base") or r.get("key")).lower())]
    # a turn is read again and a refused command written again; the same job begun once more is a new prediction
    if any(source == "message" or r.get("key") in waiting for r in same) or (
            source == "message" and (key or "").strip() in waiting):
        return
    key, base = (key or "").strip() or f"P{len(mine) + 1}", None
    if any(r.get("key") == key for r in mine):  # a reused key starts a new prediction
        key, base = f"{key}-{len(mine) + 1}", key
    low, high = expectation(body, lang == "tr")
    written = ts or time.time()
    at = datetime.fromtimestamp(written, timezone.utc)
    rec = {"type": "prediction", "kind": kind, "session": session, "cwd": cwd, "key": key, "text": text,
           "low": low, "high": high, "due": _due(body, at), "source": source, "lang": lang, "ts": written}
    if ts:
        rec.update(at=common.iso(at), aside=True)
    if base:
        rec["base"] = base
    _append(rec)
    ledger.append(rec)


def set_aside(session: str, cwd: str, found: list, lang: str = "en") -> None:
    """Keep the predictions of a command that needs none (one in the foreground, or a wait) until a result names their
    key. In two weeks of the setup COL comes from, 1,007 of 2,028 predictions stood on such commands and were dropped,
    and 436 results with them. 585 never got a result: until one comes, they stay out of the ledger, the open pile and
    the reminders. Each in a file of its own, since two hooks may write at once: of 1,000 rows that five processes
    appended to one file together, Windows kept 822 to 860. They go with the other state files (common.prune_state)."""
    folder = common.DATA / "state"
    folder.mkdir(parents=True, exist_ok=True)
    for key, body in {key.strip().lower(): (key, body) for key, body in found}.values():  # said twice, the last one
        row = {"ts": time.time(), "cwd": cwd, "lang": lang, "key": key, "body": body[:300]}
        file = folder / f"foretold-{_safe(session)}.{_safe(key.lower())}.{uuid.uuid4().hex[:12]}.json"
        file.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8", errors="replace")


def _fetch(session: str, key: str, ts: float, ledger: list) -> None:
    """Write the newest prediction kept aside under this key into the ledger, unless the ledger knows a later one: that
    is the one this result speaks of, and one fetched before has met its result."""
    mine = [r for r in ledger if r.get("type") == "prediction" and r.get("session") == session]
    known, newest = (_open_for(key, ts, mine) or {}).get("ts") or 0, None
    for f in (common.DATA / "state").glob(f"foretold-{_safe(session)}.{_safe(key)}.*"):
        try:
            r = json.loads(f.read_text(encoding="utf-8", errors="replace"))
            if r["key"].strip().lower() == key and known < r["ts"] <= (ts or time.time()):
                known, newest = r["ts"], r
        except (OSError, ValueError, KeyError, TypeError, AttributeError):  # cut short while it was written
            continue
    if newest:
        record_prediction(session, newest["cwd"], newest["key"], newest["body"], "command", ledger, "prediction",
                          newest["lang"], newest["ts"])


def record_result(session: str, cwd: str, key: str, body: str, results, ledger: list, lang: str = "en",
                  ts: float = 0, after: float = 0) -> None:
    """`ts`: when a command wrote it. `after`: when a command wrote these very words before; they speak of a new run only
    where a prediction was made since, and are a refused command written again where none was."""
    body = body[:READ]
    k = (key or "").strip().lower()
    if k:
        _fetch(session, k, ts, ledger)
    candidates = open_predictions(session, ledger)
    if not candidates:
        return
    target = _open_for(k, ts, candidates)
    if target is None and not k:  # an unkeyed result names its prediction by the words they share
        words = _words(body)
        best = max(candidates, key=lambda p: len(_words(p["text"]) & words))
        target = best if _words(best["text"]) & words else None
    if target is None or after and (target.get("ts") or 0) <= after:
        return
    verdict, details = compare(target["text"], body, (target.get("lang") or lang) == "tr")
    said, computed = _stated(body[:300], details), verdict  # as much of the line as the row keeps
    if details and said and said != computed:  # the numbers or the words are wrong, and nothing here tells which
        verdict = "contradicted"
    decide = _deciding(details)
    first = next((d for d in decide if not d["held"]), decide[0] if decide else {})
    written = first.get("written")
    seen = results() if callable(results) else results
    grounded = bool(written) and any(v in seen for v in {written, written.replace(",", "."), written.replace(".", ",")})
    rec = {"type": "result", "kind": target.get("kind", "prediction"), "session": session, "cwd": cwd,
           "key": target["key"], "wrote": key, "text": body.strip()[:300], "observed": first.get("observed"), "verdict": verdict,
           "grounded": grounded, "expected": first.get("expected", [None, None]), "prediction": target["text"],
           "details": details, **({"ts": ts} if ts else {})}
    if verdict == "missed":
        rec["direction"] = {"label": first["label"], "way": first["direction"]}
    if verdict == "contradicted":
        rec.update(said=said, computed=computed)
    _append(rec)
    ledger.append(rec)


def marks(text: str) -> list:
    """(kind, key, body) of every marker; a body runs to the end of its line or to the next marker in it. A marker
    inside inline code is quoted, not written: "I'll write `Result [t1]: <observed>`" closes nothing."""
    found = list(MARK.finditer(text))
    out = []
    for i, m in enumerate(found):
        word = m.start("w1") if m.group("w1") else m.start("w2")
        if text[text.rfind("\n", 0, word) + 1: word].count("`") % 2:
            continue
        end = text.find("\n", m.end())
        end = len(text) if end < 0 else end
        if i + 1 < len(found) and found[i + 1].start() < end:
            end = found[i + 1].start()
        body = text[m.end():end].strip().strip("*").strip()
        if body:
            word = (m.group("w1") or m.group("w2")).replace("İ", "i").lower()
            out.append((KIND[word], m.group("k1") or m.group("k2"), body))
    return out


def _safe(name: str) -> str:
    """What of a session id or a key can stand in a file name and in a glob."""
    return re.sub(r"[^0-9A-Za-z-]", "", name)[:80]


def _waiting(session: str) -> list:
    """The files hold() left for this session, oldest first."""
    return sorted((common.DATA / "state").glob(f"results-{_safe(session)}.*.jsonl"))


def hold(session: str, description) -> None:
    """The results and rival explanations a command's description carries, kept until the next Stop compares them. They
    belong there and not in the reply: in a month of real use 207 of 532 replies ended in "Result [key]" lines the reader
    could make nothing of. Taken
    when the command starts, so that a subagent's result and one in a turn the user cuts short count too; each in a file
    of its own, since two hooks may write at once. A result without a number ("still running") closes nothing; neither
    does one whose prediction stands before it in the same description. "Result [t]: 41 passed. Prediction [t]: 45 passed"
    closes the last round and opens the next."""
    if not isinstance(description, str) or "[" not in description:
        return
    found = marks(description)
    new, out = set(), []
    for word, key, body in found:
        if word == "prediction":
            new.add(str(key).lower())
        elif key and re.search(r"\d", body) and key.lower() not in new:
            out.append({"at": common.now(), "ts": time.time(), "word": word, "key": key, "body": body[:300]})
    if out:
        file = common.DATA / "state" / f"results-{_safe(session)}.{time.time_ns()}-{uuid.uuid4().hex[:8]}.jsonl"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8", errors="replace")


def held(session: str) -> tuple:
    """(what hold() kept, the files it stands in), oldest first: the files go once the rows are in the ledger, so that a
    Stop that dies in between loses nothing."""
    out, files = [], _waiting(session)
    for f in files:
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").split("\n")  # U+2028 in a body ends no row
        except OSError:
            continue
        for line in lines:
            try:
                r = json.loads(line)
                out.append({"word": r["word"], "key": str(r["key"]), "body": r["body"].strip(), "ts": float(r.get("ts") or 0)})
            except (ValueError, KeyError, TypeError, AttributeError):  # cut short while it was written
                continue
    return out, files


def _same(key, body: str) -> tuple:
    """What makes two result lines one: a command written again may end in another mark."""
    return str(key or "").strip().lower(), body.strip()[:300].rstrip(".;,) ")


def _when(row: dict) -> float:
    """When a result was written: by its command, or for one from a message the Stop that read it."""
    try:
        return float(row.get("ts") or datetime.fromisoformat(row["at"].replace("Z", "+00:00")).timestamp())
    except (KeyError, ValueError, TypeError, AttributeError):
        return 0.0


def _drop(files: list) -> None:
    for f in files:
        try:
            f.unlink()
        except OSError:  # held by a scanner: its rows are in the ledger and will be known there
            pass


def _open_for(key: str, ts, candidates: list):
    """The newest open prediction of that key, a reused one ("tests-2", whose base is "tests") included. `ts` is when a
    command wrote the result: a prediction another command made after that waits for its own."""
    k = str(key or "").strip().lower()
    same = [p for p in candidates if k and k in (str(p.get("key", "")).lower(), str(p.get("base") or "").lower())
            and not (ts and p.get("ts") and p.get("source") == "command" and p["ts"] > ts)]
    return sorted(same, key=lambda p: p.get("ts") or 0)[-1] if same else None  # one fetched late stands after younger ones


def update(session: str, cwd: str, texts: list, results, lang: str = "en") -> None:
    """Record the results the commands carried, then the predictions and the results written in this turn's messages. A
    turn is read again at every stop, so what is already in the ledger is skipped."""
    found = marks("\n".join(x for x in texts if x))
    kept, files = held(session)
    if not found and not files:
        return
    ledger = rows()

    def each(record, *args) -> bool:  # one line that cannot be read loses only itself; True when the disk refused it
        try:
            record(*args)
        except Exception as e:
            common.log_error(e)
            return isinstance(e, OSError)
        return False

    for kind, key, body in found:
        if kind != "result" and re.search(r"\d", body):
            each(record_prediction, session, cwd, key, body, "message", ledger, kind, lang)
    # rival hypotheses share one observed value, so a repeat is the same key with the same text, not the text alone
    mine = [r for r in ledger if r.get("type") == "result" and r.get("session") == session]
    seen = {(str(r.get("wrote") or r.get("key")).strip().lower(), r.get("text")) for r in mine}
    last = {}  # when a command last wrote these words
    for r in mine:
        same = _same(r.get("wrote") or r.get("key"), str(r.get("text")))
        last[same] = max(_when(r), last.get(same, 0))
    refused = False
    for r in kept:  # after the message's predictions: a hypothesis may stand there and its result in a command
        same = _same(r["key"], r["body"])
        if r["word"] != "result":
            refused |= each(record_prediction, session, cwd, r["key"], r["body"], "command", ledger, r["word"], lang)
        elif same not in last or r["ts"] > last[same]:  # else a Stop that died entered it
            seen.add((same[0], r["body"][:300]))
            refused |= each(record_result, session, cwd, r["key"], r["body"], results, ledger, lang, r["ts"],
                            last.get(same, 0))
            last[same] = r["ts"]
    if not refused:  # what the disk did not take is tried again at the next Stop
        _drop(files)
    for kind, key, body in found:
        k, text = (key or "").strip().lower(), body.strip()[:300]
        # a plain "Result:" heading is not a result: it needs a number or a key that names the prediction
        if kind != "result" or not (k or re.search(r"\d", text)):
            continue
        if (k, text) in seen or (not k and any(x == text for _, x in seen)):
            continue
        seen.add((k, text))
        each(record_result, session, cwd, key, body, results, ledger, lang)


def _code_only(cmd: str) -> str:
    """The command without heredoc bodies, here-strings and quoted text: a commit message that mentions "git push"
    does not push."""
    cmd = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\s*\1\b", " ", cmd, flags=re.S)
    cmd = re.sub(r"@'.*?'@|@\".*?\"@", " ", cmd, flags=re.S)
    return re.sub(r"'[^'\n]*'|\"(?:\\.|[^\"\\\n])*\"", " ", cmd)


def gate(session: str, cwd: str, tool: str, inp: dict, lang: str = "en"):
    """The reason to refuse a background job, or a step that cannot be taken back, started without a measurable
    prediction; None lets it run and records the prediction, or keeps it aside where none was needed. The prediction
    goes in the description, so a subagent can meet the rule too."""
    if tool not in ("Bash", "PowerShell"):
        return None
    cmd, said = str(inp.get("command", "")), str(inp.get("description", ""))
    try:
        hold(session, said)
    except OSError as e:  # a result that cannot be kept must not open the gate
        common.log_error(e)
    final = IRREVERSIBLE.search(_code_only(cmd))
    wrote = [(key, body) for kind, key, body in marks(said) if kind == "prediction" and re.search(r"\d", body)]
    if not final and (not inp.get("run_in_background") or NOT_A_JOB.search(cmd)):
        try:
            named = [(key, body) for key, body in wrote if (key or "").strip()]
            if named:
                set_aside(session, cwd, named, lang)
        except OSError as e:  # one prediction less; the command needs none
            common.log_error(e)
        return None
    if not wrote:  # one without a [key] inside a sentence; an older job's result beside it is no prediction
        m = IN_DESC.search(RESULT.sub(" ", said))
        wrote = [(m.group(1), m.group(2))] if m and re.search(r"\d", m.group(2)) else []
    if wrote:
        ledger = rows()
        for key, body in wrote:
            record_prediction(session, cwd, key, body, "command", ledger, "prediction", lang)
        return None
    from col.keyscan import redact  # a command line can carry a key; the log keeps only its shape
    common.log("gate", {"session": session, "tool": tool, "kind": "final" if final else "job",
                        "command": redact(cmd)[:120]})
    return t(lang, "gate_final", step=" ".join(final.group(0).split())) if final else t(lang, "gate_job")


def reminder(session: str, state: dict, lang: str = "en") -> str:
    """This session's open predictions whose time has come (their due time passed, or 12 hours went by without one),
    each brought back twice at most, six hours apart: the first may meet a turn that runs no command. Only those of the last REMIND_DAYS, newest first: in the setup COL comes from, most open
    predictions of a week were older than two days, and the reminder walked through the dead ones while fresh ones
    waited."""
    now = datetime.now(timezone.utc)
    cutoff, fresh = common.iso(now - timedelta(hours=12)), common.iso(now - timedelta(days=REMIND_DAYS))
    told = state.get("reminded")
    told = told if isinstance(told, dict) else {k: ["", 2] for k in told or []}  # a list is from before 0.5.1
    again = common.iso(now - timedelta(hours=6))
    known = {str(r["key"]).lower() for r in held(session)[0] if r["word"] == "result"}  # its result waits for the next Stop
    ledger = rows()
    # said again on a command that needed none, and that one has its result: the older one is not asked for any more
    restated = {str(r.get("base") or r.get("key")).lower(): r.get("ts") or 0 for r in ledger
                if r.get("aside") and r.get("session") == session}
    late = [p for p in open_predictions(session, ledger) if told.get(p.get("key"), ["", 0])[1] < 2
            and not known & {str(p.get("key")).lower(), str(p.get("base") or "").lower()}
            and (p.get("ts") or 0) >= restated.get(str(p.get("base") or p.get("key")).lower(), 0)
            and told.get(p.get("key"), ["", 0])[0] < again
            and (p.get("due") or p.get("at", "")) >= fresh
            and ((p.get("due") or "9") <= common.iso(now) or (not p.get("due") and p.get("at", "") <= cutoff))]
    late = sorted(late, key=lambda p: p.get("due") or p.get("at", ""), reverse=True)[:3]
    if not late:
        return ""
    state["reminded"] = {**told, **{p["key"]: [common.iso(now), told.get(p["key"], ["", 0])[1] + 1] for p in late}}
    return "\n".join([t(lang, "due_head"), *(f"- [{p['key']}] {p['text'][:140]}" for p in late), t(lang, "due_tail")])


def _folder(path: str) -> str:
    return os.path.normcase(os.path.normpath(path)) if path else ""


def calibration(cwd: str, lang: str = "en", last: int = 50) -> str:
    """One line on how this folder's recent predictions turned out, once there are five to speak of."""
    here = _folder(cwd)
    done = [r for r in rows() if r.get("type") == "result" and r.get("kind") != "hypothesis"
            and r.get("verdict") in ("held", "missed") and here and _folder(r.get("cwd", "")) == here][-last:]
    if len(done) < 5:
        return ""
    held = sum(r["verdict"] == "held" for r in done)
    details = [d for r in done for d in r.get("details", [])]
    misses = [d for r in done for d in _deciding(r.get("details", [])) if not d.get("held")]
    line = t(lang, "calibration", held=held, n=len(done))
    if misses:
        line += t(lang, "calibration_misses", low=sum(d.get("direction") == "low" for d in misses),
                  high=sum(d.get("direction") == "high" for d in misses))
    timed = [d for d in details if d.get("label") == "time"]
    short = sum(d.get("direction") == "low" for d in timed if not d.get("held"))
    long_ = sum(d.get("direction") == "high" for d in timed if not d.get("held"))
    if short or long_:
        line += t(lang, "calibration_time", short=short, long=long_, timed=len(timed))
    return line
