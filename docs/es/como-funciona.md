# Cómo funciona

[← README](../../README.es.md) · [English](../en/how-it-works.md)

Tú hablas con un solo agente, el **orquestador**. No escribe código de producto: dirige a los demás agentes, habla contigo y hace cumplir las puertas de calidad. Si una puerta falla, el trabajo vuelve atrás; nunca se la salta para ir más rápido.

**Principio: preguntar todo al principio y terminar solo.** Solo participas en las fases 0, 1 y 1b. Después, el proyecto llega al final sin ti. En modo autónomo el orquestador nunca se queda esperando una respuesta: decide según la política de abajo y apunta cada decisión en `decisiones.md`.

## Fases

| Fase | Qué pasa | Instrucciones |
|---|---|---|
| **0 Brief** | Unas pocas preguntas: qué quieres, plataforma, dónde se ejecutará, si hay una plantilla del stack para empezar. | [fases/f0-f1.md](../../fases/f0-f1.md) |
| **1 Investigación de UI ∥ entrevista** | En paralelo: el director de diseño estudia apps de referencia y escribe la dirección de diseño y un mock (`01-mock.html`); el orquestador te entrevista sobre los requisitos. | [fases/f0-f1.md](../../fases/f0-f1.md) |
| **1b Puerta de arranque** | La última interacción: modo autónomo o con puertas, destino del despliegue, qué hacer al terminar, paralelismo, techo de tokens, credenciales, skills nuevas, prioridades de modelo, red team opcional y **aprobación del mock**. Los permisos se aprueban de una vez. | [fases/f1b-arranque.md](../../fases/f1b-arranque.md), [preflight.md](../../preflight.md) |
| **2 Plan** | El planner escribe el plan (sin código), el índice de tareas y un mapa del código; otros agentes escriben una ficha por tarea. Las tareas se agrupan en oleadas y se calcula la ruta crítica. | [fases/f2-f3.md](../../fases/f2-f3.md) |
| **3 Revisión de arquitectura** | Dos arquitectos que no se conocen entre sí revisan el plan: uno de arquitectura y otro de seguridad y operación. Los dos tienen que aprobar (hasta 3 rondas). | [fases/f2-f3.md](../../fases/f2-f3.md) |
| **4 Desarrollo** | Las tareas van en paralelo, cada una en su worktree de git, con TDD. Cada tarea pasa la revisión de código (y la de seguridad si toca algo sensible) antes de fusionarse. | [fases/f4-desarrollo.md](../../fases/f4-desarrollo.md) |
| **5 Cierre** | Suite completa y build, barrido final de Semgrep y de la cadena de suministro, limpieza de worktrees, diagramas y documentación, lecciones y plantillas para próximos proyectos, informe de tokens, resumen y subida al remoto git. | [fases/f5-f6.md](../../fases/f5-f6.md) |
| **6 Despliegue** | Desplegar, dejar los pasos exactos para hacerlo a mano u omitirlo. Vuelta atrás automática si falla. | [fases/f5-f6.md](../../fases/f5-f6.md) |
| **RT Red team** *(opcional)* | Un agente ataca tu app en marcha, en local o en staging. Los hallazgos confirmados se convierten en tareas de corrección y después se vuelven a probar solo esos. | [fases/redteam.md](../../fases/redteam.md) |

Cada archivo de fase se lee solo al empezar esa fase, para que el contexto del orquestador sea pequeño.

## Roles

| Rol | Qué hace | Modelo por defecto |
|---|---|---|
| ui-researcher (director de diseño) | Lectura de diseño, referencias, tokens, mock | Opus |
| planner | Plan, índice de tareas, mapa del código | Opus |
| architect-reviewer ×2 | Revisión de arquitectura / de seguridad y operación | Opus (el de arquitectura con Codex si está disponible) |
| developer | Una tarea con TDD en su propio worktree | Sonnet (Opus en interfaz y tareas críticas; Codex por turno) |
| code-reviewer | Revisa el diff de cada tarea | Opus (Codex por turno) |
| security-reviewer | Revisión de seguridad de las tareas sensibles y barrido final | Opus |
| checklist, documentador, diagramador, retro, deployer, template-harvester | Checklist de revisión, documentación, diagramas, lecciones, despliegue, plantillas por stack | Sonnet |
| skill-scout / skill-auditor | Proponen y auditan skills de terceros para el proyecto | Sonnet / Opus |
| redteam | Pruebas de seguridad dinámicas opcionales de la app | Opus |

