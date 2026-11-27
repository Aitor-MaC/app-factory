# How it works

[← README](../../README.md) · [Español](../es/como-funciona.md)

You talk to one agent, the **orchestrator**. It writes no product code: it runs the other agents, talks to you, and enforces the quality gates. If a gate fails, the work goes back; it never skips a gate to go faster.

**Principle: ask everything up front, then finish alone.** You only take part in phases 0, 1 and 1b. After that the project reaches the end without you. In autonomous mode the orchestrator never waits for an answer: it decides by the policy below and writes each decision to `decisiones.md`.

## Phases

| Phase | What happens | Instructions |
|---|---|---|
| **0 Brief** | A few questions: what you want, platform, where it will run, whether there is a stack template to start from. | [fases/f0-f1.md](../../fases/f0-f1.md) |
| **1 UI research ∥ interview** | In parallel: the design director studies reference apps and writes the design direction plus a mock (`01-mock.html`); the orchestrator interviews you about requirements. | [fases/f0-f1.md](../../fases/f0-f1.md) |
| **1b Launch gate** | The last interaction: autonomous or gated mode, deploy target, what to do when done, parallelism, token ceiling, credentials, new skills, model priorities, optional red team, and **approval of the mock**. Permissions are approved once. | [fases/f1b-arranque.md](../../fases/f1b-arranque.md), [preflight.md](../../preflight.md) |
| **2 Plan** | The planner writes the plan (no code), the task index and a code map; other agents write one card per task. Tasks are grouped into waves and the critical path is computed. | [fases/f2-f3.md](../../fases/f2-f3.md) |
| **3 Architecture review** | Two architects who do not know about each other review the plan: one for architecture, one for security and operations. Both must approve (up to 3 rounds). | [fases/f2-f3.md](../../fases/f2-f3.md) |
| **4 Development** | Tasks run in parallel in separate git worktrees, with TDD. Each task passes code review (and security review when it touches anything sensitive) before it merges. | [fases/f4-desarrollo.md](../../fases/f4-desarrollo.md) |
| **5 Close-out** | Full test suite and build, a final Semgrep + supply-chain sweep, worktree cleanup, architecture diagrams and documentation, lessons and templates for future projects, token report, summary, push to the git remote. | [fases/f5-f6.md](../../fases/f5-f6.md) |
| **6 Deploy** | Deploy, or leave exact steps to do it by hand, or skip. Automatic rollback if it fails. | [fases/f5-f6.md](../../fases/f5-f6.md) |
| **RT Red team** *(optional)* | An agent attacks your running app in local or staging. Confirmed findings become fix tasks; then it re-tests only those. | [fases/redteam.md](../../fases/redteam.md) |

Phase files are read only when the phase starts, to keep the orchestrator's context small.

## Roles

| Role | Does | Default model |
|---|---|---|
| ui-researcher (design director) | Design read, references, tokens, mock | Opus |
| planner | Plan, task index, code map | Opus |
| architect-reviewer ×2 | Architecture review / security-operations review | Opus (architecture one with Codex when available) |
| developer | One task with TDD in its own worktree | Sonnet (Opus for UI and critical tasks; Codex by rotation) |
| code-reviewer | Reviews each task's diff | Opus (Codex by rotation) |
| security-reviewer | Security review of sensitive tasks and the final sweep | Opus |
| checklist, documentador, diagramador, retro, deployer, template-harvester | Review checklist, docs, diagrams, lessons, deploy, stack templates | Sonnet |
| skill-scout / skill-auditor | Propose and audit new third-party skills for the project | Sonnet / Opus |
| redteam | Optional dynamic security testing of the app | Opus |

The rule is **Sonnet writes, Opus judges**: it spends fewer tokens and finishes sooner. Role definitions live in [agents/](../../agents/).

## Quality gates

- **[quality-bar.md](../../quality-bar.md)**, shared by developers and reviewers. Blocking items include: no dead or placeholder code, no speculative abstractions, no duplication, no unnecessary dependencies, real and reliable tests (fixtures from the real producer, no real clock, order-independent, not passing if the code returned nothing), "absent ≠ zero", explicit units, no swallowed errors, validation at trust boundaries, idempotent operations, typed code, accessibility.
- **[ui-premium.md](../../ui-premium.md)** for anything with a UI: no default LLM design reflexes, intentional colour and type, every state designed, purposeful motion, real responsiveness, AA accessibility. UI tasks are not approved without screenshots at 1440 and 390 px.
- A review ends in `VEREDICTO: APROBADO` or `VEREDICTO: CAMBIOS REQUERIDOS`. Changes required → back to the same developer with only those findings. After 2 failed cycles the task moves up to Opus; after 2 more it is marked `BLOQUEADA` and the rest continues.

## Change lanes

When you ask for a change to a running or finished project, the orchestrator picks a lane first:

| Lane | When | How |
|---|---|---|
| **Fast** | Inside the existing structure: 1–3 code files, no new dependencies | The orchestrator does it itself, runs the affected tests and commits |
| **Medium** | A bounded feature over more than 3 files, or anything that may never take the fast lane | One task card, one developer, one review |
| **Hotfix** | Production is broken | Minimal fix and deploy first, full review right after |
| **Full** | Re-engineering, a new module, architecture or data-model changes | The whole flow |

Auth and permissions, money, migrations, persistent data, secrets and deploy configuration **never** take the fast lane.

## Claude + Codex

With Codex available, agents are split **2 Claude : 1 Codex**, counting authors and reviewers, and what one model writes the other reviews. Details and how to turn it off: [configuration](configuration.md#codex-second-model-vendor).

## Autonomous mode

| Situation | What the orchestrator does |
|---|---|
| Both architects approve | The plan is approved; you see it in the final summary |
| Architects still disagree after 3 rounds | Picks the safest option, and the simplest among equals |
| A task is still blocked after 3 review cycles | Marks it `BLOQUEADA` and continues with what does not depend on it |
| An agent asks for a second budget increase | Grants it if the project stays under its token ceiling; otherwise stops at a stable point and tells you |
| An ambiguous requirement | Takes the most conservative reading and never adds features |
| A command that is not authorised | Looks for an authorised alternative or leaves it pending |
| Deploy fails | Rolls back, at most 2 attempts, then tells you |

## Tokens and time

- Agents are launched with a description `AF <slug> <task> <role>`; that is how `af.py tokens` attributes usage from Claude Code transcripts to roles and tasks.
- Each role has a token budget. Agents are never cut off for budget; an agent that grows past 100k tokens of context hands over to a fresh one.
- Agents read distilled context (code map, their task card, the review checklist), never the whole plan. The orchestrator reads verdicts and summaries, not full diffs.
- After each project, `af.py calibrar` recalculates budgets from real usage, and estimates improve over time.

## Files in a project

Everything app-factory produces about the process lives in `docs/app-factory/` inside the project: brief, requirements, design direction and mock, plan, task cards, reviews, decisions, progress log, summary, deploy notes and, if requested, the red-team report. The project's own `README.md`, `docs/` and `docs/arquitectura.md` (Mermaid diagrams) are written for whoever uses and maintains the app.
