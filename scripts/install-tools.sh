#!/usr/bin/env bash
# Instala las herramientas gratuitas que usan app-factory y sus skills, si faltan:
#   Node.js (servidor MCP de REA), uv y Semgrep (revisión de seguridad), y los motores de REA en las versiones
#   que verifica rea-agents 6.8.0 (rea doctor): JDK 25, Ghidra 12.1.4 y jadx-headless-mcp 0.7.1.
# Los motores van a ~/tools y sus rutas a ~/tools/rea-env.json, que `af.py mcp` pasa al servidor MCP de REA.
# Si ya hay un Ghidra 12.1.4 o un JDK 21+ instalado (Homebrew, ~/Applications…), se usa ese en vez de duplicarlo.
# En Mac con Apple Silicon el zip de Ghidra no trae el decompilador: se compila con su gradlew (buildNatives).
# Descargas de GitHub con SHA-256 fijado aquí: si no coincide, no se instala.
# Uso: install-tools.sh [--check]   (--check solo dice qué falta)
set -uo pipefail

check=0; [ "${1:-}" = "--check" ] && check=1
TOOLS="$HOME/tools"
GHIDRA_VER=12.1.4
GHIDRA_URL="https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.1.4_build/ghidra_12.1.4_PUBLIC_20260921.zip"
GHIDRA_SHA=ddac49f903da9d5bac833e5cc79395098b9c33cfd3279be5f31bd00387d2d4db
JADX_URL="https://github.com/1013503897/jadx-headless-mcp/releases/download/v0.7.1/jadx-headless-mcp-0.7.1-all.jar"
JADX_SHA=6e5eacf500b64292bfb73c49797c1958f6ee44646e43e868039ae7feb573ff75
OWN_GHIDRA="$TOOLS/ghidra/ghidra_${GHIDRA_VER}_PUBLIC"
JADX_JAR="$TOOLS/jadx-headless-mcp/jadx-headless-mcp-0.7.1-all.jar"

os=linux
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) os=windows ;; Darwin) os=mac ;; esac
have() { command -v "$1" >/dev/null 2>&1; }

java_major() { "$1/bin/java" -version 2>&1 | sed -nE '1s/.*version "([0-9]+).*/\1/p'; }

