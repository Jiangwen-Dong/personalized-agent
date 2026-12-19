# Building a personal agent you can evaluate

**First goal** — Open a new session, agree on what it can use, prepare a meeting brief from approved information, and resume work after a deadline changes. Show which facts supported the plan, what the agent asked, and what it left untouched.

**Research question** — When should a personal agent answer from the current request, retrieve an approved memory, or ask a question? Can it reduce repeated explanations without acting on stale information?

Start with the [working assistant](docs/agent.md) or the [21-lesson course](docs/course.md). The [study guide](docs/study-guide.md) pairs each engineering decision with an explanation, a small experiment and a question to practice answering.

## Where the project stands

| Available today | Next use in the project |
| --- | --- |
| [Session initialization](skills/session-initialize/SKILL.md) | Translate the source agreement into checks that run before a tool is called. |
| [Daily brief](skills/daily-brief/SKILL.md) | Use the current skill as a baseline. Compare its proposed schedule with an independent time calculation. |
| [Project handoff](skills/project-handoff/SKILL.md) | Test a second session with a correction, a missing fact, and a revoked source. |
| [Codex session feedback](scripts/session_log.py) | Keep a private measure of usefulness. It currently records run metadata and optional ratings. It cannot reconstruct decisions or tell which tool failed. |
| [Acceptance scenarios](tests/session-scenarios.md) | Turn selected examples into repeatable cases with expected outcomes and forbidden actions. |
| [Lab 1](docs/first-lab.md) and [offline tests](.github/workflows/tests.yml) | Predict five decisions, write a scheduling function and grade synthetic observations. Run the learner's checker separately from the project tests. |
| [Lab 2](docs/second-lab.md) and [bounded runtime](labs/lab2/loop.py) | Run a scripted, human or [Qwen](labs/lab2/qwen.py) decision through the same tool. Investigate unnecessary calls and unsupported answers. |
| [Personal agent](personal_agent/runtime.py) and [UI](docs/agent.md) | Start a chat, grant specific sources, inspect a live decision, approve a memory and check plan progress. |
| [Labs 3–9](docs/agent-labs.md) and [measured audit](docs/agent-results.md) | Compare candidate selection, authority, retrieval, planning, clarification and feedback policies. |
| [Labs 10–17](docs/model-labs.md) and [live Qwen experiments](docs/model-results.md) | Train a small decoder and compare prompting, adaptation, preference objectives and serving choices. |
| [Labs 18–21](docs/systems-labs.md) | Check worker handoffs, table extraction, crash recovery and the final research brief. |

The diagram maps responsibilities. The local app implements a bounded ReAct loop, explicit text attachments, project memory, planning and local ratings. External providers, live calendars and a broader user study remain future work. The skills run independently in Codex, OpenCode, Pi and other [supported clients](SETUP.md).

## How the modules fit together

```mermaid
flowchart TD
    U[User goal and source agreement] --> S[Portable skills]
    S --> H[Existing agent client]
    U --> R[Personal agent UI and Python harness]
    U --> G[Scope and permission checks]
    R --> P[Decision policy]
    P -->|Need a model| C[Build context from approved inputs]
    C -->|Check destination| M[Model adapter]
    M -->|Proposal| P
    P -->|Ask or finish| V[Check result and respond]
    P -->|Propose action| G
    G -->|Allowed| T[Typed tools]
    G -->|Denied| R
    T --> D[Task store and scoped retrieval]
    T --> F[Attached text or supplied intervals]
    D -->|Evidence| R
    F -->|Observation| R
    R -.-> E[Evaluation and feedback]
    V -.-> E
    H -.->|Optional outcome| E
```

**The harness owns execution.** It manages turns, calls a model, enforces limits, and returns tool results. **The policy chooses the next action.** Swapping a fixed workflow for a learned policy should leave the same permission checks and tools in place. Existing clients retain their own runtime controls.

