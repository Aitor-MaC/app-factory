# Configuración

[← README](../../README.es.md) · [English](../en/configuration.md)

app-factory funciona sin configurar nada. Todo lo de esta página es opcional.

## Variables de entorno

| Variable | Qué hace |
|---|---|
| `AF_SKILLS_REPO` | Repositorio git con tus skills de dependencia ya revisadas (una carpeta por skill). `install.sh` las copia de ahí. Ver [instalación](instalacion.md#skills-de-las-que-depende). |
| `AF_AUTO_INSTALL=1` | Permite que la skill instale las herramientas y skills gratuitas que falten sin preguntarte antes. Por defecto pregunta. |
| `AF_PORTAL_HOST`, `AF_PORTAL_USER`, `AF_PORTAL_URL`, `AF_PORTAL_DATA` | Portal compartido opcional (ver abajo). |
| `AF_PANEL_HOST`, `AF_PANEL_DATA`, `AF_PANEL_AUTH`, `AF_PANEL_PUBLIC` | Ejecutar el panel como servidor en la red (ver abajo). |

## Codex (segundo proveedor de modelos)

Si tienes la [CLI de Codex](https://github.com/openai/codex) instalada y con sesión iniciada (`codex login status`), app-factory reparte el trabajo con ella: **2 agentes de Claude por cada agente de Codex**, contando autor y revisor. Lo que escribe uno lo revisa el otro.

- Las tareas rutinarias rotan según su número módulo 3: una la escribe Codex y la revisa Claude, otra la escribe Claude y la revisa Codex, y la tercera la hace Claude entera.
- Las tareas de interfaz, las revisiones de seguridad y las tareas críticas con seguridad se quedan en Claude: necesitan capturas y las skills de seguridad de Claude.
- Los modelos de Codex por defecto están en `CODEX_MODELS`, en `scripts/af.py` (`developer` ≈ Sonnet, `reviewer` ≈ Opus). Cámbialos ahí si tu cuenta usa otros nombres.
- Codex se lanza desde la shell con el prompt **por stdin**. Si se le pasa como argumento, `codex exec` se queda esperando la entrada para siempre cuando se lanza en segundo plano.
- Si Codex no está o se queda sin cupo, ese trabajo pasa a Claude automáticamente.
- Para desactivarlo, añade al `docs/app-factory/modelos.md` del proyecto:
  ```
  - rol:developer -> sonnet
  - rol:code-reviewer -> opus
  ```

## Reglas de modelo por proyecto

`docs/app-factory/modelos.md`, en cada proyecto, manda sobre la tabla de modelos por defecto. Una regla por línea:

```
- área:ui -> opus          # todas las tareas de interfaz con Opus
- T12 -> codex             # una tarea concreta con Codex
- crítica -> opus          # todas las tareas críticas
- rol:code-reviewer -> opus
```

Modelos válidos: `opus`, `sonnet`, `haiku`, `fable`, `codex`, `codex-alto`. La puerta de arranque propone estas reglas a partir del brief; también puedes pedir cambios por el chat ("lo visual con Opus").

## Panel

```bash
python3 ~/.claude/skills/app-factory/scripts/af.py panel     # en Windows: python
```

Abre http://127.0.0.1:47321 (si el puerto está ocupado, usa el siguiente libre y te dice cuál). Es de solo lectura y, por defecto, solo se puede abrir desde tu equipo. Muestra todos los proyectos registrados, cada agente en su puesto, las fases, las tareas, las oleadas y la ruta crítica, y se actualiza cada 4 segundos.

Equivalentes en la línea de comandos: `af.py status` (todos los proyectos), `af.py estado <slug>` (fase siguiente y tareas listas), `af.py tokens [slug]` (consumo de tokens), `af.py vigilar` (solo los problemas).

### Panel como servidor en la red

Para servirlo a tu red local (por ejemplo desde un servidor pequeño en casa):

```bash
AF_PANEL_HOST=0.0.0.0 AF_PANEL_DATA=/var/lib/af-panel/data.json \
AF_PANEL_AUTH=/etc/af-panel/auth python3 scripts/af.py panel 8092
```

- `AF_PANEL_DATA`: el archivo que recibe el portal (ver abajo). El servidor muestra esos datos en vez de calcular los suyos.
- `AF_PANEL_AUTH`: archivo de contraseña con una línea `usuario:sal_hex:hash_hex` (PBKDF2-SHA256). Créalo con `python3 -c "import sys; sys.path.insert(0,'scripts'); import panel; print(panel.auth_line('admin', 'tu-contraseña'))"`.
- `AF_PANEL_PUBLIC=1`: sin contraseña. Solo en una red de confianza, detrás de un cortafuegos.
- El servidor se niega a escuchar en la red sin una de las dos.

## Portal opcional (varios equipos, un solo panel)

Si trabajas en varios ordenadores, cada uno puede publicar los datos de su panel por SSH en un servidor tuyo, que los junta. El servidor nunca se conecta a tus equipos.

1. En el servidor, ejecuta el panel en modo servidor (arriba) como un servicio sin privilegios.
2. En cada equipo, define las variables del portal y conecta:
   ```bash
   export AF_PORTAL_HOST=192.0.2.10          # dirección del servidor
   export AF_PORTAL_USER=yo                  # usuario SSH en el servidor
   export AF_PORTAL_URL=http://192.0.2.10:8092
   export AF_PORTAL_DATA=/var/lib/af-panel/data.json   # opcional; es el valor por defecto
   python3 ~/.claude/skills/app-factory/scripts/af.py conectar
   ```
   `conectar` crea una clave SSH propia (`~/.ssh/af_panel`), añade el alias `af-portal` a `~/.ssh/config`, pide **una vez** la contraseña del servidor para autorizar la clave, escribe `~/.claude/app-factory/panel-remoto.json` e instala los hooks.
3. A partir de ahí, los **hooks** de Claude Code envían los datos en cada herramienta, subagente o fin de turno (como mucho cada 10 s), sin gastar tokens. De respaldo, `af.py autoarranque` deja un publicador que arranca al iniciar sesión y envía cada 15 s.

Compruébalo con `af.py conectar --check` y `af.py hooks --check`. Sin las variables `AF_PORTAL_*` no se publica nada y nada falla.

## Memoria entre proyectos

Al cerrar un proyecto, app-factory actualiza `~/.claude/app-factory/`: las lecciones aprendidas (`lecciones.md`), las plantillas por stack (`plantillas.md`) y los presupuestos de tokens calibrados. Para compartirlos entre equipos, convierte esa carpeta en un repositorio git con un remoto privado; la skill hace commit y push ahí al final de cada proyecto. Sin remoto, se queda en local.

## Publicar los proyectos

En la puerta de arranque eliges qué hacer con cada proyecto terminado: subirlo a su remoto git (privado o público) o no. app-factory usa `git push` sin más, así que funciona con GitHub, GitLab, Gitea o cualquier otro servicio. Los destinos de despliegue (Vercel, Docker, un servidor por SSH, Hostinger, App Store…) se eligen en el mismo sitio.
