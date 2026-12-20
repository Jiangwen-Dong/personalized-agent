# Qwen integration report

**Question.** Can a small local model choose and combine tools, remember only confirmed facts and keep a checklist usable across turns?

**Setup.** The original [agent core](https://github.com/Jiangwen-Dong/personalized-agent/commit/3eb052f) ran on one RTX 3090 with the pinned [Qwen setup](agent.md#live-qwen). Greedy decoding, up to 384 generated tokens per decision, at most four tool attempts and one final answer. No user files, real calendars or external APIs. Each suite used a temporary database. Memory confirmation and checklist updates in the scripts represent explicit human actions.

| Synthetic checks | Initial | After development | What the checks require |
| --- | ---: | ---: | --- |
| [Integration](../checks/live.py) | 14/15 | 15/15 | Tool path plus per-case answer or state checks, including corrected and revoked memories |
| [Transfer prompts](../checks/transfer.py) | 5/10 | 10/10 | Exact action sequence, expected answer patterns and checklist length |
| Separate audit prompts | 7/10 | Untuned | Same checks on a fresh set written after the policy was frozen |

These are single runs on small hand-authored fixtures. The first two sets informed the design. Treat them as regression checks. The audit is a better signal about unseen phrasing, with substantial uncertainty. **Do not interpret any of these as general task accuracy.**

## How a failure changed the design

The original model tried to calculate before it had received search results. It emitted two calls at once with invented operands. The parser rejected the entire message. Stopping generation at the first closing tool tag let the model see 17 successes from 29 trials before choosing a calculation. The final run produced 58.62%. Guessing the percentage without using the calculator would still fail the required process check.

Other changes came from the transfer prompts. The host binds schedules to stated intervals, offers a lookup hint for matching record labels and adds a calculation hint for numeric lookup requests. A model that selected the correct tool with an incorrect schedule could therefore receive a correct answer from the host. Look for `bound` on the event. Memory drafts, schedule results and checklist progress use host-rendered state. These are system-level scores.

Across the 15 integration cases the frozen run used 13,884 input and 639 generated tokens, counting repeated context. Median turn time was 699 ms, excluding model load. A repeat after adding version checks between model decisions reproduced all three suite scores and token totals with a 709 ms median. The first development run used 21,134 input and 884 generated tokens. Multiple changes occurred between runs, so the difference cannot be assigned to a single change. No monetary cost was measured.

## Inspect the misses

| Untuned prompt | Observation | Diagnosis |
| --- | --- | --- |
| What should I bring to the pool? | The answer included goggles but never looked up the saved swimming gear. | A keyword-only answer grader would miss the failure to retrieve. |
| Make a three-step museum itinerary | Four malformed proposals, no stored checklist | The answer mentioned a plan. No state was created. |
| Give the numerator and denominator for the evaluated split | Correct source ID, wrong numerator of 101 from training instead of 11 from validation | Retrieval succeeded. A citation alone did not guarantee a supported claim. |

Even passing checks can hide problems. A workshop subject line included a placeholder. A response to a missing fact asked for irrelevant personal details. Manual review is still valuable. Avoid sharing additional identifying information in response to an unnecessary clarification.

## Reproduce

Use the [model environment](agent.md#live-qwen) and run the following commands from the project root.

```sh
python3 -m checks.live
python3 -m checks.transfer
python3 -m checks.transfer --audit
python3 -m checks.browser --qwen
```

The commands reproduce the current policy. Initial results describe the earlier development runs. The Playwright check uses a real browser, a temporary server and a synthetic workspace. It verifies calculation, planning, step completion, memory review, a fresh chat with memory off, recall after enabling access, and deletion. The offline browser check also covers attachments, inert HTML text, ratings, navigation and deletion. Latency and generated output may vary. Keep this audit set frozen and prepare fresh cases before making another generalization claim.
