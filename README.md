# Personalized Agent

Personalized Agent helps an existing AI agent agree on a goal and which sources it may use before it reads personal or project files. Its first portable skill, [`session-initialize`](skills/session-initialize/SKILL.md), works with the Agent Skills format and uses ordinary chat for intake.

## What a session looks like

Start with a goal in your own words, then choose chat only, specific sources, or the working folder with named extras. You can restrict a source to a purpose such as writing style, exclude files, or change the agreement as the task evolves. A clear opening prompt can cover both questions:

> Draft a one-page project proposal. Use `brief.md` for facts and `sample.md` for style only. Draft it in chat.

If file access is approved, the skill checks for an appropriate runtime read boundary before using those sources. Actual file access is enforced by the host or an isolated environment. Each new session establishes its own scope.

## Get started

Pick your client in the [setup guide](SETUP.md) and copy the same skill directory to its supported location. The guide covers nine local clients, manual invocation, first-turn onboarding, and how to verify a read boundary.

Use the [acceptance scenarios](tests/session-scenarios.md) to check behavior on a new client or after changing the skill. Keep personal sources and session history outside this repository.
