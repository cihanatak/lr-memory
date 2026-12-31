# Mind panel

[Türkçe](README.tr.md)

![The mind panel: a glass brain with one count for each part, what each part did so far, and the differences that were measured](../../assets/panel.png)

One local page for the Living Runtime layer on Claude Code: LR Memory (memory), COL (self-check) and scnc (finding causes). It answers one question: **is this of any use to me?** From top to bottom:

- **Where your work stands**, if you give the page a card: a command of your own that measures it when the page is made (see `cards` below). Without one the page begins with the next part.
- **What it did for you** in the last 7 days, 30 days, or since the start, one line per event with its text and the file it came from:
  - LR Memory: an answer found in the past, a rule or a fact written down from your words, a lesson written down after an event.
  - COL: a sentence its reader objected to (in the author's test 40 of 56 such objections were right), a claim without evidence that was stopped and turned out to be one, a screen nobody had looked at, a key kept out of a commit.
  - scnc: a cause an experiment ruled out, and a check that passed after COL had asked for another cause because a fix did not hold. How often it asked stands below, as a count.
  - Your own hooks, when they write these logs into a `data` folder, as the author's do: `promises` (brought back on the day or late), `resume` (work restarted after a usage limit), `ended` (scheduled runs that were not needed), `guard`, `brevity`, `language`.
- **Whether what it said was true**, when COL's reader runs in the background: how many answers it read, in how many a sentence misled, how many were caught in the draft (for hooks that have a draft read), and how many were not read. An answer nobody read is never counted as clean.
- **Whether a difference was measured**, with and without each part. These are the author's tests, labelled as such, the one that showed no difference included.
- **How often you corrected the assistant** per 100 messages, week by week, when nightly reports count `messages` and `corrections`. The author's do; LR Memory's do not, and the chart is then left out.
- **What does not work yet**, from your scorecard.
- Folded away at the bottom: the [13 aims](../../docs/AIMS.md), their yardsticks, every number and every source.

**Nothing on the page is sample data.** Every event names the file it came from, and every number in the folded part how it was computed. A source that is not there shows as "source missing". A number that was never measured shows as "not measured". A part that did nothing shows 0. An aim has a status only when you have written one, after a measurement, into a scorecard.

## Install and run

```
/plugin marketplace add cihanatak/lr-memory
/plugin install mind@living-runtime
```

Then, in Claude Code:

```
/mind:panel
```

From a shell, with the folder the plugin is installed in (or `plugins/mind` in a clone):

```bash
sh <plugin folder>/scripts/run.sh --open
```

It writes `~/.claude/mind/panel.html` and opens it. The first run reads every transcript and can take minutes; later runs read only what changed.

| Option | Meaning |
| --- | --- |
| `--open` | Open the page in the browser. |
| `--out FILE` | Where the page goes. |
| `--lang en\|tr` | The page's language; the page can also switch. |
| `--serve PORT` | Serve the page on `127.0.0.1:PORT`; the numbers refresh every minute. |
| `--scorecard FILE` | A scorecard to lay over the aims. |
| `--config FILE` | A config file instead of `~/.claude/mind/config.json`. |
| `--no-transcripts` | Skip the transcript scan. |
| `--json` | Print the collected data instead of writing the page. |

**Requirements:** Python 3.9 or newer on `PATH` as `python3`, `python` or `py`, and `sh`. It works without the other two plugins; their sources then show as missing.

## What it reads

- **COL's logs** (`~/.claude/col/*.jsonl`, or `COL_DATA`) and **LR Memory's folder** (`~/.claude/lr-memory`, or `LR_MEMORY_DATA`): rows per day, and the numbers their fields allow, such as turns checked, claims caught, predictions held and missed, keys stopped and rule reminders. Where a row is a help (a caught sentence, a promise brought back), its text goes on the page.
- **Episodes and the nightly pass's folder:** file names, counts, the times in its `state.json`, and from each nightly report the rules it wrote and, where it has them, how many messages and corrections it counted. The last finished pass and the last try stand apart, so a night that failed does not read as a pass.
- **Memory rules** (`~/.claude/projects/*/memory/*.md`): how many, of which type, how many carry a cue, how many were added each day, and the description of a rule a nightly pass wrote.
- **Transcripts** (`~/.claude/projects`, or `LR_MEMORY_TRANSCRIPTS`): sessions, compactions, context per call, shell failures and repeated failures, hypothesis lines, skill calls. Counts and times are kept, and the question and the answer of each recall, in a per-file cache at `~/.claude/mind/cache.json` (also inside a blind window, where the page does not show them).

The page is for you: it quotes your own rules, promises and answers. It loads nothing from the network and sends nothing. Paths are written from the home folder (`~/…`), so they do not carry your user name, but look at the list of events before you share a screenshot of it.

## The scorecard

On a fresh machine every aim shows as not measured. The page does not guess a status: you write one after you have measured something, in `~/.claude/mind/scorecard.json` (or `--scorecard FILE`):

```json
{
  "as_of": "2026-11-11",
  "source": "my own record, October",
  "aims": [
    {"id": 8, "status": "works",
     "yardstick": "Claims that do not hold: caught, and reaching me",
     "measured": "15 caught in 1,370 turns",
     "measured_on": "2026-11-11"}
  ]
}
```

`status` is one of `works`, `partial`, `fails`, `unused`, `unclear`, `unmeasured`. A text field may be one string or `{"en": …, "tr": …}`. The author's scorecard is [docs/scorecard.json](../../docs/scorecard.json).

## Configuration

`~/.claude/mind/config.json` (or `--config FILE`); every key is optional:

```json
{
  "lang": "en",
  "data": ["~/.claude/col", "~/.claude/lr-memory"],
  "episodes": "~/.claude/lr-memory/episodes",
  "sleep": "~/.claude/lr-memory/sleep",
  "transcripts": "~/.claude/projects",
  "memory": ["~/.claude/projects/my-project/memory"],
  "scorecard": "~/.claude/mind/scorecard.json",
  "outside": "~/.claude/col/outside.json",
  "exclude_logs": ["some_log"],
  "probe_rules": ["my-test-rule"],
  "idle_skip": ["nothing to wake"],
  "health_url": "http://127.0.0.1:8000/health",
  "cards": [{"name": "my project", "cmd": ["python", "~/my-project/card.py"]}],
  "blind": {
    "from": "2026-11-07T01:30:00Z",
    "until": "2026-12-05T01:30:00Z",
    "note": {"en": "An experiment is running; numbers after 7 Nov are hidden."}
  }
}
```

- **`outside`** names a JSON file `{"folders": […], "sessions": […]}`: project folders and session ids that no reader may open. Their transcripts are skipped by name, without being opened.
- **`cards`** are commands of your own, run when the page is made (10 seconds each, then it is ended with all it started); they stand first on the page. Each prints one JSON object that says where a piece of work stands against its goal: `name`, `at` (when it was measured), `goal`, `where` (a list of `{"what": …, "is": …}`), and if you like `changed` (`{"count": …, "last": […]}`, the commits of the last 24 hours), `blocked` and `yours` (each one text or a list of them), `next` and `next_at` (the day it was written). A card that fails says that it could not be measured; its last answer is not shown in its place.
- **`exclude_logs`** lists logs (file names without `.jsonl`) that are never read.
- **`probe_rules`** lists the rules in a `guard` log you tripped on purpose to see whether they work; those rows are not counted as writes that were stopped. **`idle_skip`** lists reasons in an `ended` log that are no help to you, such as a hook's own check that found nothing to do.
- **`health_url`** is asked once, with a two-second timeout, and only if it is a localhost address.
- **`blind`** is for running an experiment on yourself without watching it. While now lies between `from` and `until`, every row dated `from` or later is dropped before anything is counted, and the page says so on each number it affects. What stays: counts that carry no outcome (sessions, compactions and trace files per day, rule files, nightly passes) and one heartbeat, the time of the newest row. `blind.heartbeat_extra` lists extra log files that are read for that heartbeat only.

## What it does not do

It makes no network request, calls no model, and writes nothing outside its own folder (`~/.claude/mind`, or `MIND_DATA`). It shows no number it did not read. The brain picture is an analogy for reading the system, not a claim about brains.

Standard library only, Python 3.9 or newer. The tests are in [tests/test_mind.py](../../tests/test_mind.py): they write a small layout into a temporary folder and check that the page's numbers are exactly what was written, that a blind window leaves no trace, and that the page loads nothing from the network.
