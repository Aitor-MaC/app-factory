# Entorno GitHub Copilot (VS Code, Copilot CLI)

Estás en Copilot si no tienes la herramienta `Agent` de Claude Code pero sí la de subagentes de Copilot (`agent`, antes `runSubagent`), o si el usuario lo dice. El flujo, los roles, las puertas de calidad y los documentos son **los mismos**. Solo cambia la forma de hacer algunas cosas:

| En Claude Code | En Copilot |
|---|---|
| `Agent` con `model` y `effort` | Herramienta `agent`/`runSubagent`. Pasa el modelo en la llamada si la herramienta lo admite. Si no, usa el del selector de chat. Regla igual: un Claude Sonnet para escribir y un Claude Opus para juzgar. Sin Claude, el modelo más capaz para juzgar y uno rápido para escribir |
| `description: AF <slug> <tarea> <rol>` | Copilot no la guarda. Pon igualmente esa etiqueta al principio del prompt; el registro de progreso es lo que cuenta |
| `isolation: "worktree"` | Crea tú el worktree: `git worktree add ../wt/<slug>-<tarea> -b <tarea>` y pásale la ruta al agente |
| SendMessage para correcciones | No existe: cada corrección es un **relevo** (`fases/f4-desarrollo.md`) con la ficha, el worktree, el informe anterior y los hallazgos |
| Monitor en segundo plano | Lee `progress.log` y ejecuta `af.py vigilar` cada vez que termine un agente |
| Presupuestos y tokens (`af.py budget`, `tokens`) | Copilot no deja transcripts legibles: no hay medición de tokens. Se mantienen los límites de lectura de `progress.md` |
| Permisos de `.claude/settings.local.json` | VS Code pide aprobación por comando. En la puerta de arranque, enseña la lista de comandos al usuario para que los añada a `chat.tools.terminal.autoApprove` en su configuración |

- **Skills**: Copilot carga las de `~/.claude/skills`, `~/.copilot/skills`, `~/.agents/skills` y las del proyecto (`.github/skills`, `.claude/skills`). Para usar una concreta, haz que el agente lea su `SKILL.md`, igual que en Claude Code.
- **Subagentes en paralelo**: si el entorno ejecuta varias llamadas a `agent` a la vez, lanza las tareas listas juntas; si no, en secuencia y en el orden de `af.py estado`.
- **Panel**: `af.py panel` funciona igual. Lee el registro de progreso, así que los agentes deben escribir en él con `af.py log`. La señal "en vivo" y la animación por herramienta dependen de los transcripts de Claude Code y en Copilot no aparecen: los estados salen solo del registro.
