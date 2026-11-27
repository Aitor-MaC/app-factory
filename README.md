# app-factory

**English** · [Español](README.es.md)

A Claude Code skill that runs a full team of AI agents to build an app or service end to end, with real quality gates instead of "looks done to me". You describe what you want; the team researches the UI, interviews you, writes and reviews a plan, builds it with TDD, and blocks anything that fails code or security review.

```
brief → UI research ∥ product interview → launch gate → plan → 2 architects review
      → parallel developers (TDD) → code review + security review → close-out → deploy
      → optional red team against your running app
```

## Why it is different

- **Gates that actually block.** Every task is reviewed before it merges. A blocking finding sends the work back; the orchestrator never skips a gate to go faster. A single quality bar ([quality-bar.md](quality-bar.md)) is shared by developers and reviewers.
- **"Doesn't look AI-made" as a hard rule.** A design director agent studies reference apps with dedicated design skills and produces a mock you approve before any code is written. UI tasks are checked against [ui-premium.md](ui-premium.md) with screenshots at 1440 and 390 px.
- **Ask everything up front, then finish alone.** You only take part in the first phases. After the launch gate the team works autonomously and writes down every decision it makes.
- **Two model vendors, cross-review.** If [Codex](https://github.com/openai/codex) is installed, work is split **2 Claude agents per 1 Codex agent**, counting author and reviewer. What one writes, the other reviews, so a different model catches what the author missed and neither quota runs out at once.
- **The right lane for each change.** Small fixes skip the whole machinery; risky areas (auth, money, migrations, secrets) never take the fast lane.
- **Optional red team.** At the end, an agent attacks your own app in local or staging (IDOR, business logic, injections, SSRF, uploads, sessions…) and confirmed findings are fixed before delivery.
- **Visible and measurable.** A local dashboard shows every agent, task, wave and critical path; token usage is tracked per role and task, and budgets are recalibrated from real usage after each project.
- **Memory across projects.** Lessons learned, stack templates and calibrated budgets are kept and reused.

## Quick start

```bash
git clone https://github.com/Aitor-MaC/app-factory.git
cd app-factory
./install.sh --check     # shows what is missing, changes nothing
./install.sh             # installs into ~/.claude/skills (and Xcode on macOS)
```

Then, in Claude Code:

```
/app-factory
```

or just say *"build me an app that…"*. Other useful prompts: *"how are my projects going?"* (dashboard) and *"how many tokens has X used?"*.

app-factory depends on several public skills that are **not bundled** here. See [docs/en/installation.md](docs/en/installation.md) for the list, their sources and how to install them safely.

## Documentation

| | English | Español |
|---|---|---|
| Installation and dependencies | [docs/en/installation.md](docs/en/installation.md) | [docs/es/instalacion.md](docs/es/instalacion.md) |
| Configuration (Codex, portal, dashboard, environment variables) | [docs/en/configuration.md](docs/en/configuration.md) | [docs/es/configuracion.md](docs/es/configuracion.md) |
| How it works (phases, roles, gates, models) | [docs/en/how-it-works.md](docs/en/how-it-works.md) | [docs/es/como-funciona.md](docs/es/como-funciona.md) |

The skill's own instructions ([SKILL.md](SKILL.md), [agents/](agents/), [fases/](fases/)) are written in Spanish. Claude follows them in any language and answers you in yours.

## Supported environments

- **Claude Code** (CLI, desktop, IDE extensions) — full support.
- **Claude in Xcode** — supported; see [fases/xcode.md](fases/xcode.md).
- **GitHub Copilot** (VS Code, Visual Studio, Copilot CLI) — supported with adaptations described in [fases/copilot.md](fases/copilot.md). Token tracking is not available there.

Requirements: `git`, Python 3.9+ and Bash (Git Bash on Windows). Codex, Semgrep and the REA reverse-engineering tools are optional.

## Contributing

Issues and pull requests are welcome. Please keep changes small, explain why, and run `python3 scripts/af.py selftest` before sending a PR.

## License

[MIT](LICENSE). Bundled third-party content keeps its own license: see [NOTICE.md](NOTICE.md).
