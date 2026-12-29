# Does a separate reader find the past better?

LR Memory's `recall` skill used to tell Claude how to search the record of past sessions, and Claude searched from inside
its own long conversation. Since 0.4.0 the skill hands the question to a small reader (Sonnet, one tool: Bash) that searches, opens
what it finds, searches again when the evidence does not answer the question, and brings back the answer with its source.
This page is what was measured before the change.

## The questions

46 real messages from the author's own work, all written before 7 November 2026. Each one leans on something said, decided or done
earlier that was not in the conversation's context at that moment, and what it leans on had been labelled in November, before
this test was thought of. The record behind them is private, so the texts are not here.

Every search saw the record only up to the moment of the message.

- **One-shot search.** A model (Opus) read the message and the three turns before it and wrote two queries. The first
  three hits of each count, up to six sources.
- **The reader.** It read the same message and turns, could run up to 12 searches or openings per question, and gave back at most three
  sources.

## The result

Two judges (Opus), each on its own, opened the sources of both lists for every question. They were told what the message
refers to and not which list came from which method. A list counts when both said that its sources hold what the message
leans on.

| | One-shot search | The reader |
| --- | --- | --- |
| Questions whose sources hold the answer | 25 of 46 | **39 of 46** |
| ... only this method got it | 1 | 15 |

Sign test on those 16: p = 0.0005. The judges agreed on both lists in 42 of 46 questions. By a stricter yardstick, written
down first, it was 27 against 17, and 30 had been asked for: see below.

**Cost.** About 180,000 tokens a question, nearly all of it the reader's own small context read again. When the long conversation
did its own searching, it read 346,000 tokens on average for each job (74 jobs in December, 1.55 calls each, counted with the
context of each call). Asking the reader costs one such call as well, about 205,000 tokens at the median, so the total is
somewhat higher, not lower. The gain is in the answer, not in the bill.

## What it does not show

- The first yardstick, written down before the run, was stricter: a source within 40 rows of the one labelled in November, in at
  least 30 of 46. The reader reached 27 and the one-shot search 17, so by that yardstick it had not passed. The blind judging
  was added after that result and before it was run, with its own thresholds, because another row can hold the same fact.
- The judges did not know which list came from which method, but the one-shot lists held up to six sources and the reader's up to
  three, so a judge could have guessed.
- They judged the sources, not the sentence the reader writes from them.
- The one-shot search did not get a second try. A model that keeps searching in its own context would do better than 25, and
  would pay for it with that context.
- The reader ran on the author's private index, which this plugin's index is a port of. One person's record, mostly Turkish.
- Whether Claude asks when it should. The [cross-session bench](../cross_session/DESIGN.md) found that a model that does not know what
  it is missing does not search. The hook that searches with every prompt is there for that.

## Found on the way

The reader is told to open what it finds, and opening did not show it: the command printed the first 1,200 characters of the row, and
an agent's report not at all. On 100 hits drawn at random from the author's record the words searched for were visible in 48 of the
opened rows (summaries 0 of 25, reports 4 of 25). `show` now opens a long row at the words it is given: 99 of 100. The 39 of 46
above was measured before this was fixed.

## Tried the same day and dropped

The thresholds were written down first in both cases.

- **A reader that lists the user's requests still open.** At 22 moments just before the user complained that something had
  been said before, it found an open request at 4 (needed: 11). Most of those requests had been carried out; the result was not good enough.
- **A reader for causes.** It read 27 past messages that named a cause, 13 of them later proved wrong, and listed the causes the record
  had not separated from a rival. It wrote 1.5 objections per message on the wrong ones and 1.8 on the others: it could not
  tell them apart.
