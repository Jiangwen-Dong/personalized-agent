# Personalized Agent

Personalized Agent is a local, single-user assistant and a hands-on course in building one. Its Python ReAct loop connects a language model to scoped tools, a checkable plan, project memory and a browser UI. The [portable skills](SETUP.md) also run independently in existing clients.

## Open the agent

```sh
python3 -m personal_agent --temporary
```

Open the private link printed in your terminal. Try **Make a plan**, tick a step, then ask `Next step`. The default **Offline guide** uses deterministic examples and requires Python 3.9+ only. For live conversation use `--model qwen` with the [cached model setup](docs/agent.md#live-qwen). Omit `--temporary` to keep local history in a private SQLite database.

Choose a project and purpose before sending. Add a text note or turn on project memory in **Context**. A proposed memory needs your approval before it becomes available in another chat. The assistant has no file browser, shell or calendar connection. Read [how data, tools and cancellation work](docs/agent.md).

The [Qwen integration report](docs/agent-results.md) walks through a two-tool calculation, a missed memory and a wrong answer with a correct citation.

![Personal Agent with a local Qwen model, project selector and memory controls](docs/images/chat.png)

## Learn one module at a time

The [21-lesson course](docs/course.md) includes runnable references, prediction questions, checks and private practice copies. Fourteen lessons use only the Python standard library. Seven use small PyTorch models on CPU. Live Qwen exercises are optional.

```sh
python3 -m labs
python3 -m labs 3 --quiz
python3 -m labs 3 --init
python3 -m labs 3 --work
```

| Lesson | Run | What you practice |
| --- | --- | --- |
| [1 · Evaluate a meeting brief](docs/first-lab.md) | `python3 -B -m labs.lab1` | Predict a schedule, write a deterministic tool and grade outcomes. |
| [2 · How a model calls Python](docs/second-lab.md) | `python3 -B -m labs.lab2` | Follow a proposal through validation, execution and a second model turn. |
| [3–9 · Agent algorithms](docs/agent-labs.md) | `python3 -m labs 8` | Verify candidates, retrieve eligible facts and compare five clarification policies. |
| [10–17 · Language models](docs/model-labs.md) | `python3 -m labs 11 --plots` | Train a decoder, inspect its cache, learn a tool selector and measure serving trade-offs. |
| [18–21 · Systems and capstone](docs/systems-labs.md) | `python3 -m labs 21` | Compare workers, read a table, recover from a crash and reproduce a project report. |

Start directly with Lab 2 to explore the agent loop. Compare a rejected call with a corrected one, or make the decisions yourself.

```sh
python3 -B -m labs.lab2 denied
python3 -B -m labs.lab2 repair --json
python3 -B -m labs.lab2 --play
```

Read the [original tool experiment](docs/second-lab.md#a-small-reproducible-observation) and the [live model labs](docs/model-results.md) to see where extra samples, revision and adaptation helped or hurt.

## Keep your work out of Git

Run `python3 -B -m labs.lab1 init` to copy the [starter](labs/lab1/exercise.py) to `labs/lab1/solution.py`. Edit that copy and run `python3 -B -m labs.lab1 check`. Running `init` again preserves your work.

Git ignores the solution, `local/` for practice notes and scores, and a root `PROJECT.md` handoff. Share reusable improvements in the skills, docs, public starter, tests and synthetic examples. Review `git diff --cached` before publishing. Other sync services may still copy ignored files. Keep sensitive data outside the checkout.

## Use the existing workflows

| Feature | Use it to |
| --- | --- |
| [`session-initialize`](skills/session-initialize/SKILL.md) | Agree on the goal and approved sources before reading personal or project files. |
| [Session feedback](SETUP.md#record-session-feedback-in-codex) | Record local session metadata and mark the result usable or unusable. |
| [`daily-brief`](skills/daily-brief/SKILL.md) | Plan your day or review the week using your tasks and optional calendar availability. |
| [`project-handoff`](skills/project-handoff/SKILL.md) | Save a project checkpoint and resume from the next action in a later session. |

## What a session looks like

Start with a goal in your own words, then choose chat only, specific sources, or the working folder with named extras. You can restrict a source to a purpose such as writing style, exclude files, or change the agreement as the task evolves. A clear opening prompt can cover both questions:

> Draft a one-page project proposal. Use `brief.md` for facts and `sample.md` for style only. Draft it in chat.

If file access is approved, the skill checks for an appropriate runtime read boundary before using those sources. Actual file access is enforced by the host or an isolated environment. Each new session establishes its own scope.

## Get started

Pick your client in the [setup guide](SETUP.md) and copy the skill folders you want to its supported location. The guide covers nine local clients, manual invocation, first-turn onboarding, and how to verify a read boundary.

Use the [acceptance scenarios](tests/session-scenarios.md) to check behavior on a new client or after changing a skill. Keep personal sources and session history outside this repository.

## Build and learn

Follow the [16-week plan](ROADMAP.md#a-16-week-first-pass) to build the agent and study the underlying models together. The [study guide](docs/study-guide.md) connects each concept to an experiment and an interview question.

Run `python3 -B -m unittest discover -s tests -v` for the offline tests, `python3 -m labs --all` for the standard-library lessons or `python3 -m labs --all --with-torch --plots` for all 21. The learner's [coding exercise](labs/lab1/exercise.py) has a separate checker.
