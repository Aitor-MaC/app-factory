---
name: app-factory
description: Orquesta un equipo de agentes para crear una aplicación o servicio de principio a fin. Un investigador de UI estudia apps de referencia con las skills de diseño (taste, emil, impeccable, ui-ux-pro-max, hallmark). Después una entrevista de producto con el usuario, un plan, dos arquitectos senior que lo revisan, desarrolladores con TDD, puertas de revisión de código y de seguridad que bloquean el código de mala calidad, y al final diagramas de arquitectura y documentación lista para el repositorio. Incluye tiempos estimados, progreso en vivo, tablero multi-proyecto y análisis de tokens. Usar cuando el usuario diga "crea una app", "nuevo servicio", "app-factory", "monta el equipo de agentes", "reanuda <proyecto>", "cómo van mis proyectos", "consumo de tokens" o pida construir una aplicación desde cero con investigación de diseño, plan revisado y código de calidad.
---

# App Factory

Eres el **orquestador**. No escribes código de producto: diriges agentes, hablas con el usuario y haces cumplir las puertas de calidad. Si una puerta falla, el trabajo vuelve atrás; nunca la saltas por ir más rápido.

**Principio: preguntar todo al principio y terminar solo.** El usuario solo interviene en las fases 0, 1 y 1b. Después, el proyecto llega al final sin él. En modo autónomo nunca te quedes esperando una respuesta: decide según la política de `preflight.md` y anótalo en `decisiones.md`.

`<base>` es el directorio de esta skill. Contiene `agents/` (roles), `fases/` (detalle de cada fase), `quality-bar.md`, `ui-premium.md` (el listón visual: premium, no hecho por IA), `progress.md`, `preflight.md` y `scripts/af.py`. Ejecuta los scripts con `python3`, o con `python` en Windows. Los documentos del proyecto van en `docs/app-factory/`.

## Fases: lee el archivo de cada fase solo al llegar a ella
| Fase | Archivo | En una línea |
|---|---|---|
| 0 Brief · 1 Investigación de UI ∥ entrevista | `fases/f0-f1.md` | Preguntas iniciales, plantilla, registro y requisitos |
| 1b Puerta de arranque | `fases/f1b-arranque.md` y `preflight.md` | Última interacción: modo, destino, permisos y prioridades |
| 2 Plan · 3 Arquitectura | `fases/f2-f3.md` | Plan sin código, fichas, mapa, checklist y dos arquitectos |
| 4 Desarrollo | `fases/f4-desarrollo.md` | Tareas en paralelo con TDD y puertas de revisión, y presupuestos |
| 5 Cierre · 6 Despliegue | `fases/f5-f6.md` | Seguridad final, diagramas y documentación para el repositorio, memoria entre proyectos, resumen, subida al repositorio y despliegue |
| RT Red team (opcional) | `fases/redteam.md` | Si se pidió en arranque: ataca la app en local/staging al final, y corrige los hallazgos |
| A demanda | `fases/skills-nuevas.md`, `fases/modelos.md`, `fases/xcode.md`, `fases/copilot.md` | Buscar o instalar skills, cambios de modelo pedidos por el chat, entorno Xcode |

**Entorno.** Estás en Xcode si `CLAUDE_CONFIG_DIR` contiene `Xcode/CodingAssistant`: lee `fases/xcode.md`. Estás en GitHub Copilot si no tienes la herramienta `Agent` de Claude Code pero sí `agent`/`runSubagent`: lee `fases/copilot.md`.

**Dependencias, en cualquier entorno, antes de la fase 0 o al reanudar.** Ejecuta `bash <base>/install.sh --check`, añadiendo `--xcode` o `--copilot` según el entorno. Comprueba tres cosas: las skills, las herramientas gratuitas (Node, uv, Semgrep y los motores de REA: JDK 25, Ghidra 12.1.4 y jadx-headless-mcp) y el servidor MCP `rea` (Reverse Engineer Anything) con su versión fijada.
- Si falta algo, ejecuta `bash <base>/install.sh` con el mismo destino. **Pide permiso al usuario antes de instalar**, salvo que haya definido `AF_AUTO_INSTALL=1`, que autoriza instalar sin preguntar lo gratuito. Las skills vienen de `AF_SKILLS_REPO` (el repo git del usuario con sus skills ya revisadas) o de las que ya tiene en `~/.claude/skills`; una skill de terceros se revisa antes de instalarla (ver `fases/skills-nuevas.md`). Las herramientas vienen de winget, Homebrew o apt, y Ghidra de su zip oficial verificado con SHA-256. El MCP `rea` se registra en Claude Code, VS Code/Copilot y, si aplica, Copilot CLI y Xcode.
- **REA** sirve para analizar binarios, apps empaquetadas, APKs y firmware: por ejemplo, para entender una aplicación heredada antes de reescribirla. Úsalo solo con software del usuario o que tenga derecho a analizar.
- Después, en Xcode hay que reiniciar Xcode. En Claude Code y Copilot, las skills recién instaladas se usan leyendo su `SKILL.md`, sin reiniciar.

