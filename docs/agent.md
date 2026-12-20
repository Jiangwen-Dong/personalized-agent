# Run your personal agent

The runtime, model adapter, tools, SQLite store and browser interface are written in this repository. The local model supplies the language capabilities. The three [portable skills](../SETUP.md) still work independently in existing clients.

## First run

Use Python 3.9+ from the repository root. The guided tour uses the standard library and runs without weights, services or an API key.

```sh
python3 -m personal_agent --temporary
```

Open the private URL printed by the server. The part after `#` is a per-process access token. Keep it private. A restart creates a new link. Without `--temporary`, chats, ratings, plans, copies of attached text and confirmed memories are saved under `~/.local/share/personalized-agent/`. Choose a separate private directory with `--data-dir`. Use one database per trusted person. Stop with Ctrl+C.

The offline guide recognizes the formats below. **Quick guide** fills the composer with examples. For free-form conversation, start the [Qwen adapter](#live-qwen).

1. Select **Personal** or **General** before the first message. Enter a project and purpose. Both allow free text. A new chat starts with project memory disabled.
2. Try `Calculate (18/24)*100` or `Slot 45 09:00-12:00 busy 09:30-10:00`. Expand the line above the reply to inspect the result. Use `busy none` for a completely free window.
3. Try `Plan a project proposal`. Tick a step, then send `Next step`. **Edit plan** lets you revise or reorder the checklist. Identical steps keep their checkmarks. You can also create a checklist from **Context → New plan** without a model.
4. Enable **Context → Project memory**. Send `Remember codename = Juniper`. Review the draft, edit it if needed, then choose **Save memory**. Creating a draft alone gives future chats no access.
5. Start a new chat in the same project. Compare `Search codename` with memory disabled and enabled. Select the source ID under the answer to inspect the evidence. Edit the fact in Context, repeat the lookup, then forget it. Old IDs cannot retrieve overwritten or removed values. You can also paste or attach a short UTF-8 text or Markdown note and search by keyword.

## Live Qwen

The adapter uses an existing local cache of [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) at revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. A tested combination is Python 3.12, PyTorch 2.8 with CUDA, Transformers 4.57.6 and a BF16-capable GPU. Use a compatible PyTorch installation and a model cache prepared on the inference machine. Loading is offline and uses safetensors. The runtime does not install packages or download weights.

**First-time preparation.** Skip this step if the inference environment already has the packages and weights. In an isolated environment with a compatible CUDA build of PyTorch, the following commands install Transformers and explicitly [download the pinned snapshot](https://huggingface.co/docs/huggingface_hub/en/guides/download) into your user cache. This step needs network access and several GB of disk space.

```sh
python3 -m pip install 'transformers==4.57.6'
python3 -c 'from huggingface_hub import snapshot_download; from personal_agent.models import MODEL, REVISION; snapshot_download(MODEL, revision=REVISION, allow_patterns=["*.json", "*.txt", "*.safetensors"])'
```

**Start inference.** Use an already allocated idle GPU on a shared host. Never start a competing job on someone else's allocation.

```sh
# On an authorized machine, select a single available device first.
export CUDA_VISIBLE_DEVICES="<allocated GPU UUID>"
export HF_HUB_OFFLINE=1
python3 -m personal_agent --model qwen --temporary
```

For a remote server, keep the listener on loopback. In another terminal use `ssh -N -L 8765:127.0.0.1:8765 user@server`, substituting your SSH destination. Open the printed URL in a browser on the client. Use the same port on both ends if you change `--port`. Prompts, attached data and history are processed on the machine running the server.

Try “Make a three-step plan to prepare a research presentation”, then “What is the next incomplete step in my plan?” For scheduling, give a single 24-hour window, followed by a complete busy list and an unambiguous duration. Use “I work 09:00 to 12:00. My only busy time is 09:30–10:00. Find the first free 45 minutes.” No calendar is connected. No reminders, bookings or external messages are sent.

## Follow a decision in the code

| Boundary | Implementation | What to inspect |
| --- | --- | --- |
| Fresh chat | [Browser](../personal_agent/static/app.js) and [request handler](../personal_agent/web.py) | Project, purpose and explicit access, request ID, version and cancellation |
| Context | [Store](../personal_agent/store.py) and [message packing](../personal_agent/runtime.py) | Only this chat's recent pairs since the latest context reset, up to 3,200 characters, plus the current request, purpose and authorized record labels |
| Policy | [Model adapter](../personal_agent/models.py) | One proposal, plain answer or question. Greedy Qwen with up to 384 generated tokens per decision, a per-call 8,192-token ceiling and a closing-tag stop |
| ReAct | [Decision loop](../personal_agent/runtime.py) | Observe a tool result, update the available actions and decide again. Up to four action attempts, one final response, duplicate detection and a cooperative time limit |
| Execution | [Registry](../personal_agent/tools.py) and [schedule binding](../personal_agent/schedule.py) | Schema checks and host-owned capabilities. The host calculates intervals from the request, renders progress from checked boxes and stops at a memory review request |
| Persistence | [SQLite transactions](../personal_agent/store.py) | A version check rejects stale state. Only a finished turn commits its staged plan. The model cannot approve its own memory draft |
| Evaluation | [Development probes](../checks/live.py), [transfer probes](../checks/transfer.py) and [UI checks](../checks/browser.py) | Check observable decisions, final answers and stored state separately |

This implementation of [ReAct](https://arxiv.org/abs/2210.03629) interleaves decisions with observations. For example, the model can search an approved note, use the returned counts in a calculation, then answer. Inspect the action names, evidence and token totals. The application has no hidden-reasoning log. A model's claim about a saved fact or completed task is weaker evidence than the state shown in Context or the checklist.

The policy is hybrid. The host hides scheduling when the request contains no clock time. It supplies a lookup hint when at least two query terms match a record label and an arithmetic hint after a numeric search for a calculation request. The Qwen adapter renders these hints in the user portion of the model template. They do not modify your stored message or grant a tool. The model still chooses the action and its arguments.

## Data boundaries

- **One operator.** Use a trusted machine and private directory. The application is a local development server with a bearer link, loopback binding, host and origin checks. Anyone with the link and local access can administer all projects. Project names select a retrieval scope within one profile. They provide no isolation between people.
- **No device browser.** The server receives text you explicitly attach after preview. Up to eight notes of 16,000 characters each per chat. No model tool opens a path, runs a shell or accesses a remote calendar. Tool outputs can still contain misleading text.
- **Scoped lookup.** Only this chat's notes and enabled project memories are searchable. BM25 ranks chunks after filtering. IDs such as `M4.v2` or `N3@440` identify memory revisions or note character offsets. The app keeps the current memory value with a revision number. A correction replaces the old value.
- **Revocation.** Removing a note, disabling access, editing or forgetting a memory invalidates affected model history and hides possibly derived plans from subsequent inference. Current turns may already have seen the old data. The host checks for version changes between decisions and again before committing. Prior messages and checklists remain visible to you. Delete those chats separately to remove copies. Deleting a chat preserves separately approved project memories. No guarantee of erasing backups or operating-system copies.
- **Plan edits.** Changing a checklist starts a fresh model context to avoid replaying stale progress. Your visible history stays intact. An edit to a hidden checklist keeps it private.
- **Limits.** The database is plaintext. The model can make unsupported claims, miss facts and misunderstand times. Tool checks constrain actions. Free-form prose needs human review. The server serializes generations, streams status events and supports cooperative cancellation between tokens. The time budget is checked around model calls. It cannot forcibly interrupt a hung driver. There is no background worker or hosted API.

## Measure and reproduce

Thumb ratings are optional. Completed turns carry local metadata. Review counts with `python3 -m personal_agent.usage` or explicitly export one row per completed turn with `python3 -m personal_agent.usage --jsonl`. The export uses session numbers, tool names, statuses, latencies, token counts when known and optional votes. Cost is unknown. It omits prompts, arguments, answers and evidence. Treat this metadata as private. Cancelled and interrupted requests have no committed turn.

```sh
python3 -B -m unittest discover -s tests
# Optional. Requires a separate Playwright installation and Chromium.
python3 -m checks.browser
# Optional. Requires the cached model environment above.
python3 -m checks.live
python3 -m checks.transfer
python3 -m checks.transfer --audit
python3 -m checks.browser --qwen
```

The browser check creates an in-memory server and uses fictional inputs. Pass `--screenshots screenshots` to keep local images. The live scripts print results for review. A normal process exit alone says nothing about model accuracy.
