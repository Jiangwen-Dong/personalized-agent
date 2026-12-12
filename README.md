# Personalized Agent

Personalized Agent adds scoped personal workflows to existing agent clients.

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
