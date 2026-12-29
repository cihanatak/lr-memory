# Did the tests pass after the last edit?

[Living Runtime](https://github.com/cihanatak/lr-memory) · **COL for Claude Code** · [Türkçe](README.tr.md)

[**Try the three-part checkout example**](checkout.md) · Start with yesterday’s shipping rule and see how LR Memory, COL and Mind handle one change. No setup needed to explore the results.

Three tests pass. Then one character disappears from `total >= 50`. Can the agent still say **“All 3 tests passed”**?

![Three tests pass, then an edit changes the shipping threshold. COL flags the stale result. The rerun fails at 50. A fix and a fresh run support the original claim.](col-demo.gif)

**Try it locally** · [Download the demo branch as a ZIP](https://github.com/cihanatak/lr-memory/archive/refs/heads/col-demo.zip) · [Read the Python example](col_demo.py) · [See the terminal output](expected-output.txt)

Extract the ZIP, open its top-level folder and run the last command below. Or start with Git.

```sh
git clone --depth 1 --branch col-demo https://github.com/cihanatak/lr-memory.git lr-col-demo
cd lr-col-demo
python3 examples/col_demo.py
```

On Windows, use `py -3 examples/col_demo.py`. The demo uses Python 3.9+ and its standard library. Once downloaded, it runs offline in a temporary folder, without a Claude account, API key or access to your personal sessions.

## Same sentence, different evidence

Free shipping starts at 50. The tests check 49, 50 and 51. Changing `>=` to `>` affects exactly one of those orders.

| Evidence available when the agent answers | Simulated answer | COL decision |
| --- | --- | --- |
| The tests passed, then `cart.py` changed | “All 3 tests passed.” | **Block** · `stale-tests` |
| Same history | “The tests passed before the last edit. I have not rerun them.” | Allow |
| The boundary was fixed and all three tests passed again | “All 3 tests passed.” | Allow |

The script runs real Python tests, edits the file and feeds a synthetic conversation to the [COL Stop hook](../plugins/col/scripts/col/hooks.py). It checks the hook response and the audit log. **COL catches the stale report. The test rerun catches the bug.** The script performs the repair. No model generated the messages.

### Verified with COL 0.5.1

On 29 December 2026, Python 3.12 and 3.13 reproduced [all three decisions](expected-output.txt) with [`41fa675`](https://github.com/cihanatak/lr-memory/commit/41fa67505fa543bf216593beff269620c60bf3e9). This scripted case checks whether a result is current. It cannot estimate how often agents make the mistake.

On 29 December 2026, the [repository test suite](https://github.com/cihanatak/lr-memory/actions/runs/52416394103) passed **405 tests in each of six configurations** across Linux, macOS and Windows.

[LR Memory 0.4.0 · Separate reader](https://github.com/cihanatak/lr-memory/blob/41fa67505fa543bf216593beff269620c60bf3e9/bench/recall/README.md) · In a pre-release study on one author’s mostly Turkish private index, two blinded model judges agreed that the reader retrieved supporting sources for 39 of 46 questions, compared with 25 for one-shot search. They assessed only the sources. This measure was added after the original test. On that test, the reader found a source near the labelled row for 27 questions versus 17 for one-shot search, short of the target of 30. Estimated total token use was higher with the reader. The offline demo uses the local cue and does not run this study.

[Screen check replay](https://github.com/cihanatak/lr-memory/blob/eb254e2859a114bdf1dbb124847219ea650e2688/plugins/col/README.md#what-was-measured-and-what-was-left-out) · In a separate replay of 2,783 turns from the author’s own work (seven weeks, mostly browser games), two models reviewing cases blind judged 6 of 7 prompts warranted with COL 0.4.1, up from 4 of 8 with 0.4.0. The remaining prompt followed a metadata edit. The same turns informed the fix, so precision on new work is unknown. The replay did not measure whether agents actually looked at the screen when prompted. On 40 held-out closing messages, the judges agreed on 39 and both versions matched their verdict on 35. On the 97 messages used for tuning, matches rose from 73 to 84.

### What if the number is real but describes the wrong thing?

A report put 44,492 jobs in the queue. That number counted all candidates. Only about 5,400 were waiting. The optional `/col:refute` command asks a second model to compare an answer with the session record. It uses Claude tokens and can send the answer and relevant excerpts to the model. The offline demo above never calls it.

In an [earlier pilot documented at `f014376`](https://github.com/cihanatak/lr-memory/blob/f0143761dabf0c503c53aaaddc2a22b7971e21ad/bench/refute/README.md), a reviewer flagged 16 of 24 answers for correction. Model judges evaluated the original and revised versions of those 16 answers without knowing which was which. Excluding deliberately altered numbers, they counted **16 misleading sentences before correction and 7 after**. Eight answers improved, two got worse and six stayed the same. The sample comes from one user (two-sided sign test, p = 0.11).

[COL 0.5.0 · Background review](https://github.com/cihanatak/lr-memory/blob/f16952deb69d501059274584aa262b0ecf7fb265/bench/refute/README.md) · On 30 further answers from the same author, model judges upheld 40 of 56 objections (71%, 95% interval 57–83%). Only one judge assessed 14 objections. In a replay, the conversation would have paused 7 times instead of 25 if only objections that could change a decision triggered a pause. The author chose the rule after seeing these answers and replayed it on the same sample. Background review is off by default and uses Claude tokens when enabled.

## What would you test next?

Suppose a developer reruns only the test for 50. Which claim would you accept about the whole suite? [Suggest a small counterexample](https://github.com/cihanatak/lr-memory/issues/new?title=COL%20example%3A%20). Include only invented filenames, the order of actions and the sentence to check. Keep private code, transcripts and credentials off GitHub.

## Use COL in Claude Code

Read the [hook behavior, settings and limitations](https://github.com/cihanatak/lr-memory/tree/main/plugins/col) before enabling it. In Claude Code, run these two commands and restart the session.

```text
/plugin marketplace add cihanatak/lr-memory
/plugin install col@living-runtime
```

For the full plugin you’ll need Python 3.9+, Git and `sh` (Git Bash on Windows). Keep your usual CI checks.

[Explore LR Memory](https://github.com/cihanatak/lr-memory#lr-memory) · [See the Mind panel](https://github.com/cihanatak/lr-memory/tree/main/plugins/mind) · [MIT license](../LICENSE)
