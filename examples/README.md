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

This is one reproducible case with COL 0.2.4. It cannot tell you how often coding agents make this mistake or whether a passing suite covers every requirement.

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
