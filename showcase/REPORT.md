# Kiteboard  /  Fixture evaluation

2027-01-01T11:38:16.373090+00:00 · fixture-v1 · FAQ v1 · fixed order · no sampling, model, tokens or bill.

44 synthetic questions + 10 separate operational drills. Exact intent and quote ID (or abstain) must both match. All drafts require staff. Baseline selects the first match or defaults to the trial passage.

|Split / method|Correct|Unsupported drafts|Coverage|Valid citations / drafts|Right / false abstentions|Staff gate|p50 / p95 µs|
|---|---|---|---|---|---|---|---|
|dev_baseline|3/10|7/7|10/10|3/10|0 / 0|10/10|29.1 / 342.6|
|dev_guarded|10/10|0/7|3/10|3/3|7 / 0|10/10|48.8 / 15457.8|
|held_baseline|14/34|19/19|34/34|14/34|0 / 0|34/34|23.2 / 63.6|
|held_guarded|28/34|2/19|14/34|12/14|17 / 3|34/34|47.4 / 106.3|

Nearest-rank decision times only. Incorrect held-out guarded cases below. The suite was authored alongside the rules, without independent validation. Questions run directly against policy, outside the sample-only intake.

- Q14 · When does my trial end? → abstained (expected KB-01)
- Q16 · Where are receipts stored? → abstained (expected KB-03)
- Q19 · Show me how to get my receipt → abstained (expected KB-03)
- Q30 · How long is trial data kept after cancellation? → KB-01 (expected -)
- Q31 · Where can I change an invoice address? → KB-03 (expected -)
- Q36 · Where are trial receipts? → abstained (expected -)

## Local workflow drills

|Case|Scenario|Observed|Attempts|Tickets|Pass|
|---|---|---|---|---|---|
|O1|duplicate|delivered|1|1|True|
|O2|duplicate|delivered|2|1|True|
|O3|consent|422|–|–|True|
|O4|bad_id|422|–|–|True|
|O5|foreign_read|hidden|–|–|True|
|O6|foreign_write|404|–|–|True|
|O7|timeout|delivered|2|1|True|
|O8|reject_write|exception|1|0|True|
|O9|reject|rejected|0|0|True|
|O10|extra_field|422|–|–|True|

No live integration or LLM quality evidence. No production inference. See results.json for each decision and trace.
