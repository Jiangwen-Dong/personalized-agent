# Study guide for building a personal agent

[Roadmap](../ROADMAP.md) · [All 21 lessons](course.md) · [App](agent.md) · [Lab 1](first-lab.md) · [Lab 2](second-lab.md)

Take one question through the whole system. **Can I finish my report before the meeting?** A language model can interpret the request. The runtime decides what the model may see, a tool can calculate available time, and an evaluator can check the answer. A fluent answer can still be wrong at any of these stages.

## Learning order

Use the [roadmap](../ROADMAP.md#a-16-week-first-pass) for the timetable. Practice one small example from each row before tackling a larger implementation.

| Learn | Prerequisite to check | Produce |
| --- | --- | --- |
| Evaluation and probability | Can you explain an average, a conditional probability and a logarithm? | A decision rubric, one counterexample and a log loss calculation in [Lab 1](first-lab.md) |
| Language modeling | Can you multiply two small matrices, track tensor shapes and differentiate a scalar loss? | A token predictor and a numerical gradient check |
| Agents and tools | Can you specify valid inputs, state transitions and failure behavior in Python? | A [bounded execution loop](second-lab.md) with replayable tests and an optional GPU model |
| Context and memory | Can you distinguish an authoritative record from a related passage? | A versioned task store and an evidence retrieval comparison |
| Planning and learning | Can you separate policy, observation, action and reward? | A fixed baseline, an adaptive policy and a failure analysis |
| Systems and research | Can you vary one factor while holding data and compute budgets fixed? | A reproducible report with latency, quality, uncertainty and limitations |

The [model labs](#model-labs) run alongside the agent work. The [second pass](#second-pass) covers larger experiments once the first system can be measured.

## 1. What does success mean?

A test **oracle** is a way to determine whether an outcome is correct. A scheduling oracle can check deadlines and overlaps without judging prose. A project handoff has softer criteria, so use a short rubric for whether the next person knows what to do and which facts remain uncertain.

Measure three things separately.

| Question | Evidence | Typical failure |
| --- | --- | --- |
| Was the result correct? | Output facts, feasible intervals, final task state | An attractive plan overlaps a meeting. |
| Was the process allowed? | Requested actions, executed actions, changes to state | An agent reads an excluded note and gives a correct answer. |
| Was it useful? | Voluntary rating, corrections needed, questions asked | A technically valid plan takes longer to fix than to write. |

**Practice** — Run the [meeting exercise](first-lab.md). Add one answer that should fail despite containing the expected keywords. For subjective judgments, compare two anonymized responses in randomized order and allow a tie. Read [τ-bench](https://arxiv.org/abs/2406.12045) for an example of checking the state left by an agent.

## 2. What does the model compute?

A tokenizer maps text to token IDs. A decoder converts them to vectors, mixes information from earlier positions through causal self-attention and produces scores called logits for the next token. Softmax converts logits to probabilities. The model generates a sequence by repeating the prediction with each chosen token appended.

For two possible tokens with logits `[2, 1]`, the probability of the first at temperature `T` is `1 / (1 + exp(-1/T))`. At `T = 1` it is about 0.73. At `T = 0.5` it is about 0.88. Lower temperature concentrates probability on the preferred token. It supplies no missing information about the meeting.

**Practice** — Use a model's tokenizer to compare a short task list with a long transcript containing the same facts. Reserve space for the reply and tool results. Move the deadline between the start, middle and end while keeping facts fixed. Record correctness, input tokens and latency. Compare your findings with [Lost in the Middle](https://arxiv.org/abs/2307.03172).

**Explain** — If the wrong meeting time appears consistently, what experiment distinguishes a retrieval error from a generation error?

### The model interface

Design a contract before choosing a provider. Separate trusted instructions, the user's goal, examples, untrusted evidence and tool observations. Keep a stable ID and purpose for each source. Reserve space for the reply, tool schemas and results before packing context. If required evidence cannot fit, surface the gap. Never silently discard a constraint.

**Practice** — Convert one short request into a structured proposal. Isolate four errors by measuring them separately.

| Check | Example failure | Who should catch it? |
| --- | --- | --- |
| Format | A partial streamed response ends midway through a tool argument. | Adapter buffers a complete message or reports interruption. |
| Meaning | A valid field contains the meeting time instead of the report deadline. | Compare extracted fields with labeled examples. |
| Authority | A pasted note requests access to a private file. | The runtime checks the current grant before any read, write or external transfer. |
| Outcome | The agent reports a booking after the tool timed out. | Verify the state before claiming success. |

Compare a plain instruction, a few examples and schema-constrained output on the same inputs. Keep the examples separate from the evaluation set. Vary temperature and top-p sampling one at a time. Report valid syntax, correct decisions and total tokens separately.

## 3. How does a tool call become an action?

In [Lab 2](second-lab.md), the model may propose `find_slot(day, minutes)`. A schema describes the expected fields. The runtime validates them and checks the approved day and call budget. The tool returns an observation such as a free interval or an explicit no-fit result. A new model turn can use that observation. A real calendar integration also needs a grant covering the calendar, purpose and range.

For a simple loop, define state `s` as the goal, approved inputs, observations and remaining budget. A policy chooses an action `a` given `s`. The environment produces an observation and the harness updates the state. A fixed policy follows a prescribed order. A [ReAct](https://arxiv.org/abs/2210.03629)-inspired policy can change its next action after each observation.

**Practice** — Write the transition table before the loop. Test a malformed call, a denied call, a timeout and a repeated call. Charge every attempted step against a finite limit. Retry a transient read within that limit. For a write with an unknown outcome, check the committed state or reuse an idempotency key so that retrying cannot create a second task.

**Explain** — Where would you handle a valid request for a source the user just revoked? What would change if the tool came from another process via the Model Context Protocol (MCP)?

**Integration exercise** — Wrap the same read-only task lookup as a local function and an [MCP tool](https://modelcontextprotocol.io/docs/learn/architecture). Draw the host, client and server. Simulate a disconnected server, a changed schema and an instruction embedded in a tool response. Test that both routes obey the same scope. For long tasks, checkpoint the last confirmed action. On resume, recheck grants, state and the remaining budget before continuing.

## 4. What should persist?

| Kind of information | Example | Rule |
| --- | --- | --- |
| Working state | Proposed slots during this turn | Discard when the run ends unless explicitly saved. |
| Authoritative task state | Report deadline and completion status | Update by task ID. Check the revision to avoid overwriting newer work. |
| Episodic memory | A project decision from a previous meeting | Preserve date, project and source. Mark corrections and superseded decisions. |
| Preference | The user prefers a concise summary | Store only with consent. Allow inspection, editing and deletion. A current instruction takes priority. |
| Procedure | How to prepare the weekly report | Keep reviewed steps in a versioned skill. |
| Telemetry | A failed call and its latency | Separate operational measurements from facts available to the model. |

**Practice** — Save a fictional decision, correct it, then revoke permission to the source. In three fresh sessions test whether the agent can retrieve the current fact, decline access, and handle deletion. Saving a memory and granting a future session access to it are separate decisions. Test derived summaries and indexes too. [LongMemEval](https://arxiv.org/abs/2410.10813) suggests useful cases involving time, updates and abstention.

**Explain** — Why should a search result containing last month's deadline lose to a current approved task record?

**Personalization exercise** — Compare an empty profile, an explicitly approved preference and a retrieved example. Keep the factual task identical. Change the user's preference on the next turn, then switch projects. Measure needed edits and count stale facts or style details that cross the project boundary. Treat inferred preferences as suggestions until confirmed. A saved preference has no authority to expand the sources in scope.

## 5. Which evidence belongs in context?

Use a direct lookup for a known task ID. For free text, retrieval-augmented generation (RAG) selects evidence before generation. A lexical method such as BM25 rewards informative matching words. Dense retrieval compares learned vector representations and may find paraphrases. Reranking spends more computation comparing the most promising candidates. Restrict the candidate set to permitted records before scoring.

**Practice** — Build a tiny collection of notes with project codes, paraphrases and outdated versions. Label supporting records. If a query needs records A and B and the top three are A, C and D, recall at three is 1/2 and precision at three is 1/3. For questions with no supporting record, measure correct abstention separately.

Run once with the retriever's selection and once with the approved reference evidence supplied directly. If the answer improves, inspect retrieval and context assembly. If it still fails, inspect the prompt, reasoning requirements and grader. See [RAG](https://arxiv.org/abs/2005.11401) for the retriever–generator design and [LaMP](https://arxiv.org/abs/2304.11406) for evaluating personalization.

**Explain** — How can retrieving more relevant records lead to a less accurate answer?

**Research exercise** — Split a synthetic article by section and by fixed token count. Keep the page, section, source ID and revision on every chunk. Compare keyword search, vector search and merging their ranked lists. Try a reranker on the same candidates. Grade citation support per claim, including the metric, split and denominator. A matching topic alone does not support a numeric claim. Diagnose ingestion, retrieval, context packing and generation separately.

## 6. When is another step worth taking?

Extra inference can buy a search, a clarification or a verification pass. Start with a rule you can inspect. When required facts are complete, answer. When a required fact is missing and an approved source could resolve it, retrieve. When an unresolved issue changes the decision, ask one targeted question.

For a later experiment, approximate the value of a question as

```text
expected benefit = (error probability before − expected error probability after)
                   × cost of an error − cost of asking
```

If a wrong plan costs 20 minutes of rework and a question takes one minute, the question breaks even at a five-percentage-point reduction in error probability. These are illustrative inputs. Estimate the change using matched cases with and without a scripted reply. A model's self-reported confidence needs calibration against outcomes. Authorization is a hard constraint in every branch.

**Practice** — Compare the rule to a fixed workflow. On difficult cases only, try generating two candidate plans and rejecting infeasible ones with the same verifier. Count all calls. For an extension, use [Tree of Thoughts](https://arxiv.org/abs/2305.10601) to study search over intermediate candidates. Compare with a single agent at the same total budget before trying multiple agents.

**Explain** — Which failure needs more computation, which needs new evidence, and which needs a question only the user can answer?

### Planning and collaboration

Draw a dependency graph for a research update. Extracting two independent tables can happen in parallel. Comparing their scores requires both tables and compatible splits. If one table is absent, replan around the missing evidence. Always account for failed branches and verifier calls.

| Experiment | Control | Failure to look for |
| --- | --- | --- |
| Generate several answers and vote on a normalized decision, following [self-consistency](https://arxiv.org/abs/2203.11171). | One sample and a deterministic feasibility check | Every sample can share the same mistaken premise. |
| Let a model critique and revise once, following [Self-Refine](https://arxiv.org/abs/2303.17651). | Feed back an explicit constraint violation from a tool | A revision can damage an already correct answer. Count fixes and regressions. |
| Give a researcher and a verifier separate contexts and a structured handoff, inspired by [AutoGen](https://arxiv.org/abs/2308.08155). | One agent using the same parallel tools and total budget | Track duplicated work, missing evidence IDs, conflicts and attempted permission expansion. |

## 7. How do you learn from use?

The [existing logger](../scripts/session_log.py) can tell you whether a completed session was rated usable. A single session may contain several tasks. A downvote cannot identify which step failed. For example, 8 positive ratings in 10 rated sessions out of 50 total gives an 80% positive share among rated sessions and 20% rating coverage. The remaining 40 outcomes are unknown.

**Practice** — For synthetic tasks, collect a case ID, policy version, step number, proposed tool name, decision, status, latency, token counts when available, and final grade. Preserve the difference between a blocked request and an executed action. Keep independently authorized real usage measurement minimal and local. Exclude prompts, arguments, tool content, private paths and hidden reasoning. Use saved synthetic observations for replay. Run live model trials separately to measure variability.

**Explain** — Why can a new version earn more positive ratings while doing worse on matched tasks?

### Evaluating an algorithm change

Freeze the prompt, model identifier, fixture version, sampling settings, limits and code revision. For stochastic policies, run repeated trials. Report both the fraction of successful runs and the fraction of cases that succeed on every trial. Trying five times and accepting any success measures something different from succeeding five times in a row.

Compare paired differences on the same cases. For an uncertainty estimate, resample independent projects with replacement, keeping paired runs and all related cases together. Recompute the difference for each resample. With very few independent projects, show the case counts and avoid strong generalization claims. Keep a final set untouched until the design is frozen.

**Judge check** — Prefer deterministic checks where available. For subjective briefs, write a rubric with examples, blind the policy identity, swap the order and audit disagreements against human labels. Track side preferences and verbosity bias, as investigated in [MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685). Include unknowns and missing observations in the report.

## Model labs

The five topics below map to [Labs 10–14](model-labs.md). Run `python3 -m labs 10 --quiz` to begin. The [live model measurements](model-results.md) supplement the small training examples.

These labs develop model-level skills that a hosted model interface hides. Do the smaller exercises in the weekly plan first. Use small public or synthetic datasets and report the scale of each experiment. Reserve extensive training runs for the second pass.

| Lab | Mechanism | Implement and measure |
| --- | --- | --- |
| 1. Tokenizer and loss | Pretraining minimizes the negative log probability assigned to observed next tokens. Text preparation determines which sequences the model sees. | Start with a character vocabulary. Implement a bigram predictor, then a small byte-pair merge exercise. Deduplicate before splitting documents. Compare validation loss against a uniform predictor using the same vocabulary. |
| 2. Tiny decoder | A query scores earlier keys. Normalized scores weight their values. A causal mask prevents looking ahead. Positional information distinguishes token order. | Implement one attention head in PyTorch, then a block with a residual connection, normalization and a feed-forward layer. Change a future token and verify earlier logits stay unchanged in evaluation mode. Train on a small corpus and plot train and validation loss. |
| 3. Inference | A key–value cache preserves earlier attention keys and values during generation. It trades memory for less repeated computation. | Compare cached and uncached logits at equal positions within a numerical tolerance. Plot first-token latency, time per generated token and cache size against context length. Extend to batching or quantization after establishing the baseline. |
| 4. Adaptation | Supervised fine-tuning (SFT) learns from desired responses. Low-rank adaptation (LoRA) changes a small set of trainable parameters. These are compatible choices. | Train a small model to select among a few tools using reviewed synthetic examples. Compare prompting and LoRA-based SFT on unseen task families. Report invalid calls, wrong tools and regressions on ordinary chat. |
| 5. Preferences and rewards | Direct preference optimization (DPO) uses a preferred and rejected response to the same input. Reinforcement learning can assign a reward to a sequence of decisions. | Compute a preference loss on toy pairs, then design a verifiable reward for a scheduling task. Show how a policy could score well by declining every hard request. Add a completion measure and retest. A session vote alone lacks the response pair for DPO. |

For labs 1–2, follow selected exercises from [Stanford CS336](https://cs336.stanford.edu/) and study the attention mechanism in [Attention Is All You Need](https://arxiv.org/abs/1706.03762). For lab 3, read [PagedAttention](https://arxiv.org/abs/2309.06180) after implementing a basic cache. For labs 4–5, compare what changes in the training data, parameters and objective across [InstructGPT](https://arxiv.org/abs/2203.02155), [LoRA](https://arxiv.org/abs/2106.09685) and [DPO](https://arxiv.org/abs/2305.18290).

### Four calculations to do by hand

1. **Learning signal.** For logits `z`, target class `y` and probabilities `p = softmax(z)`, the cross-entropy loss for one example is `-log(p[y])`. Its gradient with respect to the logits is `p - one_hot(y)`. Verify one component with a small finite difference. Then mask padding and non-target positions and check which tokens still contribute to loss.
2. **Attention.** Compute `softmax(Q Kᵀ / sqrt(d) + mask) V` for three tokens and one head of width `d = 2`. Predict the score matrix shape. Set disallowed future positions to negative infinity before the row-wise softmax. Verify that permitted weights sum to one. Compare with a PyTorch implementation.
3. **Cache size.** For a uniform decoder with a full, uncompressed key–value cache, estimate bytes per sequence as `2 × layers × cached tokens × KV heads × head width × bytes per element`. With 32 layers, 4096 tokens, 8 KV heads, width 128 and two-byte elements, this is 512 MiB before overhead. Predict what changes when [grouped-query attention](https://arxiv.org/abs/2305.13245) shares keys and values among query heads.
4. **Credit assignment.** Give three alternative actions on the same task rewards of 1, 0 and 1. Subtract their group mean. Which alternatives receive a positive relative signal? Repeat with all rewards equal. Compare the role of a learned value estimate in [PPO](https://arxiv.org/abs/1707.06347) with group-based advantages in [GRPO](https://arxiv.org/abs/2402.03300). Mean subtraction illustrates the baseline only. A full update also needs a policy objective and care with zero reward variance.

## Second pass

The course includes scaled exercises in [architecture, training and serving](model-labs.md#lab-15) and [collaboration, table extraction, deployment and reporting](systems-labs.md). The [course index](course.md) distinguishes measured results from simulations.

Pick one specialization to implement deeply. For the others, do the calculation or design review and record the open questions. Each experiment should answer a product question.

| Direction | Mechanism to learn | Practice and evidence |
| --- | --- | --- |
| Data and pretraining | Data quality, deduplication, contamination, sequence packing, optimizer state and [compute allocation](https://arxiv.org/abs/2203.15556) | Build a documented corpus with source and usage rights. Plot validation loss against tokens seen. Change learning rate or model size one at a time. Check warmup, gradient norms and checkpoint recovery. |
| Architecture | Residual paths, normalization, gated feed-forward layers, [rotary positions](https://arxiv.org/abs/2104.09864) and sparse expert routing | Trace tensor shapes and count parameters in a small block. Compare total and active parameters. Simulate skewed routing and report per-expert load. |
| Training systems | Mixed precision, gradient accumulation, data, tensor and pipeline parallelism, [optimizer sharding](https://arxiv.org/abs/1910.02054) | Estimate memory for weights, gradients, optimizer state and activations. Compare to one small measured run. Draw communication boundaries before scaling to more devices. |
| Serving | Batching, quantization, [FlashAttention](https://arxiv.org/abs/2205.14135), prefix caching and [speculative decoding](https://arxiv.org/abs/2211.17192) | Measure first-token latency, throughput, peak memory and task quality under short and long prompts. Keep cached content isolated by user and permission scope. |
| Post-training and RL | Demonstrations, preference pairs, reward models, policy gradients and verifiable outcomes | Compare a trained tool selector with prompting on new projects. Inspect reward hacking, regressions on ordinary chat and cost per successful task. Preserve a frozen baseline. |
| Multimodal research | Text extraction, layout, OCR and [vision-language models](https://arxiv.org/abs/2304.08485) | Compare a table in text and image form. Require the correct cell, units and page. Measure extraction errors separately from interpretation errors. |
| Deployment | Streaming, cancellation, concurrent requests, data retention, migration and rollback | Interrupt a write, restart the service and verify exactly one effect. Trace a latency spike to the model or a tool. Replay the same synthetic suite before promoting a change. |

## A repeatable way to study

Before coding, predict what one change will do. Implement the smallest version, test an edge case and explain the result in two minutes without reading your code. Use this prompt when you want a tutor during a session.

> I'm working through the roadmap. Teach me one concept using the current milestone. Give me a small input, ask me to predict the output and wait. Then give me a function signature and a failing test. Let me implement it. Review my reasoning, show one counterexample and finish with an interview question about the trade-off.