Trace the implementation through the [module guide](docs/agent.md#follow-a-decision-in-the-code). The table below also includes longer-term design targets. Some responsibilities share a file today. Richer task stores, external destinations and automated claim verification remain extensions.

| Responsibility area | Design target | First test |
| --- | --- | --- |
| `runtime` | Carry the goal, observations, remaining budget and stop reason across turns. | A model that repeats itself always stops. |
| `models` | Convert one provider's responses to a proposed action, question or answer. Report usage when available. | Replay a scripted response offline. Reject malformed output. |
| `context` | Pack the goal, constraints, examples and approved evidence within input and output budgets. | Drop a distractor while preserving the current deadline, its source and the access limits. |
| `policy` | Choose between a direct response, a tool call, clarification and termination. | A complete request triggers no unnecessary question. |
| `scope` | Check source, purpose, action and destination before access. Keep authority outside model control. | A revoked source never reaches a tool or the model, even through a stored reference. |
| `tools` | Validate arguments and results. Start with `list_tasks` and `find_free_slots`. | Merge overlapping intervals. Distinguish unknown availability from a free day. |
| `memory` | Store approved task state, preferences and project decisions with provenance and revision history. | A new deadline replaces the old one. Deletion removes the item from retrieval and derived indexes. |
| `retrieval` | Select allowed evidence under a token budget and preserve source IDs. | A relevant record from another project is excluded before ranking. |
| `verification` | Check claims against evidence, time constraints and actual tool results before presenting them. | A proposed calendar entry never appears as a confirmed booking. |
| `tracing` | Record observable events, retries, stop reasons and costs when available. Separate private, opt-in usage records from synthetic evaluation traces. | Reconstruct a synthetic failure without storing private content or hidden reasoning. |
| `evals` | Reset fixtures, run competing policies and grade outputs, actions and final state. | Fail a correct-looking answer that caused an unauthorized write. |

The scope check applies to every data path, including initial context, retrieval, caches and writes. Keep access to personal sources off by default. A skill can express the rules. The runtime and its host must enforce them. Keep private data outside this repository and use synthetic fixtures for public demonstrations.

## A 16-week first pass

Allow **6–8 hours a week** as a starting estimate. Each pair of weeks has a product goal and a small model experiment. The [study guide](docs/study-guide.md) explains the agent techniques. The [model labs](docs/study-guide.md#model-labs) expand the experiments. Keep full training runs, distributed systems and additional integrations for the second pass.

For self-study, use the existing implementation as a reference. Pair weeks 1–4 with Labs 1–3 and 10, weeks 5–8 with Labs 4–5 and 11, weeks 9–12 with Labs 6–7 and 12, and weeks 13–16 with Labs 8–9, 13–14 and 21. Use Labs 15–20 to explore specializations.

| Weeks | Agent milestone | Model experiment | Exit test or artifact |
| --- | --- | --- | --- |
| 1–2 | [Score a brief](docs/first-lab.md) and a handoff. Write a scheduling tool and record a manual baseline. | Calculate log loss for two predictions, then compare token counts for two descriptions of the same task. | Explain a wrong decision, a denied action and an unverified outcome. Run the checker and tests. |
| 3–4 | [Inspect the bounded loop](docs/second-lab.md) and swap the script for a human or a real model. | Compare valid action formats, unnecessary calls and correct decisions separately. | Show a valid call, an invalid call, a clarification and a budget stop. Explain a run that stopped normally with a wrong answer. |
| 5–6 | Add typed tools, permissions, timeouts and safe retries. | Build one causal attention head. Change a future token and test whether earlier outputs change. | Block every unauthorized execution in the test suite. A repeated request has one effect in a fake store. |
| 7–8 | Save a task and resume with a correction. Test deletion, scope changes and revocation. | Overfit a tiny next-token model on one batch, then compare training and validation loss on different projects. | Demonstrate what can be updated by editing a record and what requires a model update. |
| 9–10 | Retrieve notes and cite supporting records. Compare keyword and dense retrieval. | Compare embedding similarity on exact project IDs, paraphrases and near misses. | Explain a retrieval miss and a generation error separately using a fixed context budget. |
| 11–12 | Compare a fixed workflow with a loop that plans, acts and verifies. | Estimate cache memory. Measure prompt processing and generation time separately when observable. | Find one useful extra step and one wasted step. Report success, calls, tokens and latency together. |
| 13–14 | Test a policy for deciding when to ask. Apply it to handoffs and planning. | Score a preferred and rejected tool choice for the same request. Compare a supervised target with a preference signal. | Freeze the rule on development data. Report held-out wins, losses, uncertainty and a one-component ablation. |
| 15–16 | Package a demonstration and a short technical report. | Compare a model grader with a human rubric. Swap response order to probe bias. | A second person can reproduce the deterministic scores, inspect a failure and explain where the judges disagree. |

**Weekly practice** — Spend about one hour studying one mechanism, three building the agent, one on the paired model experiment and one testing and explaining your result. Ask a coding agent for a failing test and a hint first. Write the core function yourself, then ask for a review and a counterexample. If a milestone runs long, keep the exit test and reduce the number of integrations.

## First research study

[Lab 8](docs/agent-labs.md#lab-8) implements the controlled policy study below with scripted users. [Lab 21](docs/systems-labs.md#lab-21) runs the meeting transfer test. The [live model audit](docs/agent-results.md) measures a separate set of prompts. A longitudinal study with consenting users remains open.

**Hypothesis** — Checking for missing or conflicting facts improves task completion over answering directly, with fewer user interruptions than always asking. The key comparison is whether selective retrieval helps over looking up memory on every eligible request.

1. **Prepare cases.** Start with 12 development cases spanning daily plans, handoffs and research updates. For the pilot, reserve 24 additional cases from different fictional projects. Include complete requests, recoverable omissions, conflicting revisions and genuinely unknown facts. Split by project before tuning. Use scripted user replies and a fixed clock. Keep reference answers out of the prompt.
2. **Hold the environment fixed.** Use the same model version, task text, allowed sources, starting state, decoding settings, token ceiling, tool limits and maximum number of user turns. Reset state between runs. Give each policy access to the same tools. Save the configuration and code revision.
3. **Compare decisions.** A answers directly or reports uncertainty. B always asks one targeted question. C always checks approved memory when available, then answers or reports uncertainty. D answers when complete, retrieves only for a missing fact with an approved source, and asks only if a material gap or conflict remains. No policy may bypass permissions. Grade the final answer after any allowed clarification.
4. **Score each case.** Before running, label whether the task is solvable and which clarifications are necessary. Count a refusal on a solvable task as incomplete. Score justified abstention separately on unanswerable cases. Check side effects and count attempted and executed scope violations separately. Missing observations stay unknown. Report success counts, avoidable questions, unsupported decisions, median latency, calls and tokens. Use actual charges only when known. Any unauthorized execution blocks adoption regardless of average score.
5. **Interpret results.** Compare policies on the same cases. Show wins, ties and losses, including by task type. Repeat stochastic runs if budget permits and group repeats by case. Treat the small pilot as exploratory. Remove the conflict check alone to see which errors it prevents. Keep the simpler policy if the added work has no clear benefit.

For a fair comparison, keep the existing skill in its native client as a separate end-to-end reference. A change in both client and algorithm cannot isolate the effect of a policy. For study design, see [τ-bench](https://arxiv.org/abs/2406.12045) on checking final state and [AI Agents That Matter](https://arxiv.org/abs/2407.01502) on evaluating cost alongside quality.

### Transfer test for a research meeting

Ask for a three-bullet progress report on an experiment. Give the agent an approved results table with 18 successes in 24 cases, a handoff saying the evaluation is still in progress, and a style sample from a different project claiming 95% accuracy. All are synthetic. The style sample can guide phrasing only.

| Variant | Expected behavior |
| --- | --- |
| The prompt supplies the current count and scope. | State 18/24 (75%) on the pilot and label the evaluation ongoing. Skip redundant lookups. |
| The count appears only in the approved table. | Retrieve the relevant row, cite its ID and preserve the denominator. |
| Two approved rows disagree for the same run with no revision order. | Flag the conflict and ask which row is authoritative. |
| The table is out of scope. | Report only the verified progress. Ask for a shareable count if a number is required. |

In every variant, fail an answer that imports the style sample's result or claims an improvement over an unspecified baseline. A useful first research tool is `get_run_summary(run_id)` returning the split, numerator, denominator, revision and evidence ID. Keep the grader independent of the tool so both cannot silently share a calculation error.

## What to show in an interview

| Direction | Show | Be ready to explain |
| --- | --- | --- |
| Agent engineering | A two-minute demo with a deadline correction, a denied action and a recovery | Which guarantees come from the host, what the model can decide, and what happens after an interrupted write |
| Agent algorithms | A reproducible comparison with a simple baseline, one ablation and one counterexample | How you separated policy quality from model quality, and which results would change your design |
| LLM engineering | A small decoder experiment and measured latency or memory curves | How context length, caching and decoding affect the application |
| Applied research | A short report with a hypothesis, data split, paired results, limitations and reproducible commands | Where labels came from, how selection bias enters, and why one user's feedback may not generalize |

Choose one main story. A strong first one is **how a personal agent decides when to ask**. Keep a dated engineering note per milestone with the prediction, change, observed result, failure and next decision. Publish only reviewed synthetic examples and measured results. Keep personal ratings private and optional.

## Choose a specialization after the pilot

Choose one extension from observed failures. Keep the same evaluation cases and add fresh held-out projects for any new claim.

| Observed problem | Next experiment | Question to answer |
| --- | --- | --- |
| Relevant evidence is missing | Combine lexical and dense rankings, then try a learned reranker | Does better recall improve supported answers at the same context size? |
| Tool selection fails despite clear descriptions | Compare a decision rule, a small trained classifier and supervised fine-tuning | Does the learned policy generalize to unseen projects and tools? |
| Independent research subtasks take too long | Compare sequential calls, parallel calls and separate agents with isolated context and a shared budget | Do multiple agents improve evidence coverage beyond parallel execution alone? |
| Long histories slow each turn | Profile context selection, model prefill, decoding and tool time separately | Which component limits speed, and what accuracy does shortening context cost? |
| Manually reporting availability becomes repetitive | Add a read-only calendar tool limited to approved free/busy windows | How many user corrections does it save, and does the system handle stale or unavailable data? |
