# Configuration

[← README](../../README.md) · [Español](../es/configuracion.md)

app-factory works with no configuration. Everything on this page is optional.

## Environment variables

| Variable | What it does |
|---|---|
| `AF_SKILLS_REPO` | Git repository with your reviewed dependency skills (one folder per skill). `install.sh` copies them from there. See [installation](installation.md#dependency-skills). |
| `AF_AUTO_INSTALL=1` | Lets the skill install missing free tools and skills without asking you first. By default it asks. |
| `AF_PORTAL_HOST`, `AF_PORTAL_USER`, `AF_PORTAL_URL`, `AF_PORTAL_DATA` | Optional shared portal (see below). |
| `AF_PANEL_HOST`, `AF_PANEL_DATA`, `AF_PANEL_AUTH`, `AF_PANEL_PUBLIC` | Run the dashboard as a network server (see below). |

## Codex (second model vendor)

If the [Codex CLI](https://github.com/openai/codex) is installed and logged in (`codex login status`), app-factory shares the work with it: **2 Claude agents for every Codex agent**, counting both author and reviewer. What one writes, the other reviews.

- Routine tasks rotate by task number modulo 3: one is written by Codex and reviewed by Claude, one is written by Claude and reviewed by Codex, and one is done entirely by Claude.
- UI tasks, security reviews and critical tasks with security stay with Claude: they need screenshots and Claude's security skills.
- Default Codex models are set in `CODEX_MODELS` in `scripts/af.py` (`developer` ≈ Sonnet, `reviewer` ≈ Opus). Change them there if your account uses other names.
- Codex runs from the shell with the prompt passed **on stdin**. Passing it as an argument makes `codex exec` wait for stdin forever when launched in the background.
- If Codex is missing or out of quota, that work goes to Claude automatically.
- To disable it, add to the project's `docs/app-factory/modelos.md`:
  ```
  - rol:developer -> sonnet
  - rol:code-reviewer -> opus
  ```

## Model rules per project

`docs/app-factory/modelos.md` in each project overrides the default model table. One rule per line:

```
- área:ui -> opus          # every UI task with Opus
- T12 -> codex             # a specific task with Codex
- crítica -> opus          # every critical task
- rol:code-reviewer -> opus
```

Valid models: `opus`, `sonnet`, `haiku`, `fable`, `codex`, `codex-alto`. The launch gate proposes these rules from the brief; you can also ask for changes in chat ("do the visual part with Opus").

## Dashboard

```bash
python3 ~/.claude/skills/app-factory/scripts/af.py panel     # Windows: python
```

Open http://127.0.0.1:47321 (if the port is busy, it uses the next free one and tells you). It is read-only and, by default, only reachable from your own machine. It shows every registered project, each agent at its desk, phases, tasks, waves and the critical path, refreshing every 4 seconds.

Command-line equivalents: `af.py status` (all projects), `af.py estado <slug>` (next phase and ready tasks), `af.py tokens [slug]` (token usage), `af.py vigilar` (problems only).

### Dashboard as a network server

To serve it to your LAN (for example from a small home server):

```bash
AF_PANEL_HOST=0.0.0.0 AF_PANEL_DATA=/var/lib/af-panel/data.json \
AF_PANEL_AUTH=/etc/af-panel/auth python3 scripts/af.py panel 8092
```

- `AF_PANEL_DATA`: the file the portal receives (see below). The server shows that data instead of computing its own.
- `AF_PANEL_AUTH`: password file with one line `user:salt_hex:hash_hex` (PBKDF2-SHA256). Create it with `python3 -c "import sys; sys.path.insert(0,'scripts'); import panel; print(panel.auth_line('admin', 'your-password'))"`.
- `AF_PANEL_PUBLIC=1`: serve without a password. Only on a trusted network, behind a firewall.
- The server refuses to listen on the network without one of those two.

## Optional portal (several machines, one dashboard)

If you work on several computers, each one can publish its dashboard data over SSH to a server you own, which merges them. The server never connects to your computers.

1. On the server, run the dashboard in server mode (above) as an unprivileged service.
2. On each computer, set the portal variables and connect:
   ```bash
   export AF_PORTAL_HOST=192.0.2.10          # server address
   export AF_PORTAL_USER=me                  # SSH user on the server
   export AF_PORTAL_URL=http://192.0.2.10:8092
   export AF_PORTAL_DATA=/var/lib/af-panel/data.json   # optional; this is the default
   python3 ~/.claude/skills/app-factory/scripts/af.py conectar
   ```
   `conectar` creates its own SSH key (`~/.ssh/af_panel`), adds an `af-portal` alias to `~/.ssh/config`, asks for the server password **once** to authorise the key, writes `~/.claude/app-factory/panel-remoto.json` and installs the hooks.
3. Claude Code **hooks** then send the data on every tool call, subagent or end of turn (at most every 10 s), at no token cost. As a fallback, `af.py autoarranque` starts a publisher at login that sends every 15 s.

Check it with `af.py conectar --check` and `af.py hooks --check`. Without the `AF_PORTAL_*` variables, nothing is published and nothing fails.

## Memory across projects

When a project closes, app-factory updates `~/.claude/app-factory/`: lessons learned (`lecciones.md`), stack templates (`plantillas.md`) and calibrated token budgets. To share them between machines, make that folder a git repository with a private remote; the skill commits and pushes there at the end of each project. Without a remote, it stays local.

## Publishing projects

At the launch gate you choose what to do with each finished project: push it to its git remote (private or public) or not. app-factory uses plain `git push`, so it works with GitHub, GitLab, Gitea or any other host. Deployment targets (Vercel, Docker, a server over SSH, Hostinger, App Store…) are chosen in the same place.