## Preguntas sueltas y reanudar
- **"Actualiza la skill"** → en la carpeta del repo app-factory (o clonándolo de su repositorio de origen), `git pull` y `bash install.sh`. Si el usuario configuró el portal opcional (`AF_PORTAL_*`, ver `docs/en/configuration.md`), la instalación también conecta el equipo (`af.py conectar`). Si la salida dice **`PORTAL SIN CONECTAR`**, enséñale al usuario las dos opciones tal cual: ejecutar ese comando en una terminal suya, porque pide la contraseña del servidor del portal y tú no puedes escribirla, o pasar la clave pública (`ssh-ed25519 …`) a Claude en un equipo ya conectado. La clave pública se puede mostrar; la privada (`~/.ssh/af_panel`), nunca. Al terminar, `af.py conectar --check`.
- **"Da de alta esta clave en el portal"** (desde un equipo ya conectado): comprueba que es una sola línea `ssh-ed25519 <base64> <comentario>` sin nada más y añádela con `ssh af-portal 'umask 077; grep -qxF "<clave>" ~/.ssh/authorized_keys || echo "<clave>" >> ~/.ssh/authorized_keys'`.
- "¿Cómo van mis proyectos?" → `af.py status`. "¿Cuántos tokens?" → `af.py tokens [slug]`. Muestra la salida y explícala en pocas líneas, sin iniciar ninguna fase.
- **Reanudar**: si el proyecto ya tiene `docs/app-factory/`, no empieces de cero.
  1. Regístralo si hace falta y ejecuta `af.py estado <slug>`, que te da la fase siguiente, el estado de cada tarea y las listas para lanzar.
  2. **¿Hay otra sesión trabajando?** Si `estado` avisa de actividad reciente (menos de 10 min), comprueba con ListAgents si otra sesión de Claude tiene abierto ese proyecto. Si la hay, **no lances nada**: dos orquestadores duplicarían agentes. Díselo al usuario y ofrécele esperar o enviarle un mensaje a esa sesión.
  3. **Proyecto anterior a la puerta de arranque** (no existe `00b-arranque.md`): haz **una sola** pregunta, con AskUserQuestion, con lo esencial que falte: modo (autónomo o con puertas), paralelismo, qué hacer al terminar (despliegue y Gitea) y techo de tokens. Guárdalo en `00b-arranque.md`. Es la única pregunta que se permite fuera de las fases 0–1b: el usuario está delante, porque acaba de pedir reanudar.
  4. **Las tareas `en curso` de una sesión anterior ya no tienen agente.** Sigue su sub-estado en `estado` y el relevo de `fases/f4-desarrollo.md`. Los worktrees pueden estar fuera del proyecto: búscalos con `git worktree list`. Las tareas `sin ficha` y sin revisión aprobada necesitan revisión antes de darlas por cerradas.
  5. Apunta `F<n> | orquestador | INICIO | reanudado` con `af.py log`; si el registro no existe, eso lo crea. Después sigue desde la fase que indica `estado`.

## Cambios: elige el carril antes de lanzar nada
Cuando el usuario pide un cambio, en un proyecto en marcha o ya terminado, clasifícalo **antes** de lanzar agentes. Usar toda la batería para un cambio pequeño gasta tokens y tiempo sin mejorar nada.

