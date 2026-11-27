# Installation

[← README](../../README.md) · [Español](../es/instalacion.md)

## Requirements

- `git`, Python 3.9+ and Bash. On Windows, use Git Bash (it comes with [Git for Windows](https://git-scm.com/download/win)).
- [Claude Code](https://docs.claude.com/en/docs/claude-code), or Claude in Xcode, or GitHub Copilot.
- Optional: [Codex CLI](https://github.com/openai/codex) (shares the work with Claude, see [configuration](configuration.md)), [Semgrep](https://semgrep.dev/) (security scans) and a Chromium-based browser (UI screenshots).

## Install

```bash
git clone https://github.com/Aitor-MaC/app-factory.git
cd app-factory
./install.sh --check    # what is missing; changes nothing
./install.sh            # install
```

| Option | Installs into |
|---|---|
| *(none)* | Claude Code (`~/.claude/skills`) and, on macOS, Claude in Xcode |
| `--claude-code` | Claude Code only |
| `--xcode` | Claude in Xcode only |
| `--agents` | `~/.agents/skills`, shared by Xcode 27, Copilot and other agents |
| `--copilot` | `~/.copilot/skills` (Copilot CLI and cloud agent). Not needed for VS Code, which already reads `~/.claude/skills` |
| `--visualstudio` | Visual Studio with Copilot (`~/.copilot/skills` and `~/.mcp.json`) |
| `--no-tools` | Skip the optional tools (see below) |
| `--sin-portal` / `--portal` | Never / always connect to the optional portal ([configuration](configuration.md)) |
| `--forzar-mcp` | Replace an existing `rea` MCP server registered with another version |

To update: `git pull && ./install.sh`.

## Dependency skills

app-factory orchestrates other public skills. They are **not bundled**: install each one from its source. Every skill is code and instructions your agents will run, so **review it before installing** (see [Installing third-party skills safely](#installing-third-party-skills-safely)).

| Skill | Used for | Source | Path in the repo |
|---|---|---|---|
| `brainstorming`, `writing-plans`, `test-driven-development`, `receiving-code-review`, `systematic-debugging`, `verification-before-completion` | Interview, plan, TDD, review handling, debugging, verification | [obra/superpowers](https://github.com/obra/superpowers) | `skills/<name>` |
| `semgrep`, `differential-review`, `sharp-edges`, `supply-chain-risk-auditor`, `fp-check` | Security review and scans | [trailofbits/skills](https://github.com/trailofbits/skills) | `plugins/<plugin>/skills/<name>` |
| `taste-skill` | Design read and direction | [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | `skills/taste-skill` |
| `impeccable` | UI audit, "AI slop" test | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | `.claude/skills/impeccable` |
| `hallmark` | Page structure, anti-slop | [Nutlope/hallmark](https://github.com/Nutlope/hallmark) | `skills/hallmark` |
| `emil-design-eng` | Motion and polish | [emilkowalski/skills](https://github.com/emilkowalski/skills) | `skills/emil-design-eng` |
| `ui-ux-pro-max` | Styles, palettes, type pairings | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | `.claude/skills/ui-ux-pro-max` |
| `code-review-skill` | Code review guidance | [awesome-skills/code-review-skill](https://github.com/awesome-skills/code-review-skill) | repo root |
| `reverse-engineer-anything` | Analysing legacy binaries and apps (optional) | [morluto/rea](https://github.com/morluto/rea) | `.agents/skills/reverse-engineer-anything` |

Each skill folder (the one with its `SKILL.md`) goes into `~/.claude/skills/<name>/`. `install.sh` then copies them to the other targets you choose (Xcode, Copilot…).

If you keep your reviewed skills in a git repository, point the installer at it and it copies them from there:

```bash
AF_SKILLS_REPO=https://git.example.com/me/my-skills.git ./install.sh
```

The repository must have one folder per skill at its root (`<name>/SKILL.md`). Without `AF_SKILLS_REPO`, the installer uses the ones already in `~/.claude/skills` and lists what is missing.

## Installing third-party skills safely

1. Clone the skill into a temporary folder (better: into a mirror you control, not straight from the original).
2. Scan it with [SkillSpector](https://github.com/NVIDIA/skillspector): `skillspector scan <folder> --format json --output report.json --no-llm`.
3. Read its `SKILL.md` and scripts yourself, looking for what a scanner misses: hidden instructions, requests to send data out, commands that download and run things.
4. Install only if it is clean, or if every serious finding is an explained false positive.

The same steps apply when app-factory proposes new skills for a project ([fases/skills-nuevas.md](../../fases/skills-nuevas.md)): it scans and audits them before use and never installs anything you have not approved.

## Optional tools

Unless you pass `--no-tools`, `install.sh` runs `scripts/install-tools.sh`, which installs free tools with winget (Windows), Homebrew (macOS) or apt (Linux):

- **Node.js, uv and Semgrep.**
- **[REA](https://github.com/morluto/rea) engines**, for reverse-engineering legacy apps: JDK 25, Ghidra 12.1.4 and jadx-headless-mcp 0.7.1. Ghidra and the jadx JAR are downloaded from their official releases and checked against the SHA-256 pinned in `scripts/install-tools.sh`; if it does not match, they are not installed.
- **The `rea` MCP server**, pinned to `rea-agents@6.8.0`, registered in Claude Code and VS Code/Copilot (and Copilot CLI or Xcode if you chose them).

Already-installed tools are reused. If you do not need REA, use `--no-tools`.

## Xcode

- Xcode reads its own skills folder, not `~/.claude/skills`, so the installer copies app-factory **and its dependencies** there. **Restart Xcode** after installing.
- On Xcode 27, if the assistant does not list `app-factory`, also run `./install.sh --agents` and restart Xcode again.
- Apple's own skills can be exported to Claude Code with `xcrun agent skills export ~/.claude/skills`.
- Details: [fases/xcode.md](../../fases/xcode.md).

## GitHub Copilot

- **VS Code** reads `~/.claude/skills`: a plain `./install.sh` is enough. Type `/skills` in the chat to check.
- **Visual Studio**: `./install.sh --visualstudio`, then restart Visual Studio.
- **Copilot CLI / cloud agent**: `./install.sh --copilot`.
- Behaviour differences (no SendMessage, no token tracking): [fases/copilot.md](../../fases/copilot.md).

## Check the installation

```bash
./install.sh --check
python3 ~/.claude/skills/app-factory/scripts/af.py selftest
```

On Windows, use `python` instead of `python3` if that is how Python is installed.
