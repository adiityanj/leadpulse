# A two-minute agency walkthrough

Before sharing your screen, run `python -m showcase --db rehearsal.db` with a fresh filename. Open http://127.0.0.1:8765 and paste the temporary staff key privately. Share only the browser tab. Confirm **fixture-v1**. This rehearsal runs locally. **Evaluation ↗** shows a saved comparison from 1 January 2027, including a separate live Gemini run. Opening it makes no model calls.

For every new sample, check **I consent to this synthetic intake** and click **Submit request**.

| Time | Screen action | Narration |
|---|---|---|
| 0–12 s | Choose **Supported** and submit. Point to **fixture-v1**. | “This local demo uses synthetic requests for a fictional company. Let’s follow a question from the FAQ to the helpdesk.” |
| 12–28 s | Point to **KB-01**, the draft and zero tickets. Click **Approve → sandbox**. Scroll to **Event history**. | “The draft quotes the 14-day policy. Staff can edit, reroute or reject it. Approval creates the job. Now the sandbox has one ticket. Nobody received a message.” |
| 28–43 s | Submit **Unknown**. Select **Specialist** and **Save edits**. | “The FAQ says nothing about hosting in India. The draft stays blank, and a specialist can take over. That decision is recorded here.” |
| 43–65 s | Submit **Timeout**, approve and scroll down. Wait for **Delivered**. Point to the job ID. | “The sandbox saved the invoice response but lost the confirmation. The worker waits two seconds and retries with the same job ID. The connector finds the original ticket. Two attempts, one record.” |
| 65–77 s | Click **Replay duplicate**. Show the final event and ticket count. | “Now the original webhook arrives again. The request ID catches that duplicate before it can create another job.” |
| 77–98 s | Click **Evaluation ↗**. Follow **Correct decisions** across the three columns. | “Here’s a saved benchmark on 34 held-out synthetic questions. First-hit retrieval got 14 decisions right. Our rules got 28. In a separate live run, Gemini checked only the 14 drafts the rules proposed. Together they scored 30 out of 34.” |
| 98–118 s | Point to **Unsupported drafts**, **Draft coverage** and the Gemini finding. | “Gemini blocked both unsupported drafts and kept all 12 supported ones. For example, a trial length doesn’t answer a data retention question. We still missed four decisions. This is one small test. Which failure should we reproduce in your workflow?” |

### If the founder asks for the numbers

Expand **Run details and local tests**. The 44 questions comprised 10 development cases and 34 held-out cases. The model reviewed 3 development drafts and 14 held-out drafts, using 727 tokens across the completed run. The other 27 cases stopped at the rules. Billed cost was unavailable. Median model-check time was 962 ms across 14 held-out calls. The p95 of 3,092.2 ms is the slowest of those calls, excluding pacing and delivery.

The combined score requires both the right intent and the right citation or abstention. The remaining misses were three withheld drafts on questions labeled answerable and one incorrect intent despite a correct abstention. Zero unsupported drafts were observed among 19 questions that required abstention. Only two of those reached Gemini. The 10 local workflow drills are separate from the model benchmark. Keep human review in place.

**Optional follow-up.** Close the evaluation. Submit **Permanent**, approve and select **Exceptions** in Queue. The simulated 422 leaves zero tickets and a staff reconciliation event. **Conflict** shows two incompatible policies. Both paths are safe to explain without switching on a model.

## Founder pitch

I help AI agencies reproduce one recurring workflow failure, fix it and prove the change in a sandbox. We agree on redacted cases and acceptance criteria first. You get a rerunnable comparison, the code and a recovery walkthrough your team can use when a client asks what happened.

## Three discovery questions

1. Which exact step breaks, and what do staff see when a request times out, repeats or lacks evidence?
2. How do you measure success today, and what result on a fixed set of cases would justify accepting the fix?
3. Can you authorize representative redacted examples and provide a sandbox with scoped access, stable event IDs and a way to inspect downstream records?

See the [one-page scope](SPRINT_OFFER.html). Start with a diagnostic if the failure is still unclear. The $2,000–$2,500 sprint is for an agreed failure in one existing workflow. A separate $5,000–$7,500 core project needs discovery. Keep larger $10,000–$15,000 estimates internal until proof and scope warrant them. All ranges are hypotheses.