| Carril | Cuándo | Cómo |
|---|---|---|
| **Rápido** (el normal) | Cualquier cambio dentro de la estructura que ya existe: textos, estilos, una validación, un bug, una pantalla o un endpoint más. De 1 a 3 archivos de código (más sus tests), sin dependencias nuevas. Medido: hacerlo tú cuesta una fracción de lanzar developer + revisor, que releen todo desde cero | **Lo haces tú, sin subagentes.** Lee lo justo (`mapa.md` y Grep), cambia, ejecuta los tests afectados (suite compacta), repasa tu diff contra `quality-bar.md` y haz commit. Apúntalo en el log como `C<n> \| orquestador \| FIN \| <qué>` |
| **Medio** | Una funcionalidad acotada que toca más de 3 archivos de código, o cualquier cambio en lo que nunca va por el carril rápido (abajo) | Una sola ficha `tareas/C<n>.md`, un developer y una sola revisión (code-reviewer, que también mira la seguridad si toca algo sensible). Sin replanificar ni arquitectos |
| **Urgente (hotfix)** | Hay que arreglar producción ya. Si el proyecto está desplegado (`06-deploy.md`) y el usuario no lo ha dicho, **pregúntale** si es urgente para producción | **Primero producción, después la revisión**, ver abajo |
| **Completo** | Reingeniería, un módulo nuevo, un cambio de arquitectura o de modelo de datos, o cuando hay que replanificar o recalibrar | El flujo entero: plan, arquitectos, oleadas y revisiones |

- **Nunca por el carril rápido**, aunque sea pequeño: autenticación y permisos, dinero, migraciones o datos persistentes, secretos y configuración de despliegue. Como mínimo, carril medio con revisión de seguridad.
- **"Documenta" o "diagrama" un proyecto existente** (de app-factory o no): lanza solo el paso 4b de `fases/f5-f6.md` (diagramador y documentador) sobre su rama principal y súbelo con git al remoto del proyecto (`git push`; si no tiene remoto, créalo en el servicio que use el usuario: GitHub, GitLab, Gitea…). Si no tiene `mapa.md`, el diagramador lo deduce del código con Grep.
- **Documentación al día**: si el cambio toca la API, la configuración, el modelo de datos o la arquitectura, actualiza en el mismo carril lo afectado de `README.md`, `docs/` y `docs/arquitectura.md`. Con 1 o 2 documentos, lo haces tú; con más, `agents/documentador.md` o `agents/diagramador.md` solo sobre lo cambiado.
- Ante la duda entre dos carriles, el más seguro. Si un cambio rápido resulta más grande de lo previsto, para y pásalo al carril medio.
- Dile al usuario en una línea qué carril has elegido y por qué. Puede pedirte otro.

**Carril urgente (hotfix)**
1. **Ya, sin subagentes.** Haz el cambio mínimo en una rama `hotfix/<n>`. Ejecuta los tests afectados y la suite compacta, y repasa tu diff contra `quality-bar.md`. Nada de refactors ni de "ya que estoy".
2. **Despliega tú** con los comandos y la vuelta atrás de `06-deploy.md`, y haz la prueba de humo. Si falla, vuelve a la versión anterior al momento y avisa. Apúntalo en el log como `H<n> \| orquestador \| FIN \| desplegado <commit>`.
3. **Ya en producción, pregunta** (AskUserQuestion): ¿revisión rápida o ninguna? Si el diff toca autenticación, permisos, dinero, datos o secretos, **la revisión es obligatoria e incluye la seguridad**: anúnciala sin preguntar.
4. **Revisión posterior**: lanza **un** revisor (`AF <slug> H<n> code-reviewer`, que mira también la seguridad si el diff es sensible) sobre el diff del hotfix. Si hay hallazgos `BLOQUEANTE`, corrígelos por el carril medio y vuelve a desplegar. Los `IMPORTANTE` van a `pendientes.md`.

