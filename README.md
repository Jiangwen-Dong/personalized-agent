# Personalized Agent

Personalized Agent is a set of portable skills and a hands-on project for building a personal AI assistant. Start with a goal, choose the information the agent may use, and check its work. The skills run in existing clients. A separate experimental harness is on the [roadmap](ROADMAP.md).

## Start Lab 1

From this checkout, run the meeting brief exercise with Python 3.9 or newer.

```sh
python3 -B -m labs.lab1
```

Predict one scheduling decision at a time. The [lab guide](docs/first-lab.md) then takes you through writing a tool and evaluating an agent. Everything runs locally with fictional data. No API key, calendar, or package installation is needed.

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

Run the offline project tests with `python3 -B -m unittest discover -s tests -v` on macOS or Linux. The learner's [coding exercise](labs/lab1/exercise.py) has a separate checker.