La regla es **Sonnet escribe, Opus juzga**: gasta menos tokens y termina antes. Los roles están definidos en [agents/](../../agents/).

## Puertas de calidad

- **[quality-bar.md](../../quality-bar.md)**, común a developers y revisores. Entre los puntos bloqueantes: nada de código muerto ni de relleno, ni abstracciones especulativas, ni duplicación, ni dependencias innecesarias; tests reales y fiables (fixtures del productor real, sin reloj real, independientes del orden, que no pasen si el código devolviera vacío); "ausencia ≠ cero"; unidades explícitas; ningún error silenciado; validación en los límites de confianza; operaciones idempotentes; código tipado; accesibilidad.
- **[ui-premium.md](../../ui-premium.md)** en todo lo que tenga interfaz: nada de los reflejos de diseño por defecto de los LLM, color y tipografía con intención, todos los estados diseñados, movimiento con propósito, responsive real, accesibilidad AA. Las tareas de interfaz no se aprueban sin capturas a 1440 y 390 px.
- Una revisión termina en `VEREDICTO: APROBADO` o `VEREDICTO: CAMBIOS REQUERIDOS`. Con cambios requeridos, vuelve al mismo developer solo con esos hallazgos. Tras 2 ciclos fallidos la tarea pasa a Opus; tras 2 más queda `BLOQUEADA` y el resto sigue.

## Carriles de cambio

Cuando pides un cambio en un proyecto en marcha o terminado, el orquestador elige primero el carril:

| Carril | Cuándo | Cómo |
|---|---|---|
| **Rápido** | Dentro de la estructura que ya existe: de 1 a 3 archivos de código, sin dependencias nuevas | Lo hace el propio orquestador, ejecuta los tests afectados y hace commit |
| **Medio** | Una funcionalidad acotada que toca más de 3 archivos, o algo que nunca va por el carril rápido | Una ficha, un developer y una revisión |
| **Urgente** | Producción está rota | Arreglo mínimo y despliegue primero, revisión completa justo después |
| **Completo** | Reingeniería, un módulo nuevo, cambios de arquitectura o de modelo de datos | El flujo entero |

Autenticación y permisos, dinero, migraciones, datos persistentes, secretos y configuración de despliegue **nunca** van por el carril rápido.

## Claude + Codex

Con Codex disponible, los agentes se reparten **2 de Claude por cada 1 de Codex**, contando autores y revisores, y lo que escribe un modelo lo revisa el otro. Detalles y cómo desactivarlo: [configuración](configuracion.md#codex-segundo-proveedor-de-modelos).

## Modo autónomo

| Situación | Qué hace el orquestador |
|---|---|
| Los dos arquitectos aprueban | El plan queda aprobado; lo verás en el resumen final |
| Los arquitectos siguen sin acuerdo tras 3 rondas | Elige la opción más segura y, a igualdad, la más simple |
| Una tarea sigue bloqueada tras 3 ciclos de revisión | La marca `BLOQUEADA` y sigue con lo que no depende de ella |
| Un agente pide una segunda ampliación de presupuesto | La concede si el proyecto sigue por debajo de su techo de tokens; si no, para en un punto estable y te avisa |
| Un requisito ambiguo | Toma la interpretación más conservadora y nunca añade funcionalidades |
| Un comando no autorizado | Busca una alternativa autorizada o lo deja pendiente |
| Falla el despliegue | Vuelve atrás, como mucho 2 intentos, y te avisa |

## Tokens y tiempo

- Los agentes se lanzan con la descripción `AF <slug> <tarea> <rol>`; así `af.py tokens` atribuye el consumo de los transcripts de Claude Code a cada rol y tarea.
- Cada rol tiene un presupuesto de tokens. Nunca se corta a un agente por presupuesto; si su contexto pasa de 100k tokens, le releva uno nuevo.
- Los agentes leen contexto destilado (el mapa del código, su ficha y la checklist de revisión), nunca el plan entero. El orquestador lee veredictos y resúmenes, no diffs completos.
- Al cerrar cada proyecto, `af.py calibrar` recalcula los presupuestos con el consumo real, y las estimaciones mejoran con el tiempo.

## Archivos de un proyecto

Todo lo que app-factory produce sobre el proceso queda en `docs/app-factory/` dentro del proyecto: brief, requisitos, dirección de diseño y mock, plan, fichas de tareas, revisiones, decisiones, registro de progreso, resumen, notas de despliegue y, si se pidió, el informe de red team. El `README.md`, `docs/` y `docs/arquitectura.md` (diagramas en Mermaid) del propio proyecto se escriben para quien usa y mantiene la app.
