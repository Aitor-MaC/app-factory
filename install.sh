#!/usr/bin/env bash
# Instala app-factory y las skills que usa. Las dependencias se copian de AF_SKILLS_REPO (un repo git con tus
# skills ya revisadas) o, si no está definido, de las que ya tengas en ~/.claude/skills.
# Uso: ./install.sh [--claude-code] [--xcode] [--agents] [--copilot] [--visualstudio] [--check] [--no-tools]
#   --claude-code: ~/.claude/skills (Claude Code; VS Code Copilot también la lee)
#   --xcode:       carpeta de skills de Claude en Xcode
#   --agents:      ~/.agents/skills, compartida por Xcode 27, Copilot y otros agentes
#   --copilot:     ~/.copilot/skills (Copilot CLI y agente en la nube; VS Code Copilot también la lee)
#   --visualstudio: Visual Studio (IDE de Windows) con Copilot: skills en ~/.copilot/skills y MCP en ~/.mcp.json
#   --check:       solo dice qué falta (skills, herramientas y servidor MCP de REA), sin cambiar nada
#   --forzar-mcp:  reemplaza un servidor "rea" ya registrado con otra versión o rutas (por defecto se respeta)
#   --no-tools:    no instalar las herramientas gratuitas (Node, uv, Semgrep, JDK 25, Ghidra, jadx-headless-mcp)
#   --portal:      conectar este equipo al portal opcional (AF_PORTAL_*) sin preguntar
#   --sin-portal:  no preguntar por el portal (por defecto se pregunta si el equipo aún no está conectado)
#   sin destinos:  Claude Code siempre (VS Code Copilot también la usa) y Xcode si es macOS.
#                  --copilot va aparte: en VS Code duplicaría las skills que ya lee de ~/.claude/skills.
# Revisa (y escanea, p. ej. con SkillSpector) toda skill de terceros antes de instalarla.
set -euo pipefail

SRC=$(cd "$(dirname "$0")" && pwd -P)
SKILLS_REPO=${AF_SKILLS_REPO:-}
CC="$HOME/.claude/skills"
XC="$HOME/Library/Developer/Xcode/CodingAssistant/ClaudeAgentConfig/skills"
AG="$HOME/.agents/skills"
CP="$HOME/.copilot/skills"
XC_PLUGINS="$HOME/Library/Developer/Xcode/CodingAssistant/AgentPlugins"
PYTHON=python3; python3 -c 1 2>/dev/null || PYTHON=python  # macOS no trae "python"; en Windows puede ser al revés
DEPS="brainstorming writing-plans taste-skill emil-design-eng impeccable ui-ux-pro-max hallmark
code-review-skill sharp-edges semgrep differential-review supply-chain-risk-auditor fp-check
test-driven-development receiving-code-review systematic-debugging verification-before-completion
reverse-engineer-anything"

targets=() check=0 tools=1 vs=0 force_mcp=0 portal=ask
for arg in "$@"; do
  case $arg in
    --claude-code) targets+=("$CC") ;;
    --xcode) targets+=("$XC") ;;
    --agents) targets+=("$AG") ;;
    --copilot) targets+=("$CP") ;;
    --visualstudio) targets+=("$CP"); vs=1 ;;
    --check) check=1 ;;
    --no-tools) tools=0 ;;
    --forzar-mcp) force_mcp=1 ;;
    --portal) portal=yes ;;
    --sin-portal) portal=no ;;
    *) echo "Opción desconocida: $arg" >&2; exit 2 ;;
  esac
