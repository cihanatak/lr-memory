"""COL's hooks: what it does when a session starts, when the user writes, before a shell command, after a tool call
and when the assistant stops."""
from __future__ import annotations

import re

from col import claims, common, handover, inquiry, keyscan, outcome, predict, refute, screen
from col.text import t


def _deny(reason: str) -> None:
    common.emit({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                        "permissionDecisionReason": reason}})


def session_start(data: dict) -> None:
    """The rules, so the model can meet them before a block teaches them, and this folder's track record."""
    common.prune_state()
    sid, cwd = data.get("session_id", ""), data.get("cwd", "")
    lang = common.lang(stored=common.load_state(sid).get("lang", ""))
    lines = []
    if common.setting("predict") != "off":
        lines.append(t(lang, "rule_predict"))
        lines.append(predict.calibration(cwd, lang))
    if common.setting("claims") == "on":
        lines.append(t(lang, "rule_claims"))
        if common.setting("screen") == "on":
            lines.append(t(lang, "rule_screen"))
    text = "\n".join(x for x in lines if x)
    if text:
        common.emit({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}})


def prompt(data: dict) -> None:
    """The language the user writes in, for the blocks of this session; the predictions whose result is due; and what the
    independent reader found wrong in an earlier answer and did not wake the conversation for."""
    sid = data.get("session_id", "")
    if not sid:
        return
    state = common.load_state(sid)
    text = re.sub(r"<system-reminder>.*?</system-reminder>", "", str(data.get("prompt", "")), flags=re.S).strip()
    if text and not text.startswith(common.INJECTED):
        state["lang"] = common.lang(text, state.get("lang", ""))
    due = predict.reminder(sid, state, state.get("lang") or common.lang()) if common.setting("predict") != "off" else ""
    common.save_state(sid, state)
    found = ""
    own_words = common.user_text({"type": "user", "message": {"content": str(data.get("prompt", ""))}})
    if common.setting("refute", "off") == "on" and own_words and not own_words.startswith("Another Claude session"):
        try:
            found = refute.waiting(sid)
        except Exception as e:  # a broken note must not cost the reminder
            common.log_error(e)
    note = "\n\n".join(x for x in (found, due) if x)
    if note:
        common.emit({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}})


def pre_tool(data: dict) -> None:
    """A commit or a push that would carry a key is refused; so is a long job or an irreversible step that starts
    without a measurable prediction."""
    tool, inp = data.get("tool_name", ""), data.get("tool_input") or {}
    if tool not in ("Bash", "PowerShell") or not isinstance(inp, dict):
        return
    sid, cwd = data.get("session_id", ""), data.get("cwd", "")
    lang = common.lang(stored=common.load_state(sid).get("lang", ""))
    if common.setting("secrets") != "off":
        try:
            reason = keyscan.gate(sid, tool, inp, cwd, lang)
        except Exception as e:  # a broken scan must not stop the user's work
            common.log_error(e)
            reason = None
        if reason:
            _deny(reason)
            return
    if common.setting("predict") != "off":
        reason = predict.gate(sid, cwd, tool, inp, lang)
        if reason:
            _deny(reason)


def _unseen(data: dict, turn: dict, state: dict, cwd: str, path) -> str:
    """The interface files a message hands over while nobody has looked at the screen since they changed, by name; ''
    when there is nothing to ask. Not asked while a subagent still works (that stop is a word on the way), when the
    user said not to look, or of what changed before a message that says nobody did."""
    if any(c.get("image") and screen.looked(c) for c in turn["calls"]):
        state["screen_seen"] = True
    final = turn["final"]
    if (any(isinstance(b, dict) and b.get("status") == "running" and re.search("agent|workflow", str(b.get("type")))
            for b in data.get("background_tasks") or [])
            or handover.declined(turn["user"]) or handover.told(final) or not handover.hands_over(final)):
        return ""
    late = screen.unseen(turn, cwd, str(path))
    said = max((screen.epoch(at) for at, x in zip(turn["said_at"], turn["said"]) if handover.told(x)), default=0.0) if late else 0
    return screen.names(p for p, m in late.items() if m > said)


def _judged(pending: dict, turn: dict) -> tuple:
    """How the answer took the last block. A look at the screen, or saying there was none, is what a screen block asks."""
    said = turn["after_hook"]
    if pending.get("kind") == "screen":
        if screen.last_look(turn) >= screen.epoch(pending.get("blocked_at", "")):
            return "right", "looked"
        cue = handover.told("\n".join(said))
        if cue:
            return "right", cue
    return outcome.label(said)