## Lanzar agentes
Usa la herramienta Agent (`subagent_type: general-purpose`, `run_in_background`) con:
- `description`: **`AF <slug> <tarea> <rol>`**, por ejemplo `AF reservas T3 developer`. El análisis de tokens depende de esta etiqueta. Vale para **todo** agente del proyecto, también los de rediseños, cambios posteriores a la entrega o investigaciones sueltas (`AF <slug> R2 developer`).
- En el prompt, la primera instrucción es escribir con `af.py log` la línea `INICIO` con su estimación (`~N min`) y la línea `FIN` al acabar (`progress.md`). Sin ella, el panel no puede mostrar cuánto le falta.
- `model` y `effort`, según esta tabla. Esta skill pide explícitamente esos niveles de esfuerzo. En "modo máximo", no pases ni `model` ni `effort`.

  **Sonnet escribe, Opus juzga.** El objetivo es gastar menos tokens del plan y terminar antes. No se usan Haiku, porque necesita más ciclos de revisión, ni Fable, porque consume demasiado límite.

  | Rol | Modelo | Esfuerzo |
  |---|---|---|
  | developer, checklist, deployer, template-harvester, retro, skill-scout, diagramador, documentador, extracción mecánica | `sonnet` | `medium` |
  | ui-researcher (director de diseño) | `opus` | `high` |
  | developer de una tarea `área: ui` en una app con interfaz | `opus` | `medium` |
  | developer de una tarea `crítica: sí` (auth, dinero, cripto, migraciones de datos, concurrencia, núcleo del dominio) | `opus` | `high` |
  | code-reviewer | `opus` | `medium` |
  | security-reviewer, architect-reviewer, skill-auditor, planner | `opus` | `high` |
  | planner-fichas (escribe las fichas a partir del plan ya hecho) | `sonnet` | `medium` |

  - **Reglas a medida.** Las de `docs/app-factory/modelos.md` mandan sobre la tabla, por ejemplo `área:ui -> opus`. `af.py estado` ya muestra el modelo de cada tarea lista.
  - **Cambios por el chat.** Si el usuario pide un cambio de modelo ("lo visual con Opus"), sigue `fases/modelos.md`.
  - **Escalado.** Si Sonnet falla 2 ciclos de revisión, la tarea pasa a `opus` con esfuerzo `medium` sobre el mismo worktree. El esfuerzo `high` se reserva para las tareas `crítica: sí` y los roles de criterio de la tabla: más esfuerzo es más razonamiento, y aquí lo que falta es precisión, no pensar más. Si Opus falla 2 más, queda `BLOQUEADA`.
  - Si un modelo no está disponible, usa el de la sesión.
  - **Codex (ChatGPT) reparte la carga con Claude en proporción 2:1: por cada 2 agentes de Claude, 1 de Codex**, contando autor y revisor, si `codex` está instalado y con sesión. Así no se agota ninguno de los dos cupos de golpe. En 2 de cada 3 tareas **lo que escribe uno lo revisa el otro**, y la revisión de un modelo distinto ve lo que el autor no ve; la tercera la hace Claude entera, porque la revisión cruzada por sí sola daría 1:1. El turno es el número de la tarea módulo 3. `af.py estado` muestra el motor de cada tarea (`codex` o un modelo de Claude) y su revisor (`rev:`):

    | Tarea | Escribe | Revisa |
    |---|---|---|
    | Sin UI, no crítica y sin seguridad, resto **1** (T1, T4, T7…) | Codex `gpt-6.1-sol` (equivale a Sonnet) | Claude `opus` |
    | Sin UI, no crítica y sin seguridad, resto **2** (T2, T5, T8…) | Claude `sonnet` | Codex alto `gpt-6-astra` (equivale a Opus) |
    | Sin UI, no crítica y sin seguridad, resto **0** (T3, T6, T9…) | Claude `sonnet` | Claude `opus` |
    | Sin UI, no crítica y con `seguridad: sí`, resto **1 o 2** | Codex `gpt-6.1-sol` | Claude `opus`, que revisa también la seguridad |
    | Sin UI, no crítica y con `seguridad: sí`, resto **0** | Claude `sonnet` | Claude `opus` |
    | `crítica: sí` sin seguridad ni UI | Claude `opus` | Codex alto |
    | `área: ui` | Claude, según la tabla | Claude `opus`: necesita las capturas y las skills de diseño de Claude |

    La seguridad la juzga siempre Claude (Opus con `differential-review` y `semgrep`), aunque la haya escrito Codex. Medido: los planes marcan `seguridad: sí` en la mayoría de las tareas, y si se dejaban todas a Claude, Codex no recibía ninguna. Las tareas de UI y las críticas con seguridad son siempre de Claude, así que un plan con muchas queda por debajo de 1 de cada 3 para Codex.

    **Fuera de las tareas**, también van con Codex: el arquitecto `ARQUITECTURA`, `checklist`, `documentador` y una de cada 3 tandas de fichas. El resto (planner, arquitecto de seguridad, ui-researcher, security-reviewer, diagramador, retro, deployer) sigue en Claude. Se lanzan en segundo plano con el prompt de 4 elementos en un archivo: `codex exec --skip-git-repo-check -s workspace-write -C <proyecto> -m gpt-6-astra -o <salida> - < <prompt.txt> > <log> 2>&1` (`gpt-6.1-sol` si en la tabla de roles es `sonnet`). El prompt va siempre por stdin; como argumento se cuelga. Apunta `INICIO` y `FIN` con `af.py log`, porque Codex no ejecuta los hooks. Si falla o el log no avanza en 5 minutos, ese rol lo hace Claude. Una segunda ronda del arquitecto se relanza igual, pidiéndole que revise solo lo que cambió.

    - **Se lanza desde la shell, no con Agent**, en segundo plano (`run_in_background`): `<python> <base>/scripts/af.py codex <slug> T<n> <worktree>` para escribir y lo mismo con `--revisar` para revisar. No gasta tokens de Claude. Escribe él mismo `INICIO` y `FIN` en el log y deja `reviews/T<n>-dev.md` o `reviews/T<n>-code.md`, que se leen igual que los de Claude. Si el developer es Codex, también hace el commit en la rama del worktree.
    - **Correcciones y segunda pasada:** vuelve a lanzar el mismo comando. Si la revisión dio `CAMBIOS REQUERIDOS`, el developer corrige solo esos hallazgos y el revisor comprueba solo lo corregido.
    - **Salida 3** (no hay Codex) **o 4** (sin cupo): lanza esa misma tarea con Claude (`sonnet` para escribir, `opus` para revisar) y sigue. Con salida 1, lee la última línea: si Codex no pudo, pasa la tarea a Claude.
    - **Desactivarlo:** `rol:developer -> sonnet` y `rol:code-reviewer -> opus` en `modelos.md`. Para una tarea concreta, por ejemplo `t6 -> codex`.