done
if [ ${#targets[@]} -eq 0 ]; then
  targets=("$CC")
  [ "$(uname)" = Darwin ] && targets+=("$XC")
fi

mcp_flags=""  # el servidor MCP de REA se configura en cada entorno elegido
for dest in "${targets[@]}"; do
  [ "$dest" = "$CP" ] && mcp_flags="$mcp_flags --copilot"
  [ "$dest" = "$XC" ] && mcp_flags="$mcp_flags --xcode"
done
[ $vs = 1 ] && mcp_flags="$mcp_flags --visualstudio"
[ $force_mcp = 1 ] && mcp_flags="$mcp_flags --forzar"

in_xcode_plugin() {  # la skill ya la trae un plugin de Xcode (AgentPlugins): copiarla la duplicaría
  [ -d "$XC_PLUGINS" ] && [ -n "$(find "$XC_PLUGINS" -maxdepth 4 -path "*/$1/SKILL.md" -print -quit 2>/dev/null)" ]
}

if [ $check = 1 ]; then
  status=0
  for dest in "${targets[@]}"; do
    missing=()
    for s in app-factory $DEPS; do
      [ -f "$dest/$s/SKILL.md" ] || { [ "$dest" = "$XC" ] && in_xcode_plugin "$s"; } || missing+=("$s")
    done
    if [ ${#missing[@]} -gt 0 ]; then echo "FALTAN en $dest: ${missing[*]}"; status=1; else echo "OK $dest"; fi
  done
  [ $tools = 1 ] && { bash "$SRC/scripts/install-tools.sh" --check || status=1; }
  "$PYTHON" -I "$SRC/scripts/af.py" mcp --check $mcp_flags || status=1
  [ $portal != no ] && { "$PYTHON" -I "$SRC/scripts/af.py" conectar --check || status=1; }
  exit $status
fi

copy_skill() {  # copy_skill <origen> <destino>
  local from=$1 to=$2
  # si se ejecuta desde la copia instalada, borrar el destino borraría el origen
  [ -d "$to" ] && [ "$(cd "$to" && pwd -P)" = "$(cd "$from" && pwd -P)" ] && return 0
  rm -rf "$to"
  cp -R "$from" "$to"
  rm -rf "$to/.git"
}

# Fuente de las dependencias: AF_SKILLS_REPO si está definido; si no (o no se llega), ~/.claude/skills.
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
if [ -n "$SKILLS_REPO" ] && GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never git clone -q --depth 1 "$SKILLS_REPO" "$WORK/skills" 2>/dev/null; then
  FROM="$WORK/skills"; echo "Dependencias desde: $SKILLS_REPO"
else
  [ -n "$SKILLS_REPO" ] && echo "AVISO: no se pudo clonar $SKILLS_REPO"
  FROM="$CC"; echo "Dependencias desde la copia local de $CC"
fi

for dest in "${targets[@]}"; do
  mkdir -p "$dest"
  copy_skill "$SRC" "$dest/app-factory"
  echo "app-factory -> $dest"
  missing=()
  for dep in $DEPS; do
    if [ ! -f "$FROM/$dep/SKILL.md" ]; then
      [ -f "$dest/$dep/SKILL.md" ] || { [ "$dest" = "$XC" ] && in_xcode_plugin "$dep"; } || missing+=("$dep")
    elif [ "$dest" = "$CC" ] && [ -d "$dest/$dep" ]; then
      :  # en Claude Code no se pisan las que ya están
    elif [ "$dest" = "$XC" ] && in_xcode_plugin "$dep"; then
      :  # ya la trae un plugin de Xcode
    else
      copy_skill "$FROM/$dep" "$dest/$dep"
    fi
  done
  if [ ${#missing[@]} -gt 0 ]; then
    echo "  Faltan en $dest: ${missing[*]}"
    echo "  Instálalas desde su origen (tabla en docs/en/installation.md), revisándolas antes, y repite."
  fi
done

# herramientas gratuitas (siempre, salvo --no-tools) y servidor MCP de REA con versión fijada
[ $tools = 1 ] && bash "$SRC/scripts/install-tools.sh"
"$PYTHON" -I "$SRC/scripts/af.py" mcp $mcp_flags

# portal de agentes: los hooks deben apuntar a la copia instalada, no al repo
AF="$SRC/scripts/af.py"
case " ${targets[*]} " in *" $CC "*) AF="$CC/app-factory/scripts/af.py" ;; esac
if [ $portal = ask ] && [ -z "${AF_PORTAL_HOST:-}" ]; then
  portal=no  # portal no configurado: es opcional
elif [ $portal = ask ] && [ ! -f "$HOME/.claude/app-factory/panel-remoto.json" ]; then
  if [ -t 0 ]; then
    read -r -p "¿Conectar este equipo al portal de agentes ($AF_PORTAL_HOST)? [S/n] " answer
    case ${answer:-s} in [sS]*) portal=yes ;; *) portal=no ;; esac
  else
    portal=yes  # actualización lanzada por Claude: prepara todo y, si falta la contraseña, dice qué hacer
  fi
fi
if [ $portal = yes ]; then
  "$PYTHON" -I "$AF" conectar || echo "  El portal no quedó conectado; repite con: $PYTHON -I \"$AF\" conectar"
elif [ -f "$HOME/.claude/app-factory/panel-remoto.json" ] && [ $portal = ask ]; then
  "$PYTHON" -I "$AF" hooks  # ya conectado: que los hooks apunten a esta instalación
fi

case " ${targets[*]} " in
  *" $XC "*|*" $AG "*) echo "Reinicia Xcode para que cargue las skills." ;;
esac
case " ${targets[*]} " in
  *" $CP "*) echo "En Copilot, escribe /skills en el chat para comprobar que aparece app-factory." ;;
esac
