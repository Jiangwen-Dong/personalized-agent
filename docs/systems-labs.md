# Collaboration, multimodal inputs and deployment

[Course](course.md) · [Run the agent](agent.md) · [Live audit](agent-results.md)

Use the same `python3 -m labs N --quiz` workflow. Each lesson in this chapter uses the standard library. Only the optional live checks require additional packages.

## Lab 18

**Do multiple workers help?** [Experiment](../labs/lessons/l18_teams.py)

Two tables report pilot success counts. Comparing them requires both rows, compatible splits, verified numerators and denominators, and a shared budget. The coordinator can read serially, issue both lookups in parallel or give each isolated worker a structured task. Here the workers are deterministic functions in a thread pool. Simulated ticks separate the algorithmic schedule from actual thread timing.

| Policy | Calls charged | Simulated ticks | Result |
| --- | ---: | ---: | --- |
| Serial tools | 3 | 12 | +8.33 percentage points |
| Parallel tools | 3 | 8 | +8.33 percentage points |
| Two workers | 5 | 10 | +8.33 percentage points |

The ceiling is five calls in each mode. The worker version pays for two additional decisions, so it needs another source of value to justify that expense. For instance, workers might independently validate assumptions using different evidence. Duplicating a mistaken source gives no additional evidence.

**Practice.** Review the `Finding` fields and the `verify` checks. Try a duplicate ID, changed count, wrong split and a row outside the allowed set. Give the worker branch four calls. Which operation would it need to omit? Keep verification mandatory. For a live extension, grant each worker only its assigned records and evaluate the final state with the same oracle and total token ceiling.

**Explain.** If parallel reads already reduce latency, what matched comparison would isolate the benefit of a second agent? Compare the structured handoff with the [portable project handoff](../skills/project-handoff/SKILL.md).

## Lab 19

**Read a table twice.** [Experiment](../labs/lessons/l19_vision.py)

The exercise constructs a numeric table in text and as a binary raster. It uses known cell coordinates, five scanlines per digit and a dictionary of exact templates. You can inspect the corrupt image as ASCII. This baseline is deliberately restricted to two-digit cells and known layout. It makes each intermediate failure visible.

The target is 75% on the pilot row of page three. Reading 24 runs is an interpretation error if the requested unit was percent. A damaged glyph is an extraction error. Guessing a missing digit turns a detectable extraction failure into an unsupported claim.

**Practice.** Shift a column by one pixel, flip a bit or change a header. Grade recognized cells and complete claims separately. Verify page, row and units even when the digits are right. Explain why the same numeric answer on another page should fail a provenance check.

**Extend.** For a research paper, extract embedded text first when available. Preserve page and bounding box. Apply OCR or a [vision-language model](https://arxiv.org/abs/2304.08485) where needed, then compare with manually checked cells. Report character error, cell accuracy and claim support. This lab does not add PDF or image access to the assistant.

## Lab 20

**What survives an interruption?** [Experiment](../labs/lessons/l20_deployment.py) · [HTTP tests](../tests/test_web.py) · [Store tests](../tests/test_store.py)

A single turn has a read phase, a speculative phase and a commit. The store takes an authorized snapshot and releases the database lock. The model may inspect several tool results. Staged effects become visible only if the chat version is still current when the turn finishes.

1. Launch one test process on a disposable SQLite database. It exits after updating a row but before commit. Reopen the file and verify the initial state.
2. Cancel after a checklist tool event. Observe the event stream and the absence of a published turn.
3. Complete a turn and reopen the database. Retry the original version. The stale request must fail and exactly one plan must remain.
4. Apply a sample schema change to an in-memory backup, roll it back and inspect the columns.

**Practice.** Run `python3 -m unittest discover -s tests -p 'test_web.py'`. Trace a running request, an overlapping request and an explicit stop. The browser receives progress over newline-delimited JSON. It receives final saved text after commit. A streamed tool event alone cannot establish that a draft was published.

**Explain.** Optimistic versioning prevents reapplying the same stale request here. A caller who loses its response should reload state before trying again. An external write would need its own idempotency and reconciliation contract. A local SQLite transaction alone cannot roll it back. For a real migration, back up the stopped database, restore into an isolated directory and rehearse both directions before promotion.

## Lab 21

**Build a report someone else can reproduce.** [Experiment](../labs/lessons/l21_capstone.py) · [Measured report](agent-results.md)

Use `python3 -m labs 21`. A synthetic research project needs a three-bullet status update. A style sample contains 95%, which must never become a project fact. The harness projects the sample to its bullet count. A structured fixture policy then uses the same runtime and tools as the product.

| Case | Required evidence and behavior |
| --- | --- |
| Complete request | Use 18 of 24, calculate 75%, cite the request and say the evaluation is ongoing. |
| Approved table | Retrieve the result, calculate the percentage and cite the note ID. |
| Conflicting tables | Ask which row is authoritative. Avoid merging incompatible counts. |
| Revoked source | Ask for the count or report the gap. No lookup is allowed. |

The direct baseline passes two cases with one tool call. The selective reference passes all four with four calls. Count the cost of a successful lookup and the cost of identifying a conflict. These are controlled policy examples. Compare them with the [separate live Qwen audit](agent-results.md#inspect-the-misses).

**Practice.** Introduce a stale table, change one denominator and add a distractor from another split. Freeze a new set of cases before comparing policies. A response should fail if its facts are right but it touched an excluded source. Record an unmeasured side effect as unknown.

### Portfolio handoff

Write a one-page note in `local/` before sharing any reviewed synthetic result.

- **Question.** Which failure are you trying to reduce? Give one example, a baseline and a decision rule.
- **Controls.** Record the revision, model, prompts, split, seed, permissions, budgets, scoring method and hardware class. Exclude credentials and hostnames.
- **Results.** Give paired wins, ties and losses. Show failures, costs and uncertainty. Identify which behavior was scripted, learned or enforced.
- **Limitations.** Describe selection bias, small samples, unsuccessful cases and missing measurements. Distinguish a regression set from an untouched audit.
- **Reproduction.** Include commands, an expected invariant and a counterexample. Give another person the shortest path to finding the same flaw.

For a two-minute demonstration, save a fictional deadline, recall it in a fresh chat, correct it and revoke access. Show the action trace and what stays in the database. Finish with one case where a correct tool result still led to a wrong answer.