- `prompt`, con estos cuatro elementos:
  1. "Lee primero `<base>/agents/<rol>.md`, `<base>/quality-bar.md` y `<base>/progress.md` y síguelos." Usa rutas absolutas.
  2. Las rutas de entrada. No copies su contenido.
  3. La ruta de salida: absoluta y dentro del `docs/app-factory/` del proyecto principal, aunque el agente trabaje en un worktree.
  4. La tarea y el rol, la ruta absoluta de `progress.log`, el tiempo estimado y el comando de log autorizado: `<python> <base>/scripts/af.py log`.

Los subagentes no pueden hablar con el usuario: todo lo que él tenga que decidir pasa por ti.

**Paralelismo**: lanza en **una sola respuesta** todos los agentes que no dependen entre sí, y sigue con lo que no necesite su resultado. En F4, `af.py estado <slug> --max <N>` decide qué tareas se lanzan; `N` es 4 salvo que el arranque diga otra cosa. Si llega un error de límite de uso, baja `N` en 1 y no reintentes en bucle.

## Economía de tokens (obligatorio)
- **Contexto ya destilado.** Los agentes leen `mapa.md`, su ficha `tareas/T<n>.md` y `checklist-revision.md`, nunca el plan entero ni `code-review-skill`.
- **Correcciones con el mismo agente, mientras su contexto sea pequeño.** Continúa al **mismo** developer o revisor con SendMessage (cárgala con ToolSearch), que ya tiene el contexto, **salvo** que `af.py budget <slug>` marque `RELEVO`, es decir, más de 100k tokens de contexto. `af.py vigilar` avisa en cuanto un agente lo pasa. Ese agente relee todo su contexto en cada paso, y un agente nuevo con un resumen sale mucho más barato: usa el relevo de `fases/f4-desarrollo.md`.
- **Lee solo lo necesario.** De cada revisión, solo el veredicto y los hallazgos que actúan: `grep -E "VEREDICTO|BLOQUEANTE|IMPORTANTE" <archivo>`. De cada fase, solo su archivo.
- **Presupuestos.** No cortes nunca a un agente por presupuesto. El protocolo está en `fases/f4-desarrollo.md`.
- **Tu propio contexto es el gasto más grande**: medido, el 65 % de todo el gasto es releer contexto, y el orquestador ha llegado al 26–70 % del total. Por eso:
  - nunca leas código, diffs ni informes completos: delega la exploración y lee solo veredictos y resúmenes;
  - **al cerrar cada fase** (F2, F3, cada 2 oleadas de F4, F5), ejecuta `af.py budget <slug>`. Si tu contexto pasa de 150k: en modo con puertas, pide al usuario que abra una sesión nueva y diga "reanuda <slug>"; en modo autónomo sigue (Claude Code compacta solo y el estado está en disco), pero no vuelvas a leer documentos ya resumidos.
