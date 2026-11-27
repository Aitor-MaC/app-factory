# Entorno Xcode

Estás en **Xcode** (26.3 o posterior, incluido Xcode 27) si la variable `CLAUDE_CONFIG_DIR` contiene `Xcode/CodingAssistant`, o si el usuario te dice que estás en Xcode. En ese caso:
- **Compilar, tests y previews**: usa las herramientas de Xcode que tengas disponibles (consúltalas con `/context`). Si no las tienes, usa `xcodebuild` con el esquema y el destino del proyecto. Para que un esquema cuente como en verde, deben pasar el build y los tests.
- **Subagentes**: si la herramienta Agent no está disponible, haz tú mismo los roles uno tras otro con su archivo de rol. Escribe cada revisión desde cero, sin mirar tu propio informe de desarrollo, y avisa al usuario de que la revisión pierde independencia.
- **Monitor, worktrees o SendMessage**: si no están, ejecuta las tareas en secuencia y lee el log al terminar cada agente.
- **Skills que falten**: si falta alguna de las que nombra esta skill, díselo al usuario. Se instalan con `install.sh --xcode` desde el repositorio de app-factory, y hay que reiniciar Xcode después. Mientras tanto, sigue sin ella.
- **Permisos de archivos**: Xcode 27 tiene una capa de seguridad opcional que limita los archivos a los que accede el agente. Si te bloquea al leer o escribir fuera del proyecto, el tablero y el análisis de tokens no funcionarán. Díselo al usuario y sigue: el `progress.log` está dentro del proyecto y funciona igual.
- **Skills de Apple** (Xcode 27 incluye 7, entre ellas una de SwiftUI): en proyectos de Apple, el developer y el code-reviewer las usan si están disponibles.
- **Producto iOS o macOS**: stack SwiftUI y concurrencia de Swift salvo que el brief diga otra cosa. Tests con Swift Testing o XCTest.

## Ver los agentes de Xcode en el portal (en el Mac, una sola vez)
El portal (opcional, ver docs/en/configuration.md) junta lo que publica cada equipo (`data-<equipo>.json`). En Mac, `af.py` lee también la carpeta de sesiones de Claude en Xcode (`~/Library/Developer/Xcode/CodingAssistant/*/projects`), así que basta con que el Mac publique:

1. Actualiza la skill: `git pull` en el repo y `bash install.sh --claude-code`.
2. Acceso al servidor del portal con una clave propia del Mac:
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/af_panel -N ""
   ssh-copy-id -i ~/.ssh/af_panel.pub <usuario>@<host-del-portal>
   printf 'Host af-portal\n  HostName <host-del-portal>\n  User <usuario>\n  IdentityFile ~/.ssh/af_panel\n  IdentitiesOnly yes\n' >> ~/.ssh/config
   ssh -o BatchMode=yes af-portal true && echo SSH_OK
   ```
3. Configuración del portal:
   ```bash
   mkdir -p ~/.claude/app-factory
   printf '{"host": "af-portal", "url": "http://<host-del-portal>:8092", "data": "/var/lib/af-panel/data.json"}\n' > ~/.claude/app-factory/panel-remoto.json
   ```
4. Avisos al instante con hooks: `python3 ~/.claude/skills/app-factory/scripts/af.py hooks`. Se instalan en la configuración de Claude Code **y en la de Claude dentro de Xcode**: cada herramienta, subagente o fin de turno envía los datos al servidor del portal (como mucho cada 10 s), sin gastar tokens. Compruébalo con `af.py hooks --check`.
5. Opcional, respaldo cada 15 s aunque no haya eventos (launchd): `python3 ~/.claude/skills/app-factory/scripts/af.py autoarranque`.

En unos segundos el portal muestra los proyectos del Mac. Si un equipo deja de enviar, el portal lo indica con su nombre.
