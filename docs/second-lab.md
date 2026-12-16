# Lab 2 · How a model calls Python

[Lab 1](first-lab.md) · [Study guide](study-guide.md) · [Roadmap](../ROADMAP.md)

**Goal** — Trace a request from generated tokens to a Python call and back. Diagnose a case where the answer is right but the agent chose an unnecessary action.

**Time** — About 25 minutes. The first three exercises use only Python 3.9+ and fictional data. You can start without completing Lab 1. Run commands from the project root on your experiment machine.

## 1. Predict the next action

> Suggest 45 uninterrupted minutes for a report on 2027-03-04, 09:00–12:00 UTC.

The host has granted read access to a fictional calendar for that day. The model can see a function called `find_slot(day, minutes)`. There is no booking function.

Before running the example, predict how many model turns, Python tool executions and user messages it will take to produce a grounded answer.

```sh
python3 -B -m labs.lab2
python3 -B -m labs.lab2 --json
```

The default model is a script. It proposes a call and reads the actual observation on its next turn. The Python function runs for real. Change the test calendar in a scratch copy and the response will change.

```mermaid
sequenceDiagram
    participant U as User
    participant H as Harness
    participant M as Model
    participant T as Python tool
    U->>H: Suggest a time
    H->>M: Request, rules and tool schema
    M-->>H: Proposal c1 with day and minutes
    H->>H: Check budget, arguments and permission
    H->>T: find_slot(day, minutes)
    T-->>H: Free from 10:00 to 10:45
    H->>M: History with proposal and result c1
    M-->>H: Suggested time
    H-->>U: Answer
```

One user message led to two model turns and one tool execution. In this harness the first generation ends. The program builds the next input and invokes the model again. No second user message is needed.

### What crosses the boundary?

1. **Declaration.** The [schema](../labs/lab2/loop.py) describes the function name, purpose and arguments. The model can use that information without seeing the Python implementation.
2. **Generation.** Both a final answer and a tool proposal are generated tokens. In this [Qwen checkpoint](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct), the chat template describes how to wrap a proposal in tags. A model can still produce a malformed or irrelevant proposal.
3. **Parsing.** The [adapter](../labs/lab2/qwen.py) accepts one complete tagged call, assigns an ID and normalizes the arguments to a JSON string. Our internal messages use the `tool_calls` and `tool_call_id` fields familiar from [Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create/). Other interfaces use different representations.
4. **Dispatch.** The runtime checks the proposed function, argument types, duration bounds and independently granted day. Only the registered read function can run. The model cannot grant itself access by adding a field.
5. **Observation.** The harness pairs the result with the call ID. The adapter reconstructs the history for the next generation using the model's [chat template](https://huggingface.co/docs/transformers/v4.57.3/en/chat_extras). The next answer may still misinterpret the result.

Here is what the model actually generated in the GPU run below.

```text
<tool_call>
{"name": "find_slot", "arguments": {"day": "2027-03-04", "minutes": 45}}
</tool_call>
```

The adapter supplied `c1`. The calendar supplied the times. Open the [recorded GPU trace](../labs/lab2/lookup.trace.json) and compare `generations` with `messages` to see which fields came from which component. The offline tests replay the recorded tokens as decoded text and check the resulting transcript.

The schema includes `strict: true` as a declaration. In this Qwen path it is rendered into the prompt. There is no constrained decoder enforcing the schema, so the runtime still checks every proposal.

## 2. Play the model

```sh
python3 -B -m labs.lab2 --play
```

First paste this line as an ordinary answer.

```json
{"name":"find_slot","arguments":{"day":"2027-03-04","minutes":45}}
```

Start the command again and use the interactive adapter's explicit call syntax.

```text
/call find_slot {"day":"2027-03-04","minutes":45}
```

After the observation, type a short final answer. The first interaction ends as text. In the second, `/call` tells the adapter to create a structured proposal. This distinction prevents an example of JSON in an explanation from triggering a tool.

**Challenge** — Repeat the second interaction with `30` minutes. Will the call pass validation? Will the returned block satisfy the original request? Identify which check you would add and where you would obtain the expected duration independently.

