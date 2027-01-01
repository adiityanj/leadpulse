# A two-minute agency walkthrough

Before sharing your screen, run `python -m showcase --db rehearsal.db`, open http://127.0.0.1:8765 and paste the temporary staff key privately. Share only the browser tab. Confirm **fixture-v1**. Use a fresh file for each rehearsal. For every new sample, check **I consent to this synthetic intake** and click **Submit request**.

| Time | Screen action | Narration |
|---|---|---|
| 0–15 s | Choose **Supported** and submit. | “Imagine your client asks how long a trial lasts. Kiteboard is fictional. This is LeadPulse running locally with synthetic requests and a fixed FAQ. I’m testing what happens between an answer and an integration.” |
| 15–34 s | Point to **KB-01**, the draft and zero tickets. Click **Approve → sandbox**. Scroll to **Event history**. | “The draft quotes the 14-day policy. Staff can change the response, send it to another team or reject it. Only approval creates the job. The local helpdesk now shows one ticket. Nobody received a message.” |
| 34–51 s | Submit **Unknown**. Choose **Specialist** and click **Save edits**. | “The incoming question is about hosting in India. There is no approved source for that, so the draft is empty. I can leave it with a specialist. You can inspect the routing decision here.” |
| 51–78 s | Submit **Timeout**, approve and scroll down. Wait for **Delivered**. Point to the job ID. | “Here the sandbox saved the invoice response but lost its acknowledgement. The worker times out, waits two seconds and retries with the same job ID. The connector finds the existing ticket. You can see two attempts and one record.” |
| 78–91 s | Click **Replay duplicate**. Show the final event and ticket count. | “That was a delivery retry. Now I’m replaying the original inbound event. It keeps the same request and the same ticket. This depends on a stable event ID and a destination that enforces it.” |
| 91–114 s | Click **Evaluation ↗**. Point to correct answers, unsupported drafts and coverage. | “On 34 held-out synthetic decisions, exact matches went from 14 to 28. Unsupported drafts dropped from 19 to two, but coverage fell to 14 drafts. These are fixture mechanics. Model quality and your actual failure rate are still open questions. Which failure would you want us to reproduce first?” |

**Optional follow-up.** Close the evaluation. Submit **Permanent**, approve and select **Exceptions** in Queue. The simulated 422 leaves zero tickets and a staff reconciliation event. **Conflict** shows two incompatible policies. Both paths are safe to explain without switching on a model.

## Founder pitch

I help AI agencies reproduce one recurring workflow failure, fix it and prove the change in a sandbox. We agree on redacted cases and acceptance criteria first. You get a rerunnable comparison, the code and a recovery walkthrough your team can use when a client asks what happened.

## Three discovery questions

1. Which exact step breaks, and what do staff see when a request times out, repeats or lacks evidence?
2. How do you measure success today, and what result on a fixed set of cases would justify accepting the fix?
3. Can you authorize representative redacted examples and provide a sandbox with scoped access, stable event IDs and a way to inspect downstream records?

See the [one-page scope](SPRINT_OFFER.html). Start with a diagnostic if the failure is still unclear. The $2,000–$2,500 sprint is for an agreed failure in one existing workflow. A separate $5,000–$7,500 core project needs discovery. Keep larger $10,000–$15,000 estimates internal until proof and scope warrant them. All ranges are hypotheses.
