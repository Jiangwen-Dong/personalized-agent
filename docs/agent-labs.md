# Decisions, tools and memory

[Course](course.md) · [Agent implementation](agent.md) · [Model lessons](model-labs.md)

Use `python3 -m labs N --quiz` for the prediction and reference run. Use `--init` and `--work` for [private practice](course.md#study-one-lesson).

## Lab 3

**When does another attempt help?** [Experiment](../labs/lessons/l03_sampling.py) · [Live extension](../checks/sampling.py)

Suppose a candidate succeeds with probability `p`. With independent attempts, all `k` fail with probability `(1−p)^k`. At least one succeeds with probability `1−(1−p)^k`. Requiring every attempt to succeed gives `p^k`. At 60% and five attempts these are 98.976% and 7.776%. Repeating a deterministic mistake breaks the independence assumption.

The experiment separates three decisions. A **generator** proposes slots. A **selector** picks one. A **verifier** checks the result against the entire schedule. Inspect `selected`. Voting repeats the most common proposal even when several candidates share one false premise. Selecting the earliest start ignores the meeting. A feasibility check catches both errors.

For a fixed pool of `n` observed candidates with `c` correct, the probability that a sample of `k` distinct candidates includes a correct one is `1 − C(n−c,k) / C(n,k)`. This is the [pass@k estimator](https://arxiv.org/abs/2107.03374). An application must still choose which answer to show.

**Practice.** Change the blind revision so it fixes one additional wrong answer. Count both fixes and regressions. Price each extra attempt at 80 illustrative tokens. Compare the score gain per token against checking an unchanged answer. Then examine the [real Qwen measurements](model-results.md). Read [Self-Refine](https://arxiv.org/abs/2303.17651) and [self-consistency](https://arxiv.org/abs/2203.11171) as two different ways of spending extra inference.

**Explain.** A paper has no exact feasibility oracle. Which evidence would you require for claims of novelty, validity and significance? Treat verified citations, reproducible results and appropriately qualified limitations as separate criteria. Blind the author identity, permit ties and inspect disagreements with a human reviewer.

## Lab 4

**What can a model authorize?** [Experiment](../labs/lessons/l04_authority.py) · [Registry](../personal_agent/tools.py) · [Parser](../personal_agent/models.py)

Follow a proposed action through discovery, parsing, permission checks, schema checks, execution and observation. A valid name can still identify a forbidden operation. A permitted tool can still receive invalid arguments. A successful execution can still produce an irrelevant answer.

The exercise uses the [MCP tool methods](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) in an in-process JSON-RPC example. `tools/list` describes capabilities. `tools/call` routes an action through the same registry as the app. Request IDs connect messages. An operation key identifies the business effect across retries. The lesson omits transport, protocol negotiation, credentials and remote servers.

**Practice.** Change the first read so every attempt times out. Verify the cap. Then simulate a successful write whose reply is lost. Observe two effects with fresh operation keys and one with a stable key. A real service must persist the key with the operation and reject mismatched payloads. Lab 20 examines the transactional boundary.

**Explain.** Why should duplicate JSON fields, incomplete tags and parallel proposals fail before dispatch? Inspect [the tests](../tests/test_agent.py) and identify which failures consume an attempt with zero executions.

## Lab 5

**What can cross a session boundary?** [Experiment](../labs/lessons/l05_memory.py) · [SQLite state](../personal_agent/store.py)

Follow one deadline across two chats. A draft is a candidate. Confirmation creates a project record. A new chat needs its own grant. The model sees only eligible records. A changed record has a new revision and makes previously retrieved answers stale.

Three counters have different jobs. The **record revision** guards edits to one fact. The **chat version** rejects the result of an outdated operation. The **context epoch** excludes old messages from future model prompts after a scope change. History can remain visible to the operator. The database keeps current facts and revision numbers. It does not maintain an archive of deleted values.

**Practice.** Pause after saving Tuesday. Take a snapshot. Correct it to Friday in a second chat and try to publish a turn built on the old snapshot. Inspect the conflict, revoke access, then forget the fact. Compare display and inference history. In the app, try deleting a chat before deleting an approved memory.

**Explain.** Why is correcting a deadline a data operation? Which kinds of repeated routing errors might justify changing the policy, examples or model instead? Consider [LongMemEval](https://arxiv.org/abs/2410.10813) for temporal and update cases.

## Lab 6

**Where did a factual answer go wrong?** [Experiment](../labs/lessons/l06_retrieval.py) · [Runtime ranking](../personal_agent/tools.py)

A retrieval pipeline filters by scope, chunks text, ranks candidates, packs a budget and asks for supported claims. Debug it at each boundary. Here the lexical method rewards informative term matches and saturates repeated counts. A small vector encoder counts words on five hand-defined topic axes and normalizes length. Cosine similarity is the dot product of two normalized vectors. This teaching encoder makes its vocabulary visible. A separate [Qwen comparison](model-results.md) tries pooled learned features.

[Reciprocal rank fusion](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf) adds `1/(60 + position)` for each list where a document occurs. A second pass promotes matching section names. Compare the exact project ID, a paraphrase and a query with no relevant note. A ranking always has a first candidate when the pool is nonempty. A useful retriever also needs an abstention rule.

**Practice.** Vary the 17-term budget and the three-word fixed chunk width separately. Measure recall as retrieved relevant IDs divided by all relevant IDs. Measure precision as retrieved relevant IDs divided by all returned IDs. Record an empty denominator as unknown. Inspect whether a single chunk supports the split, numerator and denominator together. Force the approved reference chunk into context and repeat.

**Explain.** The [live audit](agent-results.md#inspect-the-misses) retrieved the correct row and then reported the training count. Which intervention would fix a retrieval miss? Which one would check the answer against its citation? The app ranks authorized text using BM25. The hybrid and reranking methods here are experiments.

## Lab 7

**How can a plan change after an observation?** [Experiment](../labs/lessons/l07_planning.py) · [ReAct loop](../personal_agent/runtime.py)

A plan is a proposed sequence or dependency graph. A policy chooses an action based on the state after each observation. In this lesson the fixed policy always looks up a record. It fills missing evidence with an unsafe default. The adaptive policy skips redundant retrieval, calculates from evidence and asks when a necessary count is absent. Both use the same tools and host.

Trace the lookup case. The assistant proposes a search. The host returns 7 of 8. Only the next decision knows which expression to submit. The calculation produces 87.5%. Compare the missing case. The host can guarantee a finite loop and a permitted call. Whether the evidence suffices for an open-ended answer remains a separate judgment.

The critical path of a directed acyclic graph is the longest chain of prerequisite work. Two independent reads take four and seven ticks. Comparison takes three more and verification takes two. The best schedule under the stated unlimited-worker assumption takes twelve ticks.

**Practice.** Add a dependency from the second read to the first. Predict the new critical path, then create a cycle and check the error. Count model decisions and tool calls independently. Scripted token counts stay unknown.

**Explain.** When is a [ReAct](https://arxiv.org/abs/2210.03629) loop useful? When can a deterministic tool return a sufficient answer immediately? Find both paths in the runtime.

## Lab 8

**Which questions are worth interrupting the user for?** [Experiment](../labs/lessons/l08_policy.py)

Use `python3 -m labs 8 --json` to reproduce a small paired experiment. The fixture supplies three task families, four cases per project and separate development and evaluation projects. Each trial gets a fresh environment with one clarification opportunity. The decision rule receives the current fact, a grant and two callbacks. Only the evaluator sees the answer key.

| Policy | Correct outcomes / 24 | Questions | Unnecessary questions | Reads |
| --- | ---: | ---: | ---: | ---: |
| Direct | 8 | 0 | 0 | 0 |
| Ask every time | 21 | 24 | 12 | 0 |
| Retrieve when permitted | 14 | 0 | 0 | 18 |
| Selective | 24 | 12 | 0 | 12 |
| Selective without conflict check | 18 | 6 | 0 | 12 |

The selective rule completes 22 solvable cases and correctly abstains twice. Its advantage over always asking is three wins, 21 ties and zero losses. The six evaluation projects share four patterns by construction. These results demonstrate the fixture and policy logic. They give little evidence about general language understanding.

**Practice.** Inspect `paired`. Resample projects with replacement, keeping every policy pair and all prompts in a sampled project together. Change how often the simulated user supplies a missing answer. Refit only on development cases and reserve new evaluation projects. Report denied attempts, unsupported answers and unnecessary questions separately.

**Explain.** Removing one conflict check accounts for six changes in this fixture. What would confound that comparison if the model and the tool schema also changed? Compare the costs in simulated ticks with the [measured integration latency](agent-results.md).

## Lab 9

**What can a thumbs-up teach us?** [Experiment](../labs/lessons/l09_feedback.py) · [Metadata export](../personal_agent/usage.py)

A current formatting instruction takes priority over a saved preference. A style example supplies structure only. Cross-project isolation requires the host to filter preferences first. The exercise keeps task facts fixed while switching these inputs.

The Brier score is the mean of `(predicted probability − observed binary outcome)²`. Bin predictions and compare average probability with observed frequency. A model that says 90% on two cases and solves one has a visible calibration gap. Two cases are much too few to estimate a production threshold.

**Practice.** A wrong plan costs 20 minutes and asking costs one. If baseline error is 20%, asking breaks even at 15% error after the answer. Vary the assumed error rate and inspect the sign. Compute coverage before reporting approval. Then reverse each pair of briefs and watch a first-position judge switch its preferred content. A length-biased judge can be consistent and still wrong.

**Explain.** A negative vote on a ten-step task cannot identify the first bad action. What additional evidence could a user explicitly approve for debugging? Compare `python3 -m personal_agent.usage` with a [blinded rubric exercise](model-results.md). Keep actual private traces out of public benchmarks.
