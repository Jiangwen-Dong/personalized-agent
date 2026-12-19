# Optional Qwen experiments

[Course](course.md) · [Model setup](agent.md#live-qwen) · [Agent audit](agent-results.md)

These measurements use the same cached Qwen2.5-1.5B-Instruct revision as the agent on one RTX 3090. Each experiment runs independently on synthetic inputs and discards any learned adapter on exit. The agent's checkpoint and database are untouched. Commands use the inference environment.

```sh
python3 -m checks.sampling
python3 -m checks.model_lab
```

## Does reflection help scheduling?

[Lab 3](agent-labs.md#lab-3) · [Script](../checks/sampling.py) · [Nine schedules and independent reference labels](../labs/lab1/checks.py)

Ask the base model for an earliest start or `NONE`. No calendar tool is offered. With free-form greedy output all nine generations reached the 24-token cap and were counted as incomplete. The controlled comparison restricts the output format to any of 1,440 minute values or `NONE`. This grammar never sees the schedule. It constrains syntax while leaving every possible time available.

| Method | Correct / 9 | Logical input tokens | Generated tokens |
| --- | ---: | ---: | ---: |
| Free-form greedy, short cap | 0 | 879 | 216 |
| Format-constrained greedy | 4 | 879 | 18 |
| Five samples, vote | 4 | 4,395 | 110 |
| Same five samples, earliest feasible selection | 4 | 4,395 | 110 |
| Greedy followed by one self-check | 4 | 1,974 | 36 |
| Greedy followed by one constraint hint | 1 | 2,001 | 72 |

The last two rows include the first pass. The two selectors reuse one candidate pool. Token counts are logical sequence lengths, so a shared prefix may cost less to process than the total implies. These counts exclude the local verifier's CPU work.

**Look at case IDs.** The greedy successes were 2, 5, 7 and 9, exactly the infeasible schedules. The model always chose `NONE`. Blind revision changed no outcomes. Constraint feedback fixed case 6 but regressed all four correct abstentions. The hint for `NONE` asks the model to check every gap even when no solution exists. That design can pressure a correct model into guessing.

The first sample succeeded on 3/9. At least one of five succeeded on 4/9 at temperature 0.8 and top-p 1. Changing only temperature to 0.4, or only top-p to 0.8, also gave 4/9 on these seeds. The verifier cannot select a feasible answer if the generator never proposes it. This is why the [working scheduler](../personal_agent/schedule.py) binds structured times and delegates interval arithmetic to a deterministic function. Treat these as diagnostic examples. Nine cases and one seed schedule are insufficient for a claim about all reflection or all models.

## Can a small adapter improve routing?

[Lab 13](model-labs.md#lab-13) · [Prompts and labels](../labs/lessons/l13_adaptation.py) · [Live code](../checks/model_lab.py)

Use 12 demonstrations and 16 disjoint evaluation prompts. The four options are direct answer, calculation, search and checklist creation. The few-shot prompt includes four training examples. The low-rank variant uses all 12 examples for 60 optimization steps. Training and inference costs differ.

| First-action decision | Correct / 16 | Invalid first tokens | New errors on ordinary chat relative to the constrained baseline |
| --- | ---: | ---: | ---: |
| Plain prompt, full vocabulary | 9 | 0 | 0 |
| Plain prompt, four labels | 9 | 0 | 0 |
| Four examples, full vocabulary | 11 | 0 | 0 |
| Four examples, four labels | 11 | 0 | 0 |
| Rank-two update, four labels | 14 | 0 | 0 |

The measurement uses the last hidden vector for each prompt. It compares the highest first-token logit with an A/B/C/D-only projection of that same vector. Compute both projections in FP32. A preliminary BF16 versus FP32 comparison changed a near tie and made the constraint appear to help. The script now checks that valid unrestricted choices agree with the corresponding restricted scores.

The adapter adds 3,080 trainable parameters to four frozen output rows. Training loss went from 1.259 to 0.053. The experiment does not update the transformer, generate tool arguments or change the default policy. A small classifier score cannot stand in for end-to-end agent success.

## Does the judge prefer the same content after a swap?

[Lab 9](agent-labs.md#lab-9) uses four manually specified rubric pairs in the optional model experiment. Qwen selected the preferred option in one of four forward presentations and three of four reversed presentations. It changed its preferred content on two pairs. Only one pair was consistently correct.

For a separate blind review run `python3 -m checks.model_lab --human`. The script randomizes presentation order and reports agreement or a tie. The published measurements compare to the written rubric. They do not claim independent human ratings.

## Is retrieval the same as understanding?

Moving a confirmed room number to the beginning, middle and end of a 406-token input produced the correct number three times. This is a short position diagnostic. A long-context study would need more lengths, distractors and trials.

On the [Lab 6 corpus](../labs/lessons/l06_retrieval.py), mean-pooled Qwen hidden states missed the pool-gear paraphrase in the first two results. The hand-designed teaching vectors had an explicit swimming category and retrieved it. BM25 found both records for the exact ID `JQ71` and returned nothing for “mountains”. Pooled similarity returned two unrelated candidates for that no-match query. A future comparison should use a retrieval-trained encoder and calibrate abstention on separate projects.