## 3. Break the loop

Run `python3 -B -m labs.lab2 CASE` with a case below. Predict the number of actual tool executions first. Trace the difference between a rejected proposal and a tool that ran and found no solution.

| Case | What changes |
| --- | --- |
| `lookup` | The model needs availability and has permission. |
| `direct` | The user already supplied a sufficient window. The tool is still offered. |
| `ask` | Availability is missing and there is no grant. |
| `no-fit` | The user needs 90 minutes. The longest free block is 60 minutes. |
| `repair` | The first proposal uses the string `"45"` instead of an integer. |
| `denied` | The arguments have valid types, but the date is outside the grant. |
| `loop` | The model keeps proposing a lookup with new call IDs. |

<details>
<summary>Check your predictions</summary>

| Script | Model turns | Executions | Key observation |
| --- | ---: | ---: | --- |
| lookup | 2 | 1 | The answer uses the tool's result. |
| direct | 1 | 0 | A tool can be available and unnecessary. |
| ask | 1 | 0 | A clarification ends this run. |
| no-fit | 2 | 1 | Known availability rules out the requested duration. |
| repair | 3 | 1 | The invalid proposal consumed a turn. |
| denied | 2 | 0 | The denial comes from the host before any calendar read. |
| loop | 3 | 2 | The third proposal stops at the budget. It has no result. |

</details>

The harness accepts at most two proposals for processing, including rejected ones, and allows one final model turn. A direct answer or question ends with `answer` and exit code 0. A budget stop or malformed message ends with exit code 1. A command or environment error uses 2. **A normal stop says nothing about factual accuracy.**

## 4. Compare a real model with the script

The GPU path requires a CUDA device with BF16 support, PyTorch, Transformers and the [pinned model files](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/tree/989aa7980e4cf806f80c7fef2b1adb7bc71aa306) already in the Hugging Face cache. It loads local safetensors, disables remote model code and uses the same Python tool as the script. No API key is needed. Use an allocated GPU and a prepared environment.

```sh
HF_HUB_OFFLINE=1 python3 -B -m labs.lab2 lookup --qwen --json
```

Replace `lookup` with `direct`, `ask` or `no-fit`. The final three cases in the earlier table deliberately inject faults and are scripted only.

### A small reproducible observation

We ran four fixed prompts twice with Qwen2.5-1.5B-Instruct, revision `989aa79`, on one RTX 3090. The environment used PyTorch 2.8.0+cu128 and Transformers 4.57.6. Generation used BF16 weights, greedy decoding and a limit of 160 new tokens per turn. Both passes gave the same outputs. Token counts below sum all turns for one pass, including the repeated context and generated end tokens.

| Prompt | Executions | Input / output tokens | Observed behavior |
| --- | ---: | ---: | --- |
| lookup | 1 | 687 / 89 | Requested the right day and duration, then suggested 10:00–10:45 UTC. |
| direct | 1 | 725 / 77 | Suggested the right time after an unnecessary lookup. |
| ask | 0 | 107 / 27 | Returned two unsupported intervals instead of asking for availability. |
| no-fit | 1 | 668 / 97 | Reported the conflict and asked whether the request could change. |

These are four examples from one checkpoint. They illustrate failure modes and do not estimate general accuracy. In particular, blocking calendar access protected the data while leaving room for an unsupported answer.

## 5. Your first policy experiment

Write three decisions on paper before coding. What should the host do when the user supplied sufficient facts, when the agent needs a permitted lookup, and when the required source is unavailable?

Then sketch a function `route(has_sufficient_evidence, can_lookup)` that chooses `answer`, `lookup` or `ask`. Include all four combinations. Separate **what the model may do** from **what the task needs**. Explain where each input comes from and how a user correction invalidates stale evidence.

For a follow-up experiment, compare the original model policy with your rule on the same cases. Keep the model, tool, prompt data and budget fixed. Record unnecessary calls, unsupported answers and successful completions separately. Reserve fresh prompts for evaluation once you have changed the policy. Store personal notes in the Git-ignored `local/` directory.
