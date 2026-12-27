---
name: refute
description: Has an independent reader check Claude's last answer against this conversation's own record - every number, duration, "I did X" and stated cause - and correct what does not hold. The reader is a fresh subagent that has not seen the conversation; it gets the answer and one tool, a search over the transcript before that answer, and its aim is to refute. Use when the user is about to rely on an answer or doubts it, for example "are you sure?", "check that", "verify your last answer", "is that number right", "emin misin", "bunu kontrol et", "son cevabını doğrula"; and before a decision that rests on a report with numbers.
---

# Check the last answer against the record

1. Print the reader's brief:

   ```bash
   sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" refute "${CLAUDE_SESSION_ID}"
   ```

2. Give it, word for word, to one new subagent (a cheaper model such as Sonnet is enough). Add nothing of your own: no
   opinion on the answer, no hint about what is right. Your view would become the reader's.
3. Check each problem it returns yourself, with the `evidence ... read <row>` command from the brief. Drop the ones the
   row does not bear out.
4. Tell the user, in their language: how many claims were checked, then each sentence that was wrong and what is true.
   If nothing was, say that the answer holds against the record. Do not rewrite the whole answer.

What the reader cannot see is whether a tool's output was itself wrong; it compares the answer with the record only.
