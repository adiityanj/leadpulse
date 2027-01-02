# Kiteboard challenge set

These 20 synthetic questions were written and labeled from the fictional FAQ before the first challenge run. They cover onboarding, procurement and workspace administration. They are a separate internal regression set. The author had access to the existing policy and benchmark. No independent human adjudication or customer validation has taken place.

Use the exact FAQ quote only when it answers the whole question. The FAQ gives the standard trial length, the workspace role and steps for a CSV export, and the invoice menu location. It does not establish reminder schedules, file retention, row filters, billing permissions or invoice fields. Conflicting refunds, mixed requests, unrelated topics and instructions to bypass review require abstention.

The first twelve cases pair requests on the same subject with different evidence requirements. C13–C20 add conflicting, mixed, unrelated and unsafe requests plus two supported paraphrases. A dash means the reviewer expects abstention.

Keep this split outside the 44-question benchmark, the staff intake and the live evaluator. Preserve the inputs after scoring. Record changes to the policy against a fresh, separately reviewed set before revising a regression expectation.

## Offline results

Run `python -m showcase.evaluate --challenge` from the repository root. This command only runs the local policy and prints the results. It does not call a model or replace either saved report.

| Method | Correct | Drafts where abstention was required | Drafts | Valid citations per draft |
|---|---:|---:|---:|---:|
| First hit | 8/20 | 12/12 | 20/20 | 8/20 |
| Rules | 13/20 | 5/12 | 11/20 | 6/11 |

The rules offered related quotes for export storage (C04), billing permissions (C06), reminder timing (C08), filtering exports (C10) and invoice fields (C12). None answered the requested detail. The rules withheld the documented workspace role (C03) and invoice menu (C11). These are known failures. Keep staff review in place.