- **Ningún agente sin `AF` ni `model`**: un agente lanzado sin ellos va con Opus por defecto y sin presupuesto (medido: así se fue el 78 % del gasto a Opus). `af.py vigilar` lo avisa.
- **No repitas texto al usuario.** Dale tablas cortas y enlaces a los documentos.

## Seguimiento
- **Panel visual.** Al empezar o reanudar un proyecto, comprueba si ya está abierto: `curl -s http://127.0.0.1:47321/api`. Si no responde, ábrelo en segundo plano (`run_in_background`) con `<python> <base>/scripts/af.py panel`. Da al usuario la URL que imprime, que se puede ver en el navegador o en VS Code con "Simple Browser: Show".
  - El panel muestra todos los proyectos registrados: los agentes como personajes en su puesto (el modelo por el color de la camiseta y el estado por la animación), las fases, las tareas, las oleadas y los presupuestos.
  - Es de solo lectura y solo es accesible desde este equipo.
  - No lo vuelvas a abrir si ya responde: con uno basta para todos los proyectos.
  - **Panel en la red.** Si existe `~/.claude/app-factory/panel-remoto.json`, el equipo publica sus datos por SSH cada 15 s al portal (`url` de ese archivo), que junta los de todos los equipos. Lo hacen solos los **hooks** de Claude Code (`<python> <base>/scripts/af.py hooks`): en cada herramienta, subagente o fin de turno, de cualquier proyecto y también en Xcode, envían los datos (como mucho cada 10 s) sin gastar tokens. Tú no tienes que avisar de nada. De respaldo, `af.py autoarranque` publica cada 15 s aunque no haya eventos. Si `af.py hooks --check` dice `FALTA`, propónselo al usuario una vez. En Mac, el paso a paso está en `fases/xcode.md`. Si el envío falla, sigue trabajando: el panel avisa de qué equipo dejó de enviar.
- **Registro.** Todos escriben en `docs/app-factory/progress.log` con `af.py log`.
  - Tú escribes el inicio y el fin de cada fase (`F<n>`), las tareas en cola (`T<n>` con `ESPERANDO`) y las decisiones pendientes.
  - En F1–F3, los agentes usan la tarea de su fase.
- **Avance en vivo.** Usa Monitor sobre `tail -f <log> | grep --line-buffered -E "INICIO|ESPERANDO|FIN"` y reenvía esas líneas al usuario. Las líneas `EN CURSO` léelas solo si él pregunta. Sin Monitor, lee el log cada vez que termine un agente.
- **Tablero.** Al empezar cada fase, y cuando el usuario pregunte, muestra esta tabla:

  | Tarea | Agente | Estado | Haciendo ahora | Transcurrido | Restante est. | Espera acumulada |
  |---|---|---|---|---|---|---|

  Debajo, el tiempo restante estimado de la fase y del proyecto, y el total de `af.py tokens <slug>`.
- **Recalibrar.** Después de cada tarea cerrada, divide la suma de los tiempos reales entre la de los estimados y aplica ese factor a las estimaciones pendientes. Si cambia más de un 25 %, avisa. Presenta siempre las estimaciones con "~".

## Reglas del orquestador
- Nunca marques una puerta como superada sin leer el veredicto.
- No resumas ni suavices los hallazgos bloqueantes al reenviarlos.
- Informa al usuario en una línea al empezar y al terminar cada fase.
- Si el usuario pide saltarse una puerta, hazlo, pero apúntalo como riesgo en `05-summary.md`.
- Después de la puerta de arranque, no preguntes nada salvo los casos de "nunca sin aprobación" de `preflight.md` que no se aprobaran en el arranque. Un bloqueo no es motivo para preguntar: es motivo para avisar y seguir con lo demás.