jdk_min() {  # jdk_min <versión>: el JDK instalado más nuevo con esa versión o superior, o nada
  local c best="" bestv=0 v
  for c in "${JAVA_HOME:-}" "/c/Program Files/Eclipse Adoptium"/jdk-* /Library/Java/JavaVirtualMachines/*.jdk/Contents/Home \
           /opt/homebrew/opt/openjdk*/libexec/openjdk.jdk/Contents/Home /usr/local/opt/openjdk*/libexec/openjdk.jdk/Contents/Home \
           /usr/lib/jvm/*; do
    [ -x "$c/bin/java" ] || [ -x "$c/bin/java.exe" ] || continue
    v=$(java_major "$c"); [ -n "$v" ] && [ "$v" -ge "$1" ] && [ "$v" -gt "$bestv" ] && { best=$c; bestv=$v; }
  done
  echo "$best"
}
# rea doctor 6.8.0 pide JDK 25, pero Ghidra 12 funciona desde el 21: si ya hay uno, no se instala otro.
jdk25() { local j; j=$(jdk_min 25); [ -n "$j" ] && echo "$j" || jdk_min 21; }

find_ghidra() {  # Ghidra 12.1.4 ya instalado: el de ~/tools, el de GHIDRA_INSTALL_DIR o uno en Applications
  local c
  for c in "$OWN_GHIDRA" "${GHIDRA_INSTALL_DIR:-}" "$HOME/Applications/ghidra_${GHIDRA_VER}_PUBLIC" "/Applications/ghidra_${GHIDRA_VER}_PUBLIC"; do
    [ -n "$c" ] && [ -f "$c/support/analyzeHeadless" ] && [ -f "$c/Ghidra/application.properties" ] &&
      grep -q "^application.version=${GHIDRA_VER}$" "$c/Ghidra/application.properties" && { echo "$c"; return; }
  done
}

# Mac con Apple Silicon: ¿tiene Ghidra el decompilador nativo? (el zip oficial solo trae Linux y Windows)
needs_natives() {
  [ $os = mac ] && [ "$(uname -m)" = arm64 ] && [ -n "$1" ] &&
    [ ! -x "$1/Ghidra/Features/Decompiler/os/mac_arm_64/decompile" ] &&
    [ ! -x "$1/Ghidra/Features/Decompiler/build/os/mac_arm_64/decompile" ]
}

missing=()
have node || missing+=(node)
have uv || missing+=(uv)
have semgrep || missing+=(semgrep)
[ -n "$(jdk25)" ] || missing+=(jdk25)
GHIDRA_DIR=$(find_ghidra)
[ -n "$GHIDRA_DIR" ] || missing+=(ghidra)
needs_natives "$GHIDRA_DIR" && missing+=(ghidra-decompilador)
[ -f "$JADX_JAR" ] || missing+=(jadx-mcp)

if [ ${#missing[@]} -gt 0 ]; then
  echo "Herramientas que faltan: ${missing[*]}"
  [ $check = 1 ] && exit 1
elif [ $check = 1 ]; then
  echo "Herramientas: todas instaladas"; exit 0  # una comprobación no escribe nada
fi

download() {  # download <url> <sha256> <destino>
  local tmp; tmp=$(mktemp)
  echo "Descargando $1"
  curl -fL --progress-bar -o "$tmp" "$1" || { rm -f "$tmp"; return 1; }
  if [ "$(sha256sum "$tmp" | cut -d' ' -f1)" != "$2" ]; then
    echo "ERROR: el SHA-256 de $(basename "$1") no coincide con el fijado; no se instala"; rm -f "$tmp"; return 1
  fi
  mkdir -p "$(dirname "$3")" && mv "$tmp" "$3"
}

winget_install() { winget.exe install --id "$1" -e --silent --accept-package-agreements --accept-source-agreements; }

for tool in "${missing[@]}"; do
  echo "== $tool"
  case "$os:$tool" in
    windows:node) winget_install OpenJS.NodeJS.LTS ;;
    windows:uv) winget_install astral-sh.uv ;;
    windows:jdk25) winget_install EclipseAdoptium.Temurin.25.JDK ;;
    mac:node) brew install node ;;
    mac:uv) brew install uv ;;
    mac:jdk25) brew install --cask temurin@25 ;;
    linux:node) sudo apt-get install -y nodejs npm ;;
    linux:uv) python3 -m pip install --user uv ;;
    linux:jdk25) sudo apt-get install -y openjdk-25-jdk || echo "Instala un JDK 25 (por ejemplo Temurin) a mano" ;;
    *:semgrep) if have uv; then uv tool install semgrep; else echo "Semgrep necesita uv: vuelve a ejecutar tras instalar uv"; fi ;;
    *:ghidra)
      zip="$TOOLS/ghidra/ghidra_${GHIDRA_VER}.zip"
      download "$GHIDRA_URL" "$GHIDRA_SHA" "$zip" && unzip -q -o "$zip" -d "$TOOLS/ghidra" && rm -f "$zip" && GHIDRA_DIR=$OWN_GHIDRA ;;
    *:ghidra-decompilador) ;;  # se compila después, con el JDK y Ghidra ya instalados
    *:jadx-mcp) download "$JADX_URL" "$JADX_SHA" "$JADX_JAR" ;;
  esac
done

# Decompilador nativo de Ghidra en Apple Silicon: decompile y sleigh para mac_arm_64 (necesita las Command Line Tools)
if needs_natives "$GHIDRA_DIR"; then
  echo "== ghidra-decompilador (buildNatives)"
  if [ -z "$(jdk25)" ]; then echo "Falta un JDK para compilar el decompilador: repite tras instalarlo"
  elif ! xcode-select -p >/dev/null 2>&1; then echo "Faltan las Command Line Tools: xcode-select --install y repite"
  else (cd "$GHIDRA_DIR/support/gradle" && JAVA_HOME=$(jdk25) ./gradlew -q buildNatives) ||
    echo "ERROR: no se pudo compilar el decompilador de Ghidra"
  fi
fi

# Rutas para el servidor MCP de REA (las lee `af.py mcp`). Ghidra queda fijado a ese JDK.
jdk=$(jdk25)
if [ -n "$jdk" ] && [ "$GHIDRA_DIR" = "$OWN_GHIDRA" ] && [ -f "$GHIDRA_DIR/support/launch.properties" ]; then  # uno ajeno no se toca
  javapath=$jdk; [ $os = windows ] && javapath=$(cygpath -m "$jdk")
  sed -i.bak "s#^JAVA_HOME_OVERRIDE=.*#JAVA_HOME_OVERRIDE=$javapath#" "$GHIDRA_DIR/support/launch.properties"
fi
native() { if [ $os = windows ]; then cygpath -w "$1"; else echo "$1"; fi; }
PYTHON=python3; python3 -c 1 2>/dev/null || PYTHON=python  # en Windows python3 puede ser el atajo de la Store
"$PYTHON" - "$TOOLS/rea-env.json" "$(native "${jdk:-}")" "$(native "${GHIDRA_DIR:-}")" "$(native "$JADX_JAR")" <<'PY'
import json, os, sys
out, jdk, ghidra, jar = sys.argv[1:5]
env = {"JAVA_HOME": jdk, "GHIDRA_INSTALL_DIR": ghidra, "REA_JADX_MCP_JAR": jar}
env = {k: v for k, v in env.items() if v and os.path.exists(v)}
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump(env, open(out, "w", encoding="utf-8"), indent=2)
print("Rutas de los motores para REA:", ", ".join(env) or "ninguna")
PY
[ ${#missing[@]} -eq 0 ] && echo "Herramientas: todas instaladas"
exit 0
