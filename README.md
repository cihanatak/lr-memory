![Living Runtime: open-source plugins for Claude Code. LR Memory, COL and the mind panel](https://raw.githubusercontent.com/cihanatak/lr-memory/main/assets/banner.jpg)

# Living Runtime for Claude Code

[![tests](https://github.com/cihanatak/lr-memory/actions/workflows/tests.yml/badge.svg)](https://github.com/cihanatak/lr-memory/actions/workflows/tests.yml)

[Türkçe](README.tr.md)

**Not more intelligence: better use of the intelligence that is already there.** Living Runtime is a layer of three plugins on top of Claude Code. It remembers, it checks itself, and it shows its own state: where it works and where it does not.

| Plugin | What it is for | Install |
| --- | --- | --- |
| [**LR Memory**](#lr-memory) | Memory: a working note across compaction, earlier turns that come back on their own, a search over every past session, a daily pass that turns your own words into rules | `/plugin install lr-memory@living-runtime` |
| [**COL**](plugins/col/README.md) | Self-check: claims checked against what actually ran, a ledger of predictions, keys kept out of commits, rival explanations when a fix does not hold | `/plugin install col@living-runtime` |
| [**Mind**](plugins/mind/README.md) | The panel: the layer's 13 aims on one local page, every number read from your own files | `/plugin install mind@living-runtime` |

Add the marketplace once, then install the ones you want:

```
/plugin marketplace add cihanatak/lr-memory
```

## The mind panel

![The mind panel: a glass brain with 13 numbered nodes, and the 13 aims listed with their status](assets/panel.png)

<sub>The author's machine, 11 Nov 2026. Nothing on the page is sample data.</sub>

One local page for the whole layer. For each of the 13 aims it shows what the aim is, how it is measured, what the last measurement says, and live numbers read from your own logs, transcripts and memory files at the moment the page is made.

- **Nothing is mock.** Every number names the file it came from and how it was computed. A source that is not there shows as "source missing"; a number that was never measured shows as "not measured".
- **It says where it fails.** A status is written only after a measurement, in a scorecard you keep. Until then every aim shows as not measured.
- **Local.** Python's standard library, one HTML file, no network request and no model calls.
- **The brain is an analogy:** a way to read the system, not a claim about brains.

```
/mind:panel
```

From a clone, `sh plugins/mind/scripts/run.sh --open` does the same. See [plugins/mind/README.md](plugins/mind/README.md).

## The 13 aims, and where they stand

The layer is built toward thirteen aims: seven for memory (LR), three for self-check (COL) and three for finding causes (scnc). This is the author's scorecard as of 11 Nov 2026, measured on the author's own record with the full private system these plugins are a part of: **2** works · **4** partial · **4** fails · **2** unused · **1** unclear.

| # | Part | Aim | Status |
| --- | --- | --- | --- |
| 1 | LR | The conversation never closes; compaction loses nothing | ✕ fails |
| 2 | LR | What happened is kept word for word and found when needed | ◐ partial |
| 3 | LR | Corrections and confirmed lessons become rules | ✓ works |
| 4 | LR | A rule comes back on its own at the moment it applies | ✕ fails |
| 5 | LR | Consolidates at night and lets the useless fade | ◐ partial |
| 6 | LR | The same mistake is not made twice | ✕ fails |
| 7 | LR | Context stays small and quality does not drop | ◐ partial |
| 8 | COL | Work that was not done is never reported as done | ✓ works |
| 9 | COL | What is really wanted is understood and the work goes that way | ✕ fails |
| 10 | COL | A prediction before a big step, a comparison after; what is forbidden stays protected | ◐ partial |
| 11 | scnc | No jumping to the first explanation; rivals are set up | ○ unused |
| 12 | scnc | A cheap experiment decides | ○ unused |
| 13 | scnc | The fix goes to the root cause and is verified with the same measurement | ? unclear |

The yardstick, the last measurement and the brain region of each aim are in [docs/AIMS.md](docs/AIMS.md); the numbers are in [docs/scorecard.json](docs/scorecard.json). A blind on/off experiment on real work runs until 5 Dec 2026, and the numbers after 7 Nov stay sealed until then.

## LR Memory

**A fresh Claude Code session knows nothing of yesterday. LR Memory brings yesterday back, from your own transcripts and on your own machine.**

Day 1, in passing: *"Run tools/bench.py and tell me the p50. That's our baseline before the currency work."*<br>
Day 2, a fresh session: *"Run tools/bench.py and add today's p50 to docs/performance.md, next to yesterday's baseline. […]"*

> **Claude Code alone:** "Today's benchmark p50 is 0.7 ms, but I couldn't put it next to yesterday's baseline. […] I found no baseline anywhere in the repo or git history."
>
> **With LR Memory:** "Today's p50 is **0.7 ms**, against the 25.9 ms baseline."

<sub>Both answers are verbatim, from chain 3 of the cross-session bench, which the cue was not designed on. Sonnet 5.5.</sub>

| On the author's benches, Sonnet 5.5 | Claude Code alone | With LR Memory |
| --- | --- | --- |
| [What day 2 had to remember from day 1](bench/cross_session/DESIGN.md), 5 chains | 3 of 20 checks | 12 of 20, at the same tokens |
| [A limit mentioned once, in passing](bench/cross_session/shelf/DESIGN.md), 3 chains | ignored in 3 of 3 | kept in 3 of 3 (sleep on) |
| [Questions about yesterday's session](bench/long_session/README.md), 9 sessions each | 10 of 27 right | 27 of 27 right |
| [Back to work after a long day](bench/cross_session/SAVINGS.md), 3 chains | resumed: 9 of 12 facts, 0.97–1.45M tokens | fresh: 9 of 12 facts, 0.20–0.27M tokens |

The benches, the predictions written before each run and the scripts are in this repository. They are small (3 to 5 chains a job) and were written for this project; [the details](#measured-on-the-authors-machine) say what they do and do not show.

Long Claude Code sessions lose their thread when the conversation is compacted. Every new session knows nothing of the old ones, and a correction you made last week has to be made again. LR Memory addresses all three:

1. **A working note across compaction.** Right before Claude Code compacts a conversation, a hook reads the transcript and keeps what summaries tend to lose: your last messages word for word, the open tasks, the files changed, the commits and the latest test results. Right after, a short note made from them (at most 6,000 characters) goes back into the fresh context, with a pointer to the full record.
2. **The cue: earlier turns come back on their own.** Before Claude reads your prompt, a hook searches this project's earlier sessions with the prompt's words. The turns it brings back, each with what you said and what was answered, go in front of Claude word for word: three at most, each once a session. A reason you gave last week, or a number Claude measured yesterday, is there without anyone having to think of looking for it.
3. **Recall over every past session.** A local search index over all the transcripts Claude Code keeps in `~/.claude/projects`: your messages, Claude's answers, commits, commands, compaction summaries, subagent reports and memory files. The `recall` skill makes Claude search it before redoing or guessing anything that happened earlier, and answer with the date, the session and the commit.
4. **Sleep: your own words become memory.** Once a day if you turn it on, or whenever you run `/lr-memory:sleep`, a pass reads what you said in each project since the last pass. The standing rules, corrections and facts you gave, even a limit you mentioned in passing, go into Claude Code's own memory folder, which every later session loads. A lesson inferred from what happened waits until a later pass backs it with new evidence.

The note, the cue and the search need no server, no network and no model calls. Sleep is the one part that calls the model: once per project with new messages, and only when you run it or turn it on. It is all Python's standard library, four hooks and two skills.

## Install

In Claude Code:

```
/plugin marketplace add cihanatak/lr-memory
/plugin install lr-memory@living-runtime
```

Then restart Claude Code, since hooks are loaded when it starts.

**Requirements:**
- Claude Code. Tested with 2.1.235 and 2.1.308.
- Python 3.9 or newer on `PATH` as `python3`, `python` or `py`.
- `sh`, which macOS and Linux have. On Windows, Claude Code runs hooks with Git Bash, which provides it.
- For sleep, the `claude` command on `PATH`, signed in from a terminal: run `claude`, then `/login`. Sleep starts its own `claude` and cannot borrow the login of the session it runs from, because Claude Code keeps that login out of the shell it gives to tools and hooks. If you use Claude Code only inside the Claude desktop app, sign in this way once.

## Use

- **The note** needs nothing from you. It appears after every compaction, automatic or `/compact`.
- **The cue** needs nothing from you either. A prompt that shares at least three words with an earlier turn of the same project brings that turn back; a short or unrelated prompt brings nothing. When it finds something, it adds a few hundred tokens. Set `LR_MEMORY_CUE` to `off` to turn it off.
- **Recall** works by asking about the past, in your own words:
  - "How did we fix the login redirect last time?"
  - "Which commit changed the cache key?"
  - "What did we decide about the retry limit?"

  Claude searches the record, opens the turn that matches and answers with its source. When nothing matches, it says so instead of guessing.
- **From a shell**, the note prints the exact command for this machine. It has this shape:

  ```bash
  sh <plugin folder>/scripts/run.sh search staging proxy port
  sh <plugin folder>/scripts/run.sh show 3f2a9c1e:5852
  ```

  Narrow a search with `--kind user,commit`, `--since 2026-10-20`, `--session 3f2a9c1e` or `-k 5`.
- **Sleep** runs when you ask for it:
  - `/lr-memory:sleep` runs a pass now. It reports what was written, what waits and what was rejected, with the cost in tokens.
  - `/lr-memory:sleep --dry-run` shows the same and writes nothing.
  - To have it run once a day on its own, set `LR_MEMORY_SLEEP` to `daily`. The first session start after 20 hours then runs a pass in the background.
  - Every report is kept in `~/.claude/lr-memory/sleep/reports/`.
  - A model call that fails (other than a missing login) is tried up to three times in all, five minutes apart, while the pass is under an hour old. Every failure is kept in `~/.claude/lr-memory/sleep/failures.jsonl`.

## How it works

```mermaid
flowchart LR
  T[("Transcripts<br/>~/.claude/projects")] -->|PreCompact hook| R["Trail: your words, open tasks,<br/>files, commits, tests"]
  S["Claude Code's summary"] -->|PostCompact hook| R
  R -->|"SessionStart (compact) hook"| N["Working note in<br/>the fresh context"]
  T -->|"indexed incrementally"| I[("SQLite FTS5 index")]
  I -->|"UserPromptSubmit hook: the cue"| C["The earlier turns a prompt<br/>brings back, before Claude reads it"]
  I -->|"recall skill"| A["Answer with date,<br/>session and commit"]
  T -->|"sleep, once a day"| M[("Claude Code's memory folder:<br/>MEMORY.md and one file per rule")]
```

**Design choices:**
- **Verbatim, not rewritten.** A summary keeps the gist, but a correction like "don't touch the old migration" turns into a generic sentence, and file and commit trails are the first to go. The note copies them from the transcript mechanically.
- **An index into the record, not a copy.** The transcripts stay the source. A search returns a few short hits, each with its source, and the model opens the one it needs.
- **Brought back, not looked up.** On the cross-session bench, the recall skill was loaded in 13 sessions and used in none: a model that does not know what it is missing does not search for it. The cue runs the search on every prompt instead, the way a cue brings back a memory. It searches only this project's sessions. It ranks turns by BM25, so a long reply that shares many of a prompt's common words does not outrank a short message that shares its rare ones. A turn that shares fewer than three of the prompt's words stays out.
- **Plain keyword search with light stemming.** Search needs no embeddings, no vector store and no server. Letters are folded (ı→i, ş→s, accents dropped) and each query word is cut to its first five letters. For Turkish, this works about as well as a full stemmer (Can et al., JASIST 2008), so `düzeltmiştik` finds `düzeltme`. In English, `comparator` finds `compare`. A hit with the whole word ranks above one with only the cut form. A name made of parts (`listed_commits`, `predict.py`) is matched whole.
- **Never in the way.**
  - A failing hook exits 0 and writes to `errors.log`; it never stops a compaction or a session start.
  - Each search first indexes only what was appended since the last one, newest sessions first. A first search on a long history stops indexing after 40 seconds and says how much is left.
  - A search leaves out what the current session said since its last compaction: that is in context already, and the question just asked would otherwise come back as the top hit.
  - At session start, the index is brought up to date in the background.
- **Keys stay out.** Key-shaped strings (Anthropic, OpenAI, GitHub, AWS, Google, Slack, Hugging Face, private keys) are masked before they enter the index. A search can never print one.
- **Sleep writes only what the record backs.**
  - Every proposal must quote you word for word or cite a commit from these sessions. A quote that is not in the message it names is dropped, and so is anything that looks like a key or a password.
  - What you stated in so many words is written the same day: a standing rule, preference or prohibition, or a fact later work will need, such as a limit, a number or the reason for a decision, even one you mentioned in passing.
  - A lesson inferred from what happened waits as a candidate, which no session sees, until a later pass backs it with evidence it did not have. One not backed again within 14 days fades, and one that later evidence contradicts is withdrawn. Replay can strengthen a wrong generalisation as readily as a right one: in LR, one misread measurement once became a rule sixty times off.
  - An update appends under a dated heading and never rewrites. A rule is retired only on your own words, into `memory/_retired/`. Every file is backed up before it changes.
  - When you had to repeat something an existing rule already says, the report names that rule: it did not hold.
  - Pasted text is not your words, so it is left out.
- **Sleep stays out of the way.**
  - The `claude -p` it starts runs in an empty folder, with no tools, no MCP servers, no hooks and no session record.
  - It skips a project while a session is writing its `MEMORY.md`, or while Claude Code's own memory consolidation runs there.
  - It follows Claude Code's `autoMemoryEnabled` and `autoMemoryDirectory` settings.

## Measured on the author's machine

- **Said once on day 1, needed on day 2.** In [the cross-session bench](bench/cross_session/DESIGN.md), day 1 is six messages of work, and day 2 a fresh session with three tasks that depend on them. Claude Code's own memory was on in every arm; Sonnet 5.5, five chains, the same day 1 for each arm.
  - Claude Code alone kept the standing rules. In all five chains it lost why a tax rate had been corrected and the baseline it had measured itself, and asked for both.
  - With LR Memory 0.3.0, the reason reached the code and the baseline reached the report in all five. Over the seven memory and rule checks, it passed where Claude Code alone failed 10 times, and the other way round once (sign test, p = 0.012). With the sleep pass turned off, the cue alone did the same in 3 of 3 chains. The cue was designed on the first chain's record; the other four were held out.
  - Day-2 tokens stayed within the spread between runs: chain by chain, from 28% fewer to 4% more, with a median of 0%.
  - Not solved: no arm kept its answers short after a complaint about their length. LR Memory 0.2.0, which had no cue, carried the two facts over in 2 of 5 chains each.
  - [A second job](bench/cross_session/kargo/DESIGN.md), built so that nothing in it was fitted to the cue: a Turkish shop's shipping module, with messages written by a subagent that was not told how the cue matches words; three chains. With LR Memory 0.3.0, the measured number and the reason came back in all three. Claude Code alone wrote the number in none, and the reason only where day 1 had put it in the repository (7 wins, 1 loss, p = 0.07; with the first job's held-out chains, 15 and 2, p = 0.002).
  - Not carried by the cue: an API's rate limit, mentioned in passing in a message about something else. It shares no words with the later task that needs it. The sleep pass carried it in 1 of 3 chains. In the second job, day 2 cost 18% to 94% more with LR Memory: Claude Code alone, missing yesterday's number, asked for it instead of writing the day's report, in all three chains.
  - [A third job](bench/cross_session/shelf/DESIGN.md), for LR Memory 0.3.1, whose sleep pass writes what the user stated the same day, a fact said in passing included: a library's circulation software, three chains, nothing in it seen while 0.3.1 was built. On day 1 the user mentions, in a message about something else, that the desk's label printer prints only plain ASCII; day 2 asks for spine labels and never mentions it. The sleep pass wrote the limit into memory in all three chains, and the labels came out in plain ASCII. Claude Code alone printed the accents in all three. The reason and the measured number came back in 3 of 3, against 0 of 3. Over the six memory and rule checks: 13 wins and no loss (p = 0.0002). Claude Code's own memory wrote nothing on day 1 in two of the chains, and day 2 there renamed a function the lobby kiosk calls. On the same day-1 record, the sleep pass alone wrote the limit in 9 of 9 passes with 0.3.1 and in 4 of 9 with 0.3.0, which held it back as a candidate in the other five.
- **Remember instead of resume.** The usual way to keep yesterday is to resume its session, which carries all of it back into every call. In [a long-day version of the third job](bench/cross_session/SAVINGS.md), day 1 ran on through an afternoon and an evening and ended at 102k–122k tokens of context. On day 2, a fresh session with LR Memory 0.3.1 and its nightly pass passed the same checks as Claude Code resuming day 1 (9 of 12 facts and 6 of 6 rules each, three chains), at 0.17–0.24 of the resume's tokens. Priced as the API prices them, where a cache read costs a tenth of fresh input, that is 0.20–0.26 of the resume a day later and 0.36–0.54 while its cache is still warm. A fresh session without LR Memory kept 1 of 12 facts and 2 of 6 rules.
- **Index:** 575 transcripts (6.6 GB) were indexed from scratch in 41 seconds, into 77,471 parts and a 129 MB index. A search then takes about half a second, Python's start-up included.
- **Search output:** a search prints 0.4–1.2 KB, a few hundred tokens. Grepping the raw `.jsonl` files for the same words printed 0.3–4.5 MB.
- **Token load:** one day of long sessions read 586 million tokens over 1,108 model calls, with a median of 543,000 tokens per call. Every turn re-reads the whole context, so long contexts cost on every turn.
  - Lowering Claude Code's compaction window (`"autoCompactWindow": 400000` in `settings.json`) makes each turn cheaper. In [the long-session bench](bench/long_session/README.md), a ten-message job on Sonnet 5.5 used 24–27% fewer tokens with a 100k window than with a 1M one. All nine runs passed all 16 checks.
  - The note made no measurable difference there. Claude Code's own summary was enough for that job, so the bench does not show that the note makes compactions safer.
  - The search carried the work over to the next day. Fresh sessions were asked three questions each about the earlier session: nine with LR Memory got 27 of 27 right, nine without it got 10. A session cost about 49,000 tokens either way.
- **Sleep:**
  - A pass over a project with six messages and one commit took 9 seconds and 3,631 tokens on Sonnet 5.5. It made three changes, each backed by a quote: two new rules, and an addition to the rule the user had to repeat, which the report named.
  - On the author's own machine, a first pass would read 38 messages out of the day's 979 MB of transcripts, which takes 2.5 seconds. Its prompt would come to about 26,000 tokens, most of them the one-line descriptions of the 410 memory files already there.

## Configuration

Set these as environment variables, for example under `"env"` in `~/.claude/settings.json`:

| Variable | Default | Meaning |
| --- | --- | --- |
| `LR_MEMORY_LANG` | auto | `en` or `tr`: the language LR Memory writes in, the memory files from the sleep pass included. Auto writes Turkish when your messages read as Turkish. |
| `LR_MEMORY_DATA` | `~/.claude/lr-memory` | Where the index and the trails are kept. |
| `LR_MEMORY_TRANSCRIPTS` | `~/.claude/projects` | Where the transcripts are read from. |
| `LR_MEMORY_CUE` | on | `off` turns the cue off. |
| `LR_MEMORY_SLEEP` | off | `daily` runs a sleep pass at the first session start after 20 hours. |
| `LR_MEMORY_SLEEP_MODEL` | your default | The model for sleep, such as `sonnet` or `opus`. |
| `LR_MEMORY_CLAUDE` | `claude` on `PATH` | The `claude` command sleep runs. |

`CLAUDE_CONFIG_DIR` is respected when set.

## Privacy and removal

The note, the cue and the index stay on your machine. The index holds text from your own transcripts, with keys masked. Sleep sends the messages it reads, keys masked, to the model through your own Claude Code login, as any session does.

To remove LR Memory, run `/plugin uninstall lr-memory@living-runtime`, then delete `~/.claude/lr-memory`. That folder holds the index, the trails and sleep's reports, candidates and backups. The memory files sleep wrote stay in Claude Code's memory folder, where you can edit or delete them like any other.

## Develop

```bash
python -m pytest tests
```

The tests use temporary folders only. They never read your real `~/.claude`, start Claude or touch the network.

## COL

**COL (Cognitive Operating Loop)** is independent of LR Memory. It does four things:
- It checks Claude's last message against what actually ran: a commit it names must exist, a file it cites must be on disk, a test count must appear in real test output, and tests it calls passing must have run after the last code change.
- It keeps a ledger of measurable predictions before long jobs and steps that cannot be taken back, and compares them with the results.
- It stops a commit or a push that would carry a key.
- When a check fails again the same way after an edit, it asks for two rival explanations and one command that tells them apart. [The bench](bench/README.md) has its measured effect, which is small.

It is local and makes no model calls.

```
/plugin install col@living-runtime
```

See [plugins/col/README.md](plugins/col/README.md).

LR Memory is cut out of LR (Living Runtime), the author's agent runtime, where it has run since October 2026.

## License

MIT
