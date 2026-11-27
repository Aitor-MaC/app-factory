# Fase 4 — Desarrollo con puertas de revisión
El planificador de tareas es `af.py estado <slug> --max <N>`. Su sub-estado te dice qué toca con cada tarea en curso:
- `[desarrollo]`: esperar.
- `[revisión pendiente]`: lanzar o continuar las revisiones.
- `[corrección]`: pasar los hallazgos al developer.

1. Lanza a la vez, cada una con `isolation: "worktree"`, todas las tareas que aparezcan en "LISTAS PARA LANZAR". **Antes, comprueba que las ramas de sus dependencias ya están fusionadas en la principal**: el worktree nace de la principal actual. Una tarea que consume la salida de otra no fusionada trabaja contra una forma imaginada y se rompe al integrarse.
2. Las revisiones de una tarea empiezan en cuanto termina su developer, sin esperar a las demás tareas.
3. Al cerrar una tarea, fusiona su rama en la principal. Cada vez que termine un agente, vuelve a ejecutar `estado` y lanza las que se hayan desbloqueado.
4. No ordenes tú las tareas a mano: el script ya comprueba las dependencias y que no compartan archivos. `N` lo limitan tu equipo, porque cada worktree compila y ejecuta tests, y el límite de uso de la cuenta.

Para cada tarea:

1. **Desarrollador** (`agents/developer.md`): recibe la ficha `tareas/T<n>.md`, no el plan. Usa TDD y escribe el informe en `reviews/T<n>-dev.md`. **Todos los informes y revisiones van al `docs/app-factory/` del proyecto principal**, con ruta absoluta, nunca dentro del worktree: ahí se perderían al borrarlo y `estado` no los vería.
1b. **Motor de cada tarea**: `af.py estado` dice quién escribe (`codex` o un modelo de Claude) y quién revisa (`rev:`). Lo que va a Codex se lanza con `af.py codex`, no con Agent (ver la tabla de Codex en `SKILL.md`).
2. **Una sola revisión por tarea**: un agente `code-reviewer` (`agents/code-reviewer.md`, `AF <slug> T<n> code-reviewer`). Si la tarea está marcada `seguridad: sí`, ese **mismo** agente revisa también la seguridad (paso 6 de su rol) y va con `opus`/`high`. Nunca se lanzan dos revisores para la misma tarea. Recibe el diff y la ficha `tareas/T<n>.md`, nunca la opinión del desarrollador. Salida: `reviews/T<n>-code.md`.
3. **Veredictos.**
   - `CAMBIOS REQUERIDOS` significa que hay al menos un `BLOQUEANTE`. Pásale al mismo developer, con SendMessage, los `BLOQUEANTE` **y también** los `IMPORTANTE`: así se corrigen en el mismo ciclo sin añadir otro. Después pide al **mismo** revisor, también con SendMessage, que compruebe **solo** que se corrigieron sus hallazgos, sobre el diff de la corrección: no se repite la revisión entera.
   - `APROBADO`, con o sin hallazgos `IMPORTANTE`, cierra la tarea sin segunda revisión. Apunta esos hallazgos en `docs/app-factory/pendientes.md`, con la tarea y `archivo:línea`. Se corrigen todos juntos en la fase 5.
   - Como máximo hay 3 ciclos. Después:
     - **Modo con puertas**: detente y explícale al usuario qué queda bloqueado.
     - **Modo autónomo**: marca la tarea `BLOQUEADA` en el log y en `decisiones.md` y sigue con las tareas que no dependen de ella. Si ya no queda nada que hacer sin ella, para en un punto estable y avisa.
4. La tarea se cierra solo con las revisiones en `APROBADO` y los tests en verde, verificados por ti mismo ejecutando el comando de tests. Después, fusiona su rama.

**Relevo de un agente.** Lanza uno nuevo cuando el anterior ya no se puede continuar (no responde o la sesión se reanudó) **o cuando `af.py budget <slug>` lo marca `RELEVO`**: más de 100k tokens de contexto, que relee entero en cada paso (`af.py vigilar` lo avisa). En un caso real, un developer llegó a 327k y había releído 30M tokens. Antes de pasar el trabajo, pídele al saliente con SendMessage un resumen de 15 líneas como máximo: qué está hecho, qué falta y qué decisiones tomó. Incluye en el prompt del nuevo:
- el worktree y la rama del anterior;
- el último informe, el resumen del saliente si lo hay, y los hallazgos pendientes;
- "continúa desde el último commit, no empieces de cero".

Nunca relances una tarea desde cero porque se pasó de presupuesto: aplica el protocolo de abajo.

En las tareas de UI, el desarrollador sigue `01-design-direction.md`. En las tareas marcadas `auditoria-ui: sí`, el code-reviewer añade una auditoría con `impeccable`.

## Presupuestos y límites de lectura
- **Presupuestos.** Cada agente tiene un presupuesto de tokens (`BUDGETS` en `af.py`) y límites de lectura (`progress.md`). Mientras haya agentes trabajando, vigila los presupuestos con un segundo Monitor:

  `while true; do python -I <base>/scripts/af.py budget <slug> --alertas; sleep 120; done`

  - Si no imprime nada, no hay alertas. Nunca avisa de agentes que ya escribieron `FIN`.
  - Detén este Monitor con TaskStop cuando no quede ningún agente trabajando, y vuelve a lanzarlo con el siguiente lote.

  **No cortes nunca a un agente por presupuesto.** Sigue este protocolo:
  1. **Aviso (≥ 80 %)**: mándale con SendMessage: "AVISO DE PRESUPUESTO: llevas <consumido> de <presupuesto>. Para y sigue el protocolo de presupuesto de progress.md." Avisa una sola vez por cada presupuesto.
  2. **Plan de ahorro**: el agente responde de una de dos formas:
     - "cabe": explica cómo terminará más barato. Le dejas seguir con el mismo presupuesto.
     - "no cabe": pide una ampliación con la cantidad, la justificación y qué ha optimizado ya.
  3. **Decisión**: concédela solo si la justificación es concreta y ya aplicó las optimizaciones.
     - El nuevo presupuesto es el consumido más lo que pide, con un tope de 2 veces el original.
     - Apúntalo en el log como `<hora> | <tarea> | <rol> | PRESUPUESTO | <motivo> | <nuevo total>`, por ejemplo `600k`. `af.py` lo usa a partir de ese momento.
     - Comunícale al agente el nuevo presupuesto con SendMessage: es firme para el resto de la tarea. Avisa también al usuario en una línea.
     - Si la ampliación no está justificada, dile qué optimizar (el mapa, Grep, rangos de líneas, menos skills) y que siga dentro del presupuesto.
  4. **Segunda ampliación**:
     - En modo con puertas, solo con la aprobación del usuario. Pregúntale con lo consumido, lo que falta y el motivo.
     - En modo autónomo, se concede si el total del proyecto sigue por debajo del techo acordado en el arranque. Si lo superaría, para en un punto estable y avisa.
- **Límites de lectura.** Si un agente se detiene con `límite de lectura alcanzado`, decide tú: amplía el límite solo si lo que pide está justificado. Si no, dale tú el dato o la ruta exacta.
