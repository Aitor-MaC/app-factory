# Instalación

[← README](../../README.es.md) · [English](../en/installation.md)

## Requisitos

- `git`, Python 3.9 o superior y Bash. En Windows, Git Bash (viene con [Git for Windows](https://git-scm.com/download/win)).
- [Claude Code](https://docs.claude.com/es/docs/claude-code), o Claude en Xcode, o GitHub Copilot.
- Opcional: [Codex CLI](https://github.com/openai/codex) (reparte el trabajo con Claude, ver [configuración](configuracion.md)), [Semgrep](https://semgrep.dev/) (escaneos de seguridad) y un navegador basado en Chromium (capturas de la interfaz).

## Instalar

```bash
git clone https://github.com/Aitor-MaC/app-factory.git
cd app-factory
./install.sh --check    # qué falta; no cambia nada
./install.sh            # instala
```

| Opción | Instala en |
|---|---|
| *(ninguna)* | Claude Code (`~/.claude/skills`) y, en macOS, Claude en Xcode |
| `--claude-code` | Solo Claude Code |
| `--xcode` | Solo Claude en Xcode |
| `--agents` | `~/.agents/skills`, compartida por Xcode 27, Copilot y otros agentes |
| `--copilot` | `~/.copilot/skills` (Copilot CLI y agente en la nube). No hace falta para VS Code, que ya lee `~/.claude/skills` |
| `--visualstudio` | Visual Studio con Copilot (`~/.copilot/skills` y `~/.mcp.json`) |
| `--no-tools` | No instala las herramientas opcionales (ver abajo) |
| `--sin-portal` / `--portal` | Nunca / siempre conectar al portal opcional ([configuración](configuracion.md)) |
| `--forzar-mcp` | Sustituye un servidor MCP `rea` ya registrado con otra versión |

Para actualizar: `git pull && ./install.sh`.

## Skills de las que depende

app-factory dirige otras skills públicas. **No vienen incluidas**: instala cada una desde su origen. Cada skill es código e instrucciones que van a ejecutar tus agentes, así que **revísala antes de instalarla** (ver [Instalar skills de terceros con seguridad](#instalar-skills-de-terceros-con-seguridad)).

| Skill | Para qué | Origen | Ruta en el repo |
|---|---|---|---|
| `brainstorming`, `writing-plans`, `test-driven-development`, `receiving-code-review`, `systematic-debugging`, `verification-before-completion` | Entrevista, plan, TDD, gestión de revisiones, depuración, verificación | [obra/superpowers](https://github.com/obra/superpowers) | `skills/<nombre>` |
| `semgrep`, `differential-review`, `sharp-edges`, `supply-chain-risk-auditor`, `fp-check` | Revisión y escaneos de seguridad | [trailofbits/skills](https://github.com/trailofbits/skills) | `plugins/<plugin>/skills/<nombre>` |
| `taste-skill` | Lectura y dirección de diseño | [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | `skills/taste-skill` |
| `impeccable` | Auditoría de interfaz, prueba de "AI slop" | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | `.claude/skills/impeccable` |
| `hallmark` | Estructura de páginas, anti-slop | [Nutlope/hallmark](https://github.com/Nutlope/hallmark) | `skills/hallmark` |
| `emil-design-eng` | Movimiento y pulido | [emilkowalski/skills](https://github.com/emilkowalski/skills) | `skills/emil-design-eng` |
| `ui-ux-pro-max` | Estilos, paletas, pares tipográficos | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | `.claude/skills/ui-ux-pro-max` |
| `code-review-skill` | Guía de revisión de código | [awesome-skills/code-review-skill](https://github.com/awesome-skills/code-review-skill) | raíz del repo |
| `reverse-engineer-anything` | Analizar binarios y apps heredadas (opcional) | [morluto/rea](https://github.com/morluto/rea) | `.agents/skills/reverse-engineer-anything` |

La carpeta de cada skill (la que tiene su `SKILL.md`) va en `~/.claude/skills/<nombre>/`. Después, `install.sh` las copia a los demás destinos que elijas (Xcode, Copilot…).

Si guardas tus skills ya revisadas en un repositorio git, indícaselo al instalador y las copiará de ahí:

```bash
AF_SKILLS_REPO=https://git.example.com/yo/skills.git ./install.sh
```

El repositorio debe tener una carpeta por skill en la raíz (`<nombre>/SKILL.md`). Sin `AF_SKILLS_REPO`, el instalador usa las que ya tienes en `~/.claude/skills` y te dice cuáles faltan.

## Instalar skills de terceros con seguridad

1. Clona la skill en una carpeta temporal (mejor en un espejo que controles que directamente del original).
2. Escanéala con [SkillSpector](https://github.com/NVIDIA/skillspector): `skillspector scan <carpeta> --format json --output informe.json --no-llm`.
3. Lee tú su `SKILL.md` y sus scripts buscando lo que un escáner no ve: instrucciones ocultas, peticiones de enviar datos fuera, comandos que descargan y ejecutan cosas.
4. Instálala solo si está limpia, o si cada hallazgo grave es un falso positivo explicado.

Lo mismo se aplica cuando app-factory propone skills nuevas para un proyecto ([fases/skills-nuevas.md](../../fases/skills-nuevas.md)): las escanea y audita antes de usarlas y nunca instala nada que no hayas aprobado.

## Herramientas opcionales

Salvo que pases `--no-tools`, `install.sh` ejecuta `scripts/install-tools.sh`, que instala herramientas gratuitas con winget (Windows), Homebrew (macOS) o apt (Linux):

- **Node.js, uv y Semgrep.**
- **Los motores de [REA](https://github.com/morluto/rea)**, para hacer ingeniería inversa de apps heredadas: JDK 25, Ghidra 12.1.4 y jadx-headless-mcp 0.7.1. Ghidra y el JAR de jadx se descargan de sus releases oficiales y se comprueban con el SHA-256 fijado en `scripts/install-tools.sh`; si no coincide, no se instalan.
- **El servidor MCP `rea`**, fijado en `rea-agents@6.8.0`, registrado en Claude Code y VS Code/Copilot (y en Copilot CLI o Xcode si los elegiste).

Lo que ya está instalado se reutiliza. Si no necesitas REA, usa `--no-tools`.

## Xcode

- Xcode lee su propia carpeta de skills, no `~/.claude/skills`, así que el instalador copia ahí app-factory **y sus dependencias**. **Reinicia Xcode** después de instalar.
- En Xcode 27, si el asistente no muestra `app-factory`, ejecuta también `./install.sh --agents` y vuelve a reiniciar Xcode.
- Las skills oficiales de Apple se pueden exportar a Claude Code con `xcrun agent skills export ~/.claude/skills`.
- Detalles: [fases/xcode.md](../../fases/xcode.md).

## GitHub Copilot

- **VS Code** lee `~/.claude/skills`: basta con `./install.sh`. Escribe `/skills` en el chat para comprobarlo.
- **Visual Studio**: `./install.sh --visualstudio` y reinicia Visual Studio.
- **Copilot CLI / agente en la nube**: `./install.sh --copilot`.
- Diferencias de funcionamiento (sin SendMessage, sin medición de tokens): [fases/copilot.md](../../fases/copilot.md).

## Comprobar la instalación

```bash
./install.sh --check
python3 ~/.claude/skills/app-factory/scripts/af.py selftest
```

En Windows, usa `python` en lugar de `python3` si así está instalado Python.
