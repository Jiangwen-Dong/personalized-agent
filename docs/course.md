# A self-paced course in personal agents

[Run the product](agent.md) · [Read the study guide](study-guide.md) · [See the architecture](../ROADMAP.md) · [Inspect a live failure](agent-results.md)

Each lesson answers one question about a working assistant. Start with the interactive [meeting brief](first-lab.md) and [tool loop](second-lab.md). If you already understand the loop, begin with **Lab 3**. All reference experiments are complete. You can study them without implementing a missing function first.

## Study one lesson

From the repository root, run the following on your chosen lab machine.

```sh
python3 -m labs
python3 -m labs 3 --quiz
python3 -m labs 3 --init
python3 -m labs 3 --work
```

1. **Predict.** Answer the short question before viewing the measurements. A wrong guess is useful. Write down the mechanism you expected.
2. **Trace.** Follow the lesson link below. Read the output, locate the function that made the decision, and explain the failure case.
3. **Change one thing.** For Labs 3–21, `--init` copies the reference to `local/labs/`. Repeating it preserves edits. `--work` executes that copy against the original public checks. Only run code you trust. Some experiments intentionally change a checked invariant. Explain that failure, then restore the reference behavior. A plain lesson number always runs the public version.
4. **Keep evidence.** Write a short private note with the input, prediction, measured result, counterexample and next change. Explain one trade-off in two minutes. Do not publish private practice copies or real usage logs.

Lab 1 has its own [starter and checker](first-lab.md), with an independent [working reference](../personal_agent/tools.py). Lab 2 has a [human-in-the-loop mode](second-lab.md). The numbered runner exercises their reference behavior noninteractively.

## Lesson map

| Lab | Question | What you build or measure |
| ---: | --- | --- |
| [1](first-lab.md) | Can the result be checked independently? | A schedule oracle, a permission decision and an uncertainty label |
| [2](second-lab.md) | How does a model call Python? | Proposals, validated calls, observations, correction and a step limit |
| [3](agent-labs.md#lab-3) | Does more inference help? | Pass@k, voting, a verifier, reflection and regression costs |
| [4](agent-labs.md#lab-4) | Can a retry repeat a side effect? | Schemas, mock MCP messages, authorization, timeouts and idempotency |
| [5](agent-labs.md#lab-5) | What should the next chat remember? | A SQLite lifecycle with corrections, stale writes, revocation and deletion |
| [6](agent-labs.md#lab-6) | Why did a grounded answer fail? | Chunking, BM25, vectors, rank fusion, reranking, budgets and claim support |
| [7](agent-labs.md#lab-7) | When should the plan change? | ReAct, a dependency graph, critical path and missing evidence |
| [8](agent-labs.md#lab-8) | Should the agent answer, retrieve or ask? | A development split, paired evaluation, project bootstrap and ablation |
| [9](agent-labs.md#lab-9) | Does feedback identify the better policy? | Preferences, telemetry, coverage, calibration, cost and judge order |
| [10](model-labs.md#lab-10) | What does the next-token objective learn? | BPE, a bigram, loss masking, finite differences, temperature and top-p |
| [11](model-labs.md#lab-11) | Can we train our own decoder? | Attention, causal masking, residual blocks, AdamW and checkpoint recovery |
| [12](model-labs.md#lab-12) | What does a KV cache save? | Logit equivalence, grouped-query attention, memory and latency curves |
| [13](model-labs.md#lab-13) | Can demonstrations improve action selection? | A supervised low-rank adapter, a frozen baseline and ordinary-chat regression checks |
| [14](model-labs.md#lab-14) | What behavior does the reward encourage? | DPO, a policy gradient, clipped ratios, group baselines and reward hacking |
| [15](model-labs.md#lab-15) | How do architecture and data interact? | Rotary positions, gated MLPs, expert capacity, sequence packing and a learning-rate sweep |
| [16](model-labs.md#lab-16) | What changes when training scales? | Mixed precision, accumulation, tensor shards, pipeline timing and memory estimates |
| [17](model-labs.md#lab-17) | How should a model serve requests? | Batching, int8 error, tiled attention, prefix isolation and greedy speculation |
| [18](systems-labs.md#lab-18) | Do multiple workers add value? | Parallel tools, structured handoffs, budgets and conflicting sources |
| [19](systems-labs.md#lab-19) | Can the assistant read a results table? | Fixed-layout digit recognition, source metadata, units and extraction errors |
| [20](systems-labs.md#lab-20) | Can a turn survive a crash? | Cancellation, a process interruption, concurrent edits and migration rollback |
| [21](systems-labs.md#lab-21) | Can another person reproduce your result? | A four-case project brief with independent process, content and state checks |

## Environments and verification

- **Standard library.** Use Python 3.9+ for Labs 1–10 and 18–21. The offline suite runs without model weights, a calendar or a network service.
- **Small model experiments.** Labs 11–17 use PyTorch on CPU, one thread. The measured environment used Python 3.12 and PyTorch 2.8. Use a compatible environment with PyTorch installed. No GPU or checkpoint is required for these seven lessons.
- **Optional live extensions.** Use the [local Qwen setup](agent.md#live-qwen) for `python3 -m checks.sampling`, `python3 -m checks.model_lab` and the [integration suite](agent-results.md). `python3 -m checks.model_lab --human` collects a private blind comparison without a model. The [measured examples](model-results.md) are available if you skip live inference.

```sh
python3 -m labs --all
python3 -m labs --all --with-torch --plots
python3 -m labs 8 --json
python3 -B -m unittest discover -s tests
```

The first command runs 14 lessons. The second runs all 21 and creates SVGs in `local/plots/`. The checks test properties such as causal masking, support for a claim and absence of duplicate effects. Timings depend on the machine. A passing check on synthetic records gives a reproducible example, with no guarantee on unseen work.

## What counts as practice

Some labs use scripted policies, tiny models and simulated device layouts so you can isolate a single mechanism. The real application uses SQLite, a browser, actual typed tool calls and an optional live language model. The course does not require training a production foundation model, building a GPU cluster, deploying a service or granting access to private sources.

A useful portfolio path is **2 → 5 → 6 → 8 → 12 → 13 → 20 → 21**. Bring the working demo, an evaluation table with one failure, a chart and a clear explanation of which parts the model controls.
