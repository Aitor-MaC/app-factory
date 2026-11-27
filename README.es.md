# app-factory

[English](README.md) · **Español**

Una skill de Claude Code que dirige un equipo completo de agentes de IA para construir una aplicación o servicio de principio a fin, con puertas de calidad reales en lugar de "a mí me parece que está bien". Tú describes lo que quieres; el equipo investiga la interfaz, te entrevista, escribe y revisa un plan, lo construye con TDD y bloquea todo lo que no pase la revisión de código y de seguridad.

```
brief → investigación de UI ∥ entrevista de producto → puerta de arranque → plan → revisan 2 arquitectos
      → developers en paralelo (TDD) → revisión de código + de seguridad → cierre → despliegue
      → red team opcional contra tu app en marcha
```

## Qué la hace distinta

- **Puertas que bloquean de verdad.** Cada tarea se revisa antes de fusionarse. Un hallazgo bloqueante devuelve el trabajo; el orquestador nunca se salta una puerta para ir más rápido. Developers y revisores comparten un único estándar ([quality-bar.md](quality-bar.md)).
- **"Que no parezca hecho por una IA" como regla obligatoria.** Un agente director de diseño estudia apps de referencia con skills de diseño específicas y prepara un mock que tú apruebas antes de escribir código. Las tareas de interfaz se comprueban contra [ui-premium.md](ui-premium.md) con capturas a 1440 y 390 px.
- **Preguntar todo al principio y terminar solo.** Solo participas en las primeras fases. Después de la puerta de arranque el equipo trabaja de forma autónoma y anota cada decisión que toma.
- **Dos proveedores de modelos y revisión cruzada.** Si tienes [Codex](https://github.com/openai/codex) instalado, el trabajo se reparte en **2 agentes de Claude por cada agente de Codex**, contando autor y revisor. Lo que escribe uno lo revisa el otro: un modelo distinto ve lo que el autor no vio, y no se agota ninguno de los dos cupos de golpe.
- **El carril adecuado para cada cambio.** Los arreglos pequeños se saltan toda la maquinaria; las zonas de riesgo (autenticación, dinero, migraciones, secretos) nunca van por el carril rápido.
- **Red team opcional.** Al final, un agente ataca tu propia app en local o en staging (IDOR, lógica de negocio, inyecciones, SSRF, subida de archivos, sesiones…) y los hallazgos confirmados se corrigen antes de entregar.
- **Visible y medible.** Un panel local muestra cada agente, tarea, oleada y la ruta crítica; el consumo de tokens se mide por rol y por tarea, y los presupuestos se recalibran con el consumo real al cerrar cada proyecto.
- **Memoria entre proyectos.** Se guardan y reutilizan las lecciones aprendidas, las plantillas por stack y los presupuestos calibrados.

## Inicio rápido

```bash
git clone https://github.com/Aitor-MaC/app-factory.git
cd app-factory
./install.sh --check     # dice qué falta, sin cambiar nada
./install.sh             # instala en ~/.claude/skills (y en Xcode si es macOS)
```

Después, en Claude Code:

```
/app-factory
```

o simplemente *"créame una app que…"*. Otras peticiones útiles: *"¿cómo van mis proyectos?"* (panel) y *"¿cuántos tokens lleva X?"*.

app-factory depende de varias skills públicas que **no vienen incluidas**. La lista, su origen y cómo instalarlas con seguridad están en [docs/es/instalacion.md](docs/es/instalacion.md).

## Documentación

| | Español | English |
|---|---|---|
| Instalación y dependencias | [docs/es/instalacion.md](docs/es/instalacion.md) | [docs/en/installation.md](docs/en/installation.md) |
| Configuración (Codex, portal, panel, variables de entorno) | [docs/es/configuracion.md](docs/es/configuracion.md) | [docs/en/configuration.md](docs/en/configuration.md) |
| Cómo funciona (fases, roles, puertas, modelos) | [docs/es/como-funciona.md](docs/es/como-funciona.md) | [docs/en/how-it-works.md](docs/en/how-it-works.md) |

Las instrucciones internas de la skill ([SKILL.md](SKILL.md), [agents/](agents/), [fases/](fases/)) están en español. Claude las sigue igual y te responde en tu idioma.

## Entornos compatibles

- **Claude Code** (CLI, escritorio, extensiones de IDE): soporte completo.
- **Claude en Xcode**: compatible; ver [fases/xcode.md](fases/xcode.md).
- **GitHub Copilot** (VS Code, Visual Studio, Copilot CLI): compatible con las adaptaciones de [fases/copilot.md](fases/copilot.md). Ahí no se mide el consumo de tokens.

Requisitos: `git`, Python 3.9 o superior y Bash (Git Bash en Windows). Codex, Semgrep y las herramientas de ingeniería inversa de REA son opcionales.

## Contribuir

Se agradecen issues y pull requests. Haz cambios pequeños, explica el porqué y ejecuta `python3 scripts/af.py selftest` antes de enviar un PR.

## Licencia

[MIT](LICENSE). El contenido de terceros incluido conserva su licencia: ver [NOTICE.md](NOTICE.md).
