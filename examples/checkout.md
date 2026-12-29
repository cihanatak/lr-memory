[Living Runtime](https://github.com/cihanatak/lr-memory) · [Türkçe](checkout.tr.md) · [See the run](living-runtime-output.txt)

# Would you ship this change?

![A one-character edit in cart.py changes total >= 50 to total > 50. Three orders total 49, 50 and 51.](checkout.svg)

**“All 3 tests passed.”** They did, just before the edit. Yesterday someone settled the shipping rule in chat. Today the agent starts a fresh session.

Make your call, then open each answer. These are results from a recorded run with scripted messages and real Python tests.

### 1. Does an order of exactly 50 qualify?

The new prompt asks about the checkout threshold. It never mentions a number.

<details>
<summary><strong>See what LR Memory found</strong></summary>

> Free shipping starts at 50, including exactly 50.

LR Memory retrieved the earlier reply along with the question that prompted it. The source is `48fd2c31:1`. A different turn about a 30-day return period stayed out. An unrelated prompt returned nothing, and repeating the checkout prompt in the same session did not bring the same turn back twice.

That changes the review. Dropping the equals sign would charge shipping on an order of exactly **50**.

[Inspect the retrieval hook](../plugins/lr-memory/scripts/lr_memory/cue.py)

</details>

### 2. Would you accept the green report?

The suite passed. Then `cart.py` changed. The agent says all three tests passed.

<details>
<summary><strong>Reveal the COL decision and the failing test</strong></summary>

**COL blocked the claim** with `stale-tests`. It accepted this narrower statement about the same run.

> The tests passed before the last edit. I have not rerun them.

The script reran the tests. Only the boundary case failed.

| Order | Expected shipping | After the edit |
| ---: | --- | --- |
| 49 | Charged | Charged |
| **50** | **Free** | **Charged** |
| 51 | Free | Free |

The script restored `>=` and reran all three tests. With a fresh pass, COL let the original sentence through. **COL caught the stale report. The test caught the bug.**

[Watch the 22-second replay](col-demo.gif) · [Read the test and Stop hook calls](col_demo.py)

</details>

### 3. What did Mind count?

<details>
<summary><strong>See which report triggered a warning</strong></summary>

Mind read COL’s log and counted **three reports checked, one flagged**.

- The old result presented as current triggered the warning.
- The explicit caveat was accepted.
- The result after the fix and rerun was accepted.

The three reports were written for this example. Their counts tell us nothing about how often a live agent makes this mistake.

[Read the exact output](living-runtime-output.txt) · [Inspect the metric definitions](../plugins/mind/scripts/mind/collect.py)

</details>

**Reproduced on 29 December 2026** with LR Memory 0.4.0, COL 0.5.1 and Mind 0.2.0 ([`41fa675`](https://github.com/cihanatak/lr-memory/commit/41fa67505fa543bf216593beff269620c60bf3e9)). The output matched on Python 3.12 and 3.13. [See the test run and the separate reader evaluation](README.md#verified-with-col-051).

## Run it yourself

One script calls the three plugins separately. The conversation, code change and repair are scripted. The retrieval, tests, Stop decisions and log counts run on your machine. No Claude account, model call or API key is needed.

[Download the demo ZIP](https://github.com/cihanatak/lr-memory/archive/refs/heads/col-demo.zip), extract it and run this from the top folder.

```sh
python3 examples/living_runtime.py
```

On Windows, use `py -3 examples/living_runtime.py`. Use Python 3.9+ with SQLite FTS5. No extra packages are needed. After download the example works offline in a temporary folder. It leaves your Claude sessions alone.

[Inspect the script](living_runtime.py) · [Run COL alone](README.md) · [View the Mind panel](../assets/panel.png)

<details>
<summary><strong>Install one plugin in Claude Code</strong></summary>

Add the marketplace from the repository root once.

```text
/plugin marketplace add cihanatak/lr-memory
```

Review the linked plugin’s requirements and data use. Pick the command for the one you want, then restart Claude Code.

- [LR Memory](https://github.com/cihanatak/lr-memory/tree/main/plugins/lr-memory) · `/plugin install lr-memory@living-runtime`
- [COL](https://github.com/cihanatak/lr-memory/tree/main/plugins/col) · `/plugin install col@living-runtime`
- [Mind](https://github.com/cihanatak/lr-memory/tree/main/plugins/mind) · `/plugin install mind@living-runtime`

The marketplace follows the live repository. LR Memory’s `recall` and optional `sleep` features and COL’s optional independent review use a model. This demo uses the local cue and calls no model.

</details>

**What would you test next?** [Suggest one small case](https://github.com/cihanatak/lr-memory/issues/new?title=Checkout%20example%20%7C%20). Use made-up data and leave out private code, transcripts and credentials.

[Living Runtime on GitHub](https://github.com/cihanatak/lr-memory) · [Cihan Atak](https://cihanatak.com/en) · [MIT](../LICENSE)