def stop(data: dict) -> None:
    """The turn's predictions and results go to the ledger; the final message's claims are checked, and a false one
    blocks the stop, at most twice a turn. An interface that changed and was not looked at is asked about on its own
    count (screen.may_ask), so that it cannot use up the blocks of a false claim. A block is labelled right or wrong at
    the next stop, from the answer."""
    sid, cwd = data.get("session_id", ""), data.get("cwd", "")
    path = common.resolve(data.get("transcript_path", ""), sid)
    if not path:
        return
    turn = common.turn(path)
    if not turn["final"]:
        return
    state = common.load_state(sid)
    lang = common.lang(turn["user"], state.get("lang", ""))
    pending = state.pop("pending", None)
    if pending:  # the previous block, judged by what the assistant said in answer to it
        label, cue = _judged(pending, turn) if state.get("turn") == turn["user_at"] else outcome.label([])
        common.log("outcomes", {"session": sid, **pending, "label": label, "cue": cue[:120]})
    if state.get("turn") != turn["user_at"]:
        state.update({"turn": turn["user_at"], "blocks": 0})
    cache = {}

    def results() -> str:  # read once, and only when a claim or a result needs it
        if "text" not in cache:
            cache["text"] = common.results_text(path)
        return cache["text"]

    try:
        predict.update(sid, cwd, turn["said"], results, lang)
    except Exception as e:  # the ledger failing must not trap the session
        common.log_error(e)
    mode = common.setting("claims")
    problems = [] if mode == "off" else claims.check(turn["final"], turn, results, cwd, str(path.parent / "memory"),
                                                     lambda: common.timeline(path))
    unseen, look_mode = "", "off" if mode == "off" else common.setting("screen")
    if look_mode != "off":
        try:
            unseen = _unseen(data, turn, state, cwd, path)
        except Exception as e:  # a broken look at the disk must not cost the other checks
            common.log_error(e)
    ask = bool(unseen) and mode == look_mode == "on" and screen.may_ask(state, turn)
    held = bool(problems) and mode == "on" and state.get("blocks", 0) < 2
    lines = []
    if held:
        state["blocks"] = state.get("blocks", 0) + 1
        found = ("- " + t(lang, p["kind"], what=p["what"], n=p.get("n", ""), file=p.get("file", ""))
                 for p in problems)
        lines = [t(lang, "claims_head"), *found, t(lang, "claims_tail")]
    if ask:
        asked = state.get("screen_asked") or {}
        state["screen_asked"] = {"turn": turn["user_at"], "shown": screen.last_shown(turn),
                                 "times": asked.get("times", 1) + 1 if asked.get("turn") == turn["user_at"] else 1}
        lines.append(t(lang, "screen_ask", what=unseen))
    if unseen:
        problems = [*problems, {"kind": "screen", "what": unseen}]
    if mode != "off":
        common.log("checks", {"session": sid, "calls": len(turn["calls"]), "problems": problems, "blocked": held or ask,
                              "labels": len([m for m in predict.marks(turn["final"]) if m[1]])})
    if lines:
        first = problems[0] if held else problems[-1]
        state["pending"] = {"kind": first["kind"], "blocked_at": common.now(), "what": first["what"][:160]}
    common.save_state(sid, state)
    if lines:
        common.emit({"decision": "block", "reason": "\n".join(lines)})


def post_tool(data: dict) -> None:
    """After a tool call, failed or not: a fix that did not hold, or a failing test made quiet, is named at once."""
    if common.setting("inquiry") == "off":
        return
    event = str(data.get("hook_event_name", ""))
    note = inquiry.after_tool(data, event == "PostToolUseFailure")
    if note:
        common.emit({"hookSpecificOutput": {"hookEventName": event, "additionalContext": note}})


HANDLERS = {"SessionStart": session_start, "UserPromptSubmit": prompt, "PreToolUse": pre_tool,
            "PostToolUse": post_tool, "PostToolUseFailure": post_tool, "Stop": stop}


def run() -> int:
    """Entry point of every COL hook. It never fails the session: an error goes to errors.log and the hook exits 0."""
    try:
        data = common.read_input()
        handler = HANDLERS.get(str(data.get("hook_event_name", "")))
        if handler:
            handler(data)
    except Exception as e:
        common.log_error(e)
    return 0
