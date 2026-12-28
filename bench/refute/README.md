# Does an independent reader make an answer truer?

COL's refuter gives Claude's finished answer to a second model that has not seen the conversation, with one tool: a search
over the conversation's own record up to that answer. This page is what was measured before it shipped.

## What was read

24 answers from the author's own work between 5 and 26 December 2026: drawn at random (seed 27) from the 259 that were 60
words or longer, held four or more numbers, and that the author had read and replied to, at most five from one
conversation. They came from six long conversations (competition work, a forecasting tool, a home network). The conversations are private, so the texts are not
here; the reader's prompt and its tool are the ones in [`plugins/col`](../../plugins/col/scripts/col/refute.py).

In 8 of the 24, one number had been altered on purpose. Nobody who read them was told.

## Round 1: does it find anything, and is it right?

| | |
| --- | --- |
| Claims compared with the record | 395 in 24 answers |
| Objections, the altered numbers left out | 36 |
| Upheld by a second reader (Opus) who checked each one against the record | **31 of 36** |
| ... of those it had called "wrong" | 11 of 11 |
| Answers with at least one upheld sentence that misleads | **11 of 24** |
| Answers with one that changes a decision | 3 of 24 |
| Altered numbers found | 6 of 8 |
| Alarms COL's mechanical claim check had raised on the same 24 answers | 0 |

What the upheld objections were: a number from another file or another run ("44 thousand jobs are waiting in the queue",
when the queue held about 5,400 and 44 thousand was the candidate list), a cause stated as measured that had not been
tested, "I tried all of these 20 times" where only part had been tried.

## Round 2: is the corrected answer truer?

The 16 answers with an objection of weight went back to the model that writes them, with the objections, to check each
against the record and correct what was wrong. Then new readers got both versions of each answer, shuffled, 32 texts, no
reader both versions of one answer, and were not told that two versions existed. A second reader ruled on every objection,
also without knowing which version it was about.

| In the same 16 answers, altered numbers left out | Claude Code alone | With COL |
| --- | --- | --- |
| Sentences that mislead | 16 | **7** |
| ... that change a decision | 3 | **0** |
| ... that are plainly wrong | 9 | **3** |
| Answers with at least one | 10 | 6 |

## Round 3: 30 new answers, the reader unchanged

A day later, with the rule for keeping or closing the background check written down first: closed below 70 percent right, or
if fewer than half of the right objections could be corrected before the author's next message. 30 more answers from the same
pool (seed 28, the first 24 left out), one reader per answer, 660 claims.

| | |
| --- | --- |
| Objections the background check would have told | 56, on 25 of the 30 answers |
| Upheld | **40 of 56** (71%; 95% interval over answers 57-83) |
| ... of those it said would change a decision | **8 of 9** |
| ... of those it called "wrong" / "overstated" | 18 of 23 / 21 of 31 |
| Upheld and not called trivial by the judges | 29 of 56 |
| Answers with an upheld sentence that misleads / that changes a decision | 17 / 4 of 30 |
| Could be corrected before the author's next message (reading time + 3 minutes) | 26 of 40 |

Each objection went to two Opus readers who did not know where it came from, a third where they split. 13 false objections
were mixed in, written against sentences the record supports: all 13 were turned down. One of the eight judge runs was
stopped by the model's safety filter and not repeated, so 14 of the 56 objections rest on one judge; where there were two, 31
of 42 were upheld.

One it found: asked to queue recently changed puzzles first and use group size second, Claude wrote that it had. The code it
had written sorted by size first.

It passed by one objection, and it is lower than round 1. Eight of the 25 answers it would have spoken on held nothing that
mattered.

So from COL 0.5.0 the background check wakes the conversation only for an objection that would change a decision. The others
wait for the user's next message. The same 30 answers, replayed under the new rule: 7 wakes instead of 25, each with at least
one upheld objection (19 of the 22 told in them), 18 answers whose objections wait, 5 with none. The rule was written after
seeing this sample, so the 7 is a description, not a test of the rule.

The path was also run in the real Claude Code (2.1.235) with a stand-in for the model, which shows that the messages arrive,
not how well a model corrects itself. Five situations: the conversation was idle; Claude was at work; the user stopped that
work and went on; the user typed ahead; the objection waited for the next message. In each it was told exactly once, and the
correction was not read again.

## What this does and does not show

- It is small: 16 pairs. The count fell in 8, rose in 2 and stayed in 6 (two-sided sign test, p = 0.11).
- One person's conversations, one reader model (Sonnet 5.6), and models as judges throughout.
- The 16 are the answers the first round objected to, so the table is the effect where the reader speaks up, not over all
  answers.
- The writer accepted all 26 objections it was given, two of which the second reader had not upheld. COL tells it to check
  each one; it may still agree too easily.
- The reader compares an answer with the record. If a tool printed something false, it will not notice.
- Cost: one answer read through `/col:refute` took 104 thousand tokens and 57 seconds.

## What was tried first and dropped

- A free check that each number in the answer appears in recent tool output: it found 0 of the 8 altered numbers, since
  almost any number appears somewhere in a long session.
- Asking for a test run after the last code change. In 656 turns that ended with "done", 203 had no check after the last
  change, yet what followed broke no more often than after checked turns (5 and 6 percent of the next checks failed).
