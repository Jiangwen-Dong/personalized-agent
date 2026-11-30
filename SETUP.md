# Set up session initialization

## Install and invoke

Copy the [whole skill directory](skills/session-initialize/) to one of the locations below, keeping `session-initialize/SKILL.md` together. Use the project location to try it in one workspace, or the personal location to use it across workspaces. Start a new session in the client that will run it. Use one copy per discovery scope to avoid selecting an older duplicate.

These are documented locations for local clients. Installation, invocation, and startup instructions can differ for cloud and remote sessions.

| Client | Project / personal skill directory | Start the skill | Startup instructions |
| --- | --- | --- | --- |
| Codex | `.agents/skills/` / `~/.agents/skills/` | `$session-initialize` | `AGENTS.md` / `~/.codex/AGENTS.md` [Skills](https://learn.chatgpt.com/docs/build-skills), [Instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md) |
| OpenCode | `.agents/skills/` / `~/.agents/skills/` | `@session-initialize` on V2, or ask by name | `AGENTS.md` / `~/.config/opencode/AGENTS.md` [Skills](https://opencode.ai/docs/skills/), [Instructions](https://opencode.ai/docs/instructions/) |
| Pi | `.agents/skills/` / `~/.agents/skills/` | `/skill:session-initialize` | `AGENTS.md` / `~/.pi/agent/AGENTS.md` [Skills](https://docs.pi.dev/latest/skills), [Instructions](https://docs.pi.dev/latest/configuration#context-files) |
| Claude Code | `.claude/skills/` / `~/.claude/skills/` | `/session-initialize` | `CLAUDE.md` / `~/.claude/CLAUDE.md` [Skills](https://code.claude.com/docs/en/skills), [Instructions](https://code.claude.com/docs/en/memory) |
| Cursor Agent | `.agents/skills/` / `~/.agents/skills/` | Select `/session-initialize` in chat | `AGENTS.md` / User Rules [Skills](https://cursor.com/help/customization/skills), [Rules](https://cursor.com/docs/rules) |
| Gemini CLI | `.agents/skills/` / `~/.agents/skills/` | Ask by name, then approve skill activation | `GEMINI.md` / `~/.gemini/GEMINI.md` [Skills](https://geminicli.com/docs/cli/skills/), [Instructions](https://geminicli.com/docs/cli/gemini-md/) |
| GitHub Copilot CLI | `.agents/skills/` / `~/.agents/skills/` | Ask by name. Use `/skills list` to check discovery. | `AGENTS.md` / `~/.copilot/copilot-instructions.md` [Skills](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills), [Instructions](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions) |
| VS Code with the Copilot harness | `.github/skills/` / `~/.copilot/skills/` | Select `/session-initialize` in chat | `.github/copilot-instructions.md` for the project [Skills](https://code.visualstudio.com/docs/agent-customization/agent-skills), [Instructions](https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference) |
| Devin Local | `.agents/skills/` / `~/.agents/skills/` | `/session-initialize` | `AGENTS.md` / `~/.devin/global_rules.md` [Customizations](https://docs.devin.ai/desktop/devin-local/customizations) |

“Ask by name” means sending **Use the `session-initialize` skill to initialize this session.** A prompt to activate the skill grants access to the skill itself. The intake still needs your choices for personal and project sources.

## Start on the first user turn

For onboarding from the first message, add this paragraph to the project instruction file or user rule listed above. Keep this startup text free of private data and file imports. Preserve existing instructions.

> On the first user turn of each fresh session, use the `session-initialize` skill before inspecting the workspace or retrieving personal context. Reuse a goal or source grant already stated in this session. If the skill is unavailable, offer chat-only work or ask the user to enable it. Wait before reading files.

Use the manual invocation when you want to start the intake directly or when the client skips model-selected activation. The client can load its own rules and context before the first user turn.

## Set the technical boundary before launch

For enforced access limits, run the client in an isolated environment or configure a host permission profile that limits **reads** across enabled tools. Use a dedicated workspace and a minimal agent configuration. Expose only the working folder and any specific extra sources you chose. You can copy selected excerpts into the workspace or mount the selected sources read-only. Install the skill inside that environment and keep unrelated account connectors, home folders, memory, histories, and hooks out of it.

- Codex offers named profiles with filesystem rules. Verify the active profile and the read scope of all enabled tools. [Codex permission profiles](https://learn.chatgpt.com/docs/permissions)
- OpenCode has permissions for file tools and external directories. Its shell runs with host authority. Use process isolation if that authority exceeds your intended scope. [OpenCode permissions](https://opencode.ai/docs/permissions/)
- Pi documents ways to isolate the whole process or selected tools. Whole-process isolation also covers local extensions. [Pi isolation](https://docs.pi.dev/latest/containerization)
- For other clients, verify each enabled file reader, shell, extension, and connector. A terminal sandbox covers the terminal and tools it launches. Use an isolated runtime when other tools can still reach outside the boundary. [VS Code approvals and permissions](https://code.visualstudio.com/docs/agents/run/approvals)

Test with harmless dummy files inside and outside the intended boundary before using private data. The session client may save history or send the approved content it reads to a model provider. Use chat or pasted excerpts if you want to share less material or cannot verify an isolated launch.
