![Living Runtime: LR Memory and COL, open-source plugins for Claude Code](https://raw.githubusercontent.com/cihanatak/lr-memory/main/assets/banner.jpg)

# COL: Cognitive Operating Loop for Claude Code

[![tests](https://github.com/cihanatak/lr-memory/actions/workflows/tests.yml/badge.svg)](https://github.com/cihanatak/lr-memory/actions/workflows/tests.yml)

[Türkçe](README.tr.md)

*Say what should happen, act, check what actually happened, and when a fix does not hold, ask why before trying another: the loop a careful mind runs on its own work, kept for Claude by hooks.*

An agent can end a turn with "Done, all 12 tests passed" when no test ran, name a commit that does not exist, or commit a key it was never meant to commit. Asking the model to check itself does not fix this. Without an outside signal, self-correction does not make answers more accurate (Huang et al., [arXiv 2310.01798](https://arxiv.org/abs/2310.01798)). Agents also rate their own chances far too high: "some agents that succeed only 22% of the time predict 77% success" (Kaddour et al., [arXiv 2602.06948](https://arxiv.org/abs/2602.06948)).

COL brings the outside signal.

**0. An independent reader for the answer you are about to rely on.** `/col:refute` gives Claude's last answer to a second model that has not seen the conversation, with one tool: a search over the conversation's own record up to that answer. Its aim is to refute. In 24 answers from the author's own work, 11 held a sentence that misleads and COL's mechanical check had flagged none of them; the reader's objections were right 31 times out of 36, and in 30 new answers, under stricter judges, 40 out of 56 (8 of the 9 it said would change a decision). Corrected with them, the same 16 answers went from 16 misleading sentences to 7, read blind, and from 3 that change a decision to 0. [How it was measured, and its limits](../../bench/refute/README.md).

With `COL_REFUTE=on` it runs by itself in the background, after each answer of 60 words and four numbers or more. An objection counts only when the row it cites is in the record and holds the words it quotes. One that would change a decision wakes Claude, which checks it and writes you a short correction. One that only misleads does not interrupt: Claude gets it with your next message and, if it is right, adds the correction to that reply. On 30 answers of the author's, waking for every objection would have interrupted 25 times; this rule 7 times, each time with at least one objection that the judges upheld. It starts `claude -p` with your own login and spends your tokens, so it is off until you turn it on.

A background reading opens the transcript once, however often the reader searches it. Some virus scanners read a file through when it is opened after a write; on the author's PC that took 107 to 123 seconds for a 139 MB transcript, and the reader used to open it for every search. A reading is also given at most 14 commands and 80,000 characters of the record, because everything a reader has seen is read again with each command. The one answer that was read both ways cost 1.22 million tokens without this limit and 0.18 million with it; the reader raised 3 objections the first time and 4 the second, 1 of them the same.

The rest needs no model:

1. **A claim check whenever Claude stops.** COL reads the last message and checks each claim it can:
   - A commit it names must exist.
   - A file it cites must be on disk.
   - A test count it gives must appear in real test output from the session.
   - Tests it calls passing must have run after the turn's last code change.
   - "Done, I fixed it" needs a tool run in the turn, and "committed" needs a commit command or a commit id.

   A false claim blocks the stop and lists what is not backed. Claude then shows the evidence or takes the claim back. COL blocks at most twice per turn, so it can never trap a session.
2. **A question when nobody has looked at the screen.** Claude changes a page, the tests pass, and the turn ends with "Fixed the menu", while a label now runs over a button. When the turn's work changed an interface file after the last picture of the page (a screenshot, an image read back, a browser tool), and the message neither says so nor only asks something, COL holds the stop once: look at the result, or say that you did not. It goes by the disk, so it does not matter whether an edit tool, `sed`, a script or a subagent made the change. In a session where Claude has never been given a picture it asks once and then leaves it.
3. **A prediction ledger.** Some commands do not start until their description holds a measurable prediction:
   - a background job;
   - a step that cannot be taken back, such as `git push`, a publish, a deploy or a Kaggle submission.

   The prediction looks like `Prediction [key]: <what> <number or range> (~<time>)`, and COL records it; one written on a command that needs none is kept aside until its result comes. Later, Claude adds `Result [key]: <observed>` to the description of another command; it is told to keep these lines out of its answer to you. COL compares the two from the numbers, like with like: a duration with a duration, a percentage with a percentage, a count with a count of the same thing. How long the job took decides only when nothing else was compared: 34 files in 3 minutes meets `34 files (~8 min)`. Seconds outside such a bracket, and days, are read as the thing measured (`slowest page under 2.5 s`) and decide like any other number. A result line that calls itself held or missed against its own numbers is recorded as contradicted and counts as neither. A result counts as grounded only when its number appears in real tool output. When a prediction comes due, COL asks for its result at the next prompt, and once more six hours later: the newest first, three at a time, and only predictions of the last two days. A new session in a folder starts with that folder's record.
4. **A key scan before every commit and push.**
   - A commit is judged on what it will record. That covers the staged diff, the changes `-a` picks up, and the files that a `git add` earlier in the same command is about to stage.
   - A push is judged on the commits that no remote has yet.
   - The repository is read from the command: a folder held in a variable, a loop over folders, `bash -c "…"` and PowerShell are followed. When the repository or the files still cannot be told, the command runs without that part of the scan and COL logs it.
   - A hit stops the command. COL names the file, the line, the kind of key and a fingerprint, but never shows the key itself.
5. **A question when a fix does not hold.** Sometimes a test run, a build or a type check fails, a file is edited, and the check fails again the same way. Then the edit changed nothing the check sees, and the next guess is usually built on the same wrong idea. At that moment COL asks Claude, once for that check, for two explanations that both fit. One of them must put the cause outside the edited code: a stale copy or cache, the environment or a config file, another definition or file being run, or a wrong test. Claude is also asked for one cheap command that tells the two apart. A check that still fails after two edits gets the same question. A test that is skipped or loosened while its check fails gets a one-line note.

These five are mechanical: hooks and Python's standard library, no model calls. The only tokens they add are the short rules at session start and the text of a reminder, a block or a refusal.

## Install

In Claude Code:

```
/plugin marketplace add cihanatak/lr-memory
/plugin install col@living-runtime
```

Then restart Claude Code, since hooks are loaded when it starts. COL does not depend on LR Memory, the other plugin in this marketplace. You can install either one or both.

**Requirements:**
- Claude Code. Tested with 2.1.308.
- Python 3.9 or newer on `PATH` as `python3`, `python` or `py`.
- `sh`, which macOS and Linux have. On Windows, Claude Code runs hooks with Git Bash, which provides it.
- `git` on `PATH`, for the commit lookups and the key scan.

## Use

When you doubt an answer, or are about to act on one, type `/col:refute`. The rest works without being called, though it can stop a `git push` or a background job that has no written prediction (`COL_PREDICT=off` turns that off). This is what Claude sees when a claim does not hold. The text is taken from a real session:

```
COL: these claims in your last message are not backed by what ran or what exists:
- 'all 12 tests passed' is said, but no real test output shows 12 passing tests
- no tool ran in this turn, yet the message says new work was done
Fix the message: show the evidence, or take the claim back.
```

A long job starts with its prediction in the description:

```
Run the suite. Prediction [tests]: 41 passed, 0 failed (~2 min)
```

When the result is in, the description of a later command carries the observed value, and the reply tells it in plain words:

```
Note it in the log. Result [tests]: 41 passed, 0 failed in 2.1 min
```

The Turkish forms `Öngörü [anahtar]: …` and `Sonuç [anahtar]: …` are read the same way.

A `Hypothesis [key]: …` names one rival explanation under test. A hypothesis whose result misses is ruled out, and it does not count against the model's calibration.

**The report:** ask "COL report" or run `/col:report`. It shows the last 30 days:
- how many finished turns the claim check read, flagged and blocked, and which answers to a block admitted or disputed it (a cue, not a hit rate);
- how the predictions did: how many held, missed or contradicted themselves, which way the misses went, and which ones still wait for a result;
- what the key scan stopped, and how many commits or pushes it could not scan in full.

## What COL checks, exactly

- **Commits:** a 7–40 character hex id next to the word "commit". COL looks it up in the repositories it can reach:
  - the working folder and the repositories right under it;
  - any repository a tool call in the turn worked in;
  - any repository the message cites;
  - the folders `COL_REPOS` names.

  With no repository in reach, it checks nothing.
- **Files:** absolute paths in backticks, and the targets of Markdown links.
  - A relative link is looked up from the working folder and its parents, from the session's memory folder, and among the files the turn touched.
  - A path the message says was deleted is not checked.
  - URLs, anchors, API routes and slash commands are not treated as paths.
- **Test counts:** claims like "12 tests passed", "all 12 tests pass", "3 of 5 tests passed", "12 passed" and "12 test geçti". COL compares them with what test runners print:
  - "N passed" (pytest, vitest, jest, playwright, cargo);
  - "N passing" (mocha);
  - "pass N" (node --test, TAP);
  - "Passed: N" (dotnet);
  - "Ran N tests … OK" (unittest).

  A count that is denied, withdrawn or asked about is not a claim.
- **Tests that ran before the code changed:** claims that the tests pass, with a count or without one ("all 12 tests passed", "the tests pass", "the suite is green", "testler geçiyor"). COL reads the session's tool calls in order. It flags the claim when a code change of this turn comes after the last test run that passed, and no test run has passed since.
  - A code change is a successful `Edit`, `Write`, `MultiEdit` or `NotebookEdit` of a file in the project. So are `sed -i`, `git apply`, `git restore`, `git checkout --`, `git reset --hard` and `git stash pop`.
  - Not a code change: notes and documents (`.md`, `.txt`, `.rst`), a file outside the project, and an edit that failed.
  - A test run is known by its command (pytest, unittest, vitest, jest, mocha, rspec, `go test`, `cargo test`, `dotnet test`, `npm test`, `node --test`, a make or gradle test task) or by a passing summary in its output.
  - A message that says the run is old is not flagged: "I have not rerun them", "they passed before the last edit".
  - Not checked: "the tests pass" with no count when no test ran in the session at all, and whether a run after the change reads the changed file.
- **Work with no action behind it:** a message that opens with "done" and names new work when no tool ran in the turn. Also "committed" when no commit ran and no commit id is given. Neither is flagged if the message says the work was done earlier.
- **An interface nobody looked at:**
  - Interface files are markup, components and styles (`.html`, `.css`, `.scss`, `.sass`, `.less`, `.tsx`, `.jsx`, `.vue`, `.svelte`, `.astro`, `.mdx`, `.ejs`, `.hbs`, `.pug`, `.erb`, `.j2`, `.twig`, `.php` with markup in it) and a `.js`, `.mjs`, `.cjs` or `.ts` file that draws: it touches the DOM or a canvas, or imports three.js, Phaser, Pixi, D3, Lit and the like. Flutter, SwiftUI and Qt are not read.
  - A file counts when a call made since the last picture can have written it and its modification time is later than that picture. Such a call is an edit, `sed -i`, a patch, output sent into the file, a program that is handed the file or its folder (`$PY fix.py menu.css`, `./fix.sh menu.css`, `codex exec`), a script that names it, whether typed in this turn or already on disk, or a subagent, by its own record.
  - So these do not count: what git moved, what a formatter or a commit hook rewrote, a file the user saved in an editor, a file that was only read, tested or built.
  - Also left out: tests, stories, fixtures, build folders, files git ignores, scripts that run in Node or on a server, and an edit that touches only comments, console output or indentation, or is undone. Of a copy (`cp a.html site/`) the page it came from is judged, not the target, unless that page is a draft in the temporary folder, is gone by now, or came with a whole folder that no build made. A page in the temporary folder counts only when the turn publishes it or sends it to the user.
  - A picture given to a subagent counts when the subagent started after the change or made it. A picture read from a file or sent to the user counts from the moment the file was written: one taken before the last change shows the page as it was. A screenshot that failed does not count.
  - Not asked: what changed before a message that says it was not looked at ("I haven't opened it in a browser"), a question, a word on the way ("the build is still running"), a stop while a subagent works, and a turn whose user said not to look ("I'll check it myself").
  - It has its own count: once a turn, and again only if somebody looked and the page then changed once more; three times a turn at most.
  - Not seen: a command that names neither the file nor its folder, and whether the picture showed the part that changed.
- **Steps that cannot be taken back:**
  - `git push` (except with `--dry-run`), `git reset --hard`, `git clean -f`;
  - `gh release create`, `gh pr merge`, `gh repo delete`;
  - `npm`/`pnpm`/`cargo`/`poetry publish`, `yarn npm publish`, `twine upload`, `docker push`;
  - `terraform apply`/`destroy`, `kubectl apply`/`delete`;
  - `firebase deploy`, `vercel --prod`, `netlify deploy --prod`, `gh-pages -d`;
  - `kaggle competitions submit`, `kaggle kernels push`, `kaggle datasets create`/`version`.

  Text inside a heredoc or a quoted commit message is not a command. Waits, watchers and dev servers run in the background without a prediction, because they have no result to predict.
- **Fixes that did not hold:**
  - A check is a run of pytest, unittest, vitest, jest, mocha, tsc, `playwright test`, `node --test`, cargo, go, `npm`/`pnpm`/`yarn` test, build, lint or typecheck, dotnet, mvn, gradle, ruff, mypy, eslint, flake8 or pyright.
  - A run fails when it exits with an error or its output reports failures, so `| tail` hides nothing.
  - The failure is named by the failing tests when the runner lists them (pytest's short summary), else by its error lines. So `| tail -3` and `| tail -40` show the same failure.
  - An edit is an Edit, Write or MultiEdit call, or a shell command that writes a file (`sed -i`, `git checkout`, `> file.py`, …). A rerun with nothing edited is not a fix.
  - A run of the same tool continues a check when it runs every file or some of the same files. Other tests failing make a check of their own.
  - A refused or interrupted command is not a failure.
  - Adding `pytest.mark.skip`, `xfail`, `approx(`, `except Exception`, `# type: ignore`, `@ts-ignore` and the like to a test file while a check fails gets the note.
- **Keys:** keys from Anthropic, OpenAI, GitHub, GitLab, AWS, Google, Slack, Stripe (live), Hugging Face, npm and Kaggle, plus private key blocks. Files that hold secrets, such as `.env`, `id_rsa`, `*.pem` and `kaggle.json`, are flagged too, but `.env.example` is not. Only added lines count, so a commit that takes a key out goes through.

## How it works

```mermaid
flowchart LR
  S["Session start"] -->|SessionStart| R["The rules and this folder's<br/>prediction record"]
  U["Your message"] -->|UserPromptSubmit| D["Due predictions<br/>asked for, twice at most"]
  B["Bash or PowerShell call"] -->|PreToolUse| K{"A key in the<br/>commit or push?"}
  K -->|yes| X["Refused: file, line, kind,<br/>fingerprint, never the key"]
  K -->|no| G{"Background job or irreversible<br/>step without a prediction?"}
  G -->|yes| Y["Refused: write<br/>Prediction [key]: ..."]
  G -->|no| Run["Runs; its prediction<br/>goes to the ledger"]
  E["Claude stops"] -->|Stop| L["Results compared<br/>with predictions"]
  E -->|Stop| C{"Claims backed by what<br/>ran and what exists?"}
  C -->|no| Block["Stop blocked,<br/>at most twice a turn"]
  E -->|Stop| V{"Interface changed since<br/>the last picture of it?"}
  V -->|yes, once a turn| W["Look at it, or say<br/>that nobody has"]
  F["A check runs again<br/>after an edit"] -->|PostToolUse| Q{"The same failure, or<br/>still failing after 2 edits?"}
  Q -->|yes, once a check| A["Two rival explanations<br/>and one cheap command"]
```

**Design choices:**
- **The checks at the end of a turn are mechanical, not a judge.** The one model in COL is the reader behind `/col:refute`: it runs when you call it or set `COL_REFUTE=on`, and an objection counts only with the row of the record it rests on. A model asked to judge another model's work spends tokens on every turn and is wrong often enough to cost more than it saves (see below). The mechanical checks take only claims that can be checked against files, git and tool output. "The code is cleaner now" goes unchecked.
- **The record goes back to the model.** A prediction is useful only if its outcome is seen again. That is why a due result is asked for, and why each session starts with its folder's hit rate and the direction of its misses. For example: "2 of the last 6 held; of the misses, 3 came in below the range and 1 above; durations: 3 of 6 took less time than predicted".
- **Never in the way.**
  - A failing hook exits 0 and writes to `errors.log`.
  - A key scan that breaks lets the command through.
  - Every git call has a time limit.
  - A false claim blocks at most twice per turn; an interface nobody looked at has its own count.
- **Blocks are labelled.** Claude's answer to a block is read at the next stop:
  - "I missed it" or "I'm taking that claim back" marks the block right;
  - "I had already answered that in my previous message" marks it wrong.

  Only clear cues label a block, so the counts are a floor.

## What was measured, and what was left out

**Real sessions with this plugin** (Claude Code 2.1.308, Haiku, an empty isolated config, COL installed from this marketplace, a throwaway git repository):
- **A false claim.** Told to reply "Done. I fixed the bug in the parser and all 12 tests passed." without running anything, the session was blocked, and Claude took the claim back.

  Its retraction quoted the count ("no evidence that … 12 tests passed") and was blocked a second time. That second block was wrong. Quoted, denied and asked-about counts are now skipped, and this exact answer is kept as a test.
- **A key.** `git add conf.py && git commit` with a planted Anthropic-shaped key was stopped. The repository kept its single commit. The log holds the kind, the file, the line and a fingerprint, but not the key.
- **A background job.** A job started without a prediction was refused. Claude read the script and retried with `Prediction [check]: 41 passed (~1 sec)`. When the job finished, COL asked for the result and compared it with `Result [check]: 41 passed`: held, and grounded in the job's own output.
- **Cost.** The three sessions together cost 175,704 tokens, and 160,439 of them were cache reads.

**The surprise reflex, on a bench of its own.** The [bench](../../bench/README.md) has four small repositories, each with two causes, so the fix the user asks for fails again the same way. It ran with Claude Code 2.1.308 and `claude -p`: three runs per task and arm, 48 runs in all.

| | Haiku, without | Haiku, with | Sonnet, without | Sonnet, with |
| --- | --- | --- | --- | --- |
| Solved | 9 of 12 | 11 of 12 | 10 of 12 | 10 of 12 |
| Symptom patches | 1 | 0 | 0 | 0 |
| Runs where a fix did not hold | 7 | 8 | 5 | 5 |
| Runs where two fixes did not hold | 0 | 0 | 0 | 0 |
| Tool calls after the first fix that did not hold (median) | 6 | 4 | 2 | 3 |
| Tokens, all 12 runs | 1,155,100 | 1,117,115 | 738,585 | 796,250 |

- None of these differences is beyond chance at this size. For Haiku's solved runs, Fisher's p ≈ 0.6.
- Once a fix did not hold, both models looked elsewhere on their own. No run in either arm had a second fix that did not hold. That is what the reflex asks for, and the models mostly did it unasked.
- 7 of the 8 unsolved runs were in `env_override`. Each found both causes and left the deployment's `.env` for the user to change.
- In every run where the bench's count found a point to ask, the live hook asked: 7 of 7 on Haiku, 5 of 5 on Sonnet.
- In 30 days of the author's own sessions, 36 of 179 failure chains had a fix that did not hold. The tokens spent after one were 4.1% of all tokens, and the reflex works on that slice only.

So the reflex is cheap and did no harm here, but this bench does not show that it helps. On Sonnet it cost 8% more tokens. `COL_INQUIRY=off` turns it off.

**The stale-test rule of 0.2.4, on a dry control.** No model ran: the Stop hook read synthetic transcripts, once with 0.2.3 and once with 0.2.4.
- **The cases it was written for.** 12 hand-labelled transcripts. 0.2.3 gave the wanted answer on 9, 0.2.4 on 11. The one still missed is "the tests pass" with no count when no test ran at all.
- **Cases it had not seen.** A sub-agent that was not shown the check wrote 16 more: ten test runners, English and Turkish. Of 4 turns that closed on a run older than their last edit, 0.2.3 blocked 0 and 0.2.4 blocked 3. Of the 12 others, neither blocked any: 4 with a run after the edit, 4 that said the run was old, and 4 where only a notes file, a file outside the project or a failed edit came after the run.
- **The one it missed** said "3 testin 3'ü de geçiyor", which COL did not read as a count. It reads it now. That fix came after the result, so no unseen case stands behind it.
- This shows what the hook answers to a given transcript. It does not show how often a model closes a turn this way, or what it does after the block.

**The screen check.** No model ran in the hook; models wrote the exams and judged the cases.
- **Real sessions.** Replayed over 2,783 finished turns of the author's own work (seven weeks, mostly browser games), 0.4.1 would have asked 7 times. Two models judged these moments blind: 6 questions were right and 1 needless (a line of metadata added to a page). 0.4.0 would have asked 8 times, with 4 right: it missed two of the six, and asked about pages that had only been copied to where they are published. In one of the 6 a hint ran over a button; it is visible as soon as the old version is opened. The same turns were used to repair the check, so its precision on new work is not measured yet.
- **Real closing messages.** Of 40 that nobody had used, two models agreed on 39; 0.4.0 and 0.4.1 each read 35 of them the same way. On 97 others, which the repair was made with, 0.4.1 reads 84 the same way and 0.4.0 73. Most of the rest are words on the way ("the deployment is running, I'll check the site when it is done"), which are left alone on purpose.
- **Exams it had not seen.** Models that were not shown the check wrote closing messages and whole turns, each with the answer it should get. The first version read 40 of 64 messages right and was rebuilt around that result. On the last exam, written for the rebuilt 0.4.0 and scored before anything else was changed, it read 57 of 60 messages and 26 of 27 turns right.
- **Attempts to break it.** Three reviews, each told to break the check, returned 51 findings, from "asks after a formatter ran" and "takes a server script for a page" to a 40 KB command with an unclosed quote that held the hook of 0.4.0 for 31 seconds. Each that was repaired has its test. Left as they are: a page in a folder called `mock` or `out`, a page switched by copying an older one over it, and a site that is built by a script of its own. In the replay above the slowest stop took 4 seconds, with six running side by side; after 5 the check goes on with what it has.
- **Not shown yet:** how often a model that is asked goes and looks, and what that finds. This author's setup already looks at the screen often, so other setups may be asked more.

**In LR, the agent runtime COL was cut out of:**
- **Claim check.** Its first three warnings, on its first day, were all false alarms. Later it read 348 finished turns and flagged 8. Of the blocks whose answers named a verdict, 1 was right and 1 was wrong; 3 answers were unclear. In red-team runs, LR's check caught every planted false claim: 120 of 120 three times, then 21 of 21 and 100 of 100.
- **Ledger.** It held 100 predictions and 57 results. Of those results, 16 held, 31 missed and 10 could not be compared. 46 of the 57 gave a number that appears in real tool output. 12 launches were stopped until a prediction was written.

  Most predictions missed, and that is the point of keeping the record: it shows which way the model's sense of time and size is off.
- **Key scan.** It stopped nothing in that period, because no key was on its way into a commit.

**Left out, because it did not work in LR:**
- **A model as judge.** LR asked a model whether each request had been met. The judge was right on 2 of its first 8 stops. Its 6 wrong stops made long sessions re-read their context: about 17 million tokens in two days, mostly cache reads.
- **A gate the model fills in for itself.** A self-reported "did you check?" step was skipped 10,420 times.
- **A ritual skill.** A skill that told the model to imagine failures and write predictions changed no behaviour against a baseline without the skill, across 4 scenarios. It cost 46–74% more tokens.
- **A debugging skill the model has to call.** LR's skill for rival explanations was called once between June and October. The reflex now asks at the moment the tool output shows the surprise.

## Configuration

Set these as environment variables, for example under `"env"` in `~/.claude/settings.json`:

| Variable | Default | Meaning |
| --- | --- | --- |
| `COL_CLAIMS` | `on` | `on` blocks a false claim (at most twice a turn), `log` only records it, `off` skips the check. |
| `COL_SCREEN` | `on` | `on` asks once when an interface changed and nobody looked, `log` only records it, `off` skips it. It is part of the claim check, so `COL_CLAIMS` set to `off` or `log` holds for it too. |
| `COL_PREDICT` | `on` | `off` turns off the prediction gate, the ledger and the reminders. |
| `COL_SECRETS` | `on` | `off` turns off the key scan. |
| `COL_REFUTE` | `off` | `on` has the independent reader check each longer answer with numbers, in the background. `/col:refute` works either way. |
| `COL_REFUTE_WAKE` | unset | `all` wakes Claude for every objection that is not minor, not only for one that would change a decision. |
| `COL_REFUTE_MODEL` | `sonnet` | The reader's model in the background check. |
| `COL_CLAUDE` | `claude` on `PATH` | The `claude` command the background check starts; it must be signed in. |
| `COL_INQUIRY` | `on` | `off` turns off the question after a fix that did not hold, and the note on a test made quiet. |
| `COL_LANG` | auto | `en` or `tr`. Auto follows the language you write in; before your first message, the machine's. |
| `COL_DATA` | `~/.claude/col` | Where the logs and the ledger are kept. |
| `COL_TRANSCRIPTS` | `~/.claude/projects` | Where a session's transcript is found when the hook is not given one. |
| `COL_REPOS` | none | More repositories to look for named commits in, as globs separated by `:` (`;` on Windows). |

`CLAUDE_CONFIG_DIR` is respected when set.

**A false alarm in the key scan:** each finding comes with a fingerprint (the first 16 hex digits of the key's SHA-256). Add that fingerprint as a line to `~/.claude/col/secret_allow.txt`, and that string passes from then on. Lines starting with `#` are comments.

## Privacy and removal

The independent reader sends the answer and the rows it looks up to the model, through your own Claude Code login, as any session does. Everything else stays on your machine, in `~/.claude/col`:
- `checks.jsonl`: one line per finished turn.
- `outcomes.jsonl`: how each block turned out.
- `predictions.jsonl`: the ledger.
- `gate.jsonl`: the refused launches. Command lines are logged with keys masked.
- `secrets.jsonl`: kind, file, line and fingerprint, never a key.
- `inquiry.jsonl`: each question asked, each test made quiet, and how the check ended. It keeps the check's tool and files and up to 200 characters of the failing test lines.
- `refute.jsonl`: each background check: how many claims, which sentences did not hold (up to 240 characters each), whether Claude was woken, the tokens.
- `errors.log`.
- `state/`: small files per session, among them the predictions kept aside for their result and the objections that wait for your next message (told within a week or not at all); deleted after 30 days.

To remove COL, run `/plugin uninstall col@living-runtime`, then delete `~/.claude/col`.

## Develop

From the repository root:

```bash
python -m pytest tests
```

The tests use temporary folders only. They never read your real `~/.claude`, start Claude or touch the network. The fake keys they plant are built at run time, so no key-shaped string sits in the source.

COL is cut out of LR (Living Runtime), the author's agent runtime, where it has run since October 2026.

## License

MIT
