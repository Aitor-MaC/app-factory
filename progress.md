# Protocolo de progreso y tiempos

Todos los agentes informan de su avance en un registro compartido: `docs/app-factory/progress.log` del proyecto principal. El orquestador te da la ruta absoluta. Úsala tal cual aunque trabajes en un worktree. Lo mismo vale para tu informe o revisión: escríbelo en la ruta absoluta del `docs/app-factory/` principal que te den, nunca dentro del worktree, porque se perdería al borrarlo.

## Formato (una línea por evento, solo añadir al final)
```
<hora ISO> | <tarea> | <agente> | <ESTADO> | <qué estás haciendo> | <restante estimado>
```
Ejemplo:
```
2026-10-30T11:42:05 | T3 | developer | EN CURSO | 2/5 tests en verde, implementando validación | ~6 min
```

Para escribir cada línea, usa **exactamente** el comando de log que te da el orquestador, que pone la hora él solo:
```bash
<comando af.py> log "<ruta del log>" T3 developer "EN CURSO" "2/5 tests en verde" "~6 min"
```
Ese comando está autorizado de antemano. No uses `echo ... >>` ni otra variante: pedirían permiso al usuario, y él puede no estar.

## Sin permisos nuevos
El usuario aprobó al principio una lista de comandos (`.claude/settings.local.json` del proyecto). Usa solo comandos de esa lista. Si necesitas uno que no está, busca una alternativa dentro de la lista, por ejemplo la herramienta Read en lugar de `cat` o Grep en lugar de `grep`. Si no la hay, no lo ejecutes: escribe `ESPERANDO | necesito permiso para <comando> porque <motivo>` y díselo al orquestador.

## Estados
- `INICIO`: al empezar, y **otra vez cada vez que te reactiven con un mensaje nuevo** (correcciones, relevo, aviso de presupuesto), aunque antes escribieras `FIN`. En el último campo pon tu estimación total.
- `EN CURSO`: al terminar cada paso significativo, como un test escrito, una skill aplicada, un archivo revisado o una fuente investigada. Escribe al menos una línea cada ~5 minutos de trabajo.
- `ESPERANDO`: cuando estés bloqueado por un comando largo (instalación, build, escaneo) o por cualquier otra cosa. Indica el motivo y cuánto crees que durará.
- `FIN`: al terminar. Indica el resultado (APROBADO, CAMBIOS REQUERIDOS, entregado) y el tiempo real total.

## Reglas
- El tiempo restante es tu mejor estimación honesta, no un número optimista. Si cambias de estimación, explica el motivo en la misma línea.
- No escribas nada más en el log: ni código, ni hallazgos, ni secretos.
- En tu informe final incluye: tiempo estimado, tiempo real y tiempo total en `ESPERANDO`.

# Economía de tokens: cuchara pequeña

Cada token que lees o escribes cuesta. Toma solo lo que tu paso necesita, en porciones pequeñas.

## Límites por rol
| Rol | Lecturas de archivo completo | Otros límites |
|---|---|---|
| ui-researcher | — | 8 apps como máximo, 20 WebFetch y 6 skills. La investigación visual es lo que más pesa en el resultado. |
| planner | 10 | — |
| checklist | — | Solo las 2 skills indicadas. |
| architect-reviewer | 5 (requisitos, dirección, plan; las fichas con Grep) | En las rondas siguientes, solo las secciones cambiadas. |
| developer | 12 | Lee su ficha y `mapa.md`, nunca el plan entero. Explora solo lo que el mapa no cubra. |
| code-reviewer | 10 | El diff, el código conectado y la checklist. |
| security-reviewer | 10 | El diff, el código conectado y la checklist. |
| diagramador | 12 | `mapa.md` y el plan, y del código solo puntos de entrada, modelos y configuración, con Grep. |
| documentador | 15 | Los documentos de `docs/app-factory/` indicados y el código con Grep; ejecuta cada comando que documenta. |

Leer un rango de líneas no cuenta como lectura completa. Si llegas al límite y te falta información, **no sigas leyendo**: escribe `ESPERANDO | límite de lectura alcanzado, necesito <qué y por qué>` en el log y termina con ese mismo mensaje al orquestador. Él decide si amplía el límite.

## Protocolo de presupuesto
El orquestador mide tu consumo real mientras trabajas. Si te llega un **AVISO DE PRESUPUESTO**:
1. **Para** y escribe `ESPERANDO | aviso de presupuesto, replanificando` en el log.
2. **Busca una forma más barata de terminar**, en este orden:
   - usa `mapa.md` y Grep en lugar de leer archivos;
   - lee rangos de líneas en lugar de archivos enteros;
   - no cargues más skills;
   - manda las salidas largas a un archivo;
   - deja para tu informe lo que no sea imprescindible.
3. **Responde al orquestador** en 5 líneas como máximo:
   - `cabe`: lo que queda, cómo lo harás más barato y una estimación de lo que consumirás;
   - `no cabe`: cuánto más necesitas, por qué no basta con optimizar y qué has optimizado ya.
4. **Espera su respuesta** antes de continuar.

Un presupuesto nuevo, concedido o no, es **firme**: ajústate a él durante el resto de la tarea. No pidas otra ampliación salvo por un cambio de alcance real, como un bug inesperado o un requisito que faltaba, y explícalo.

## Hábitos
- **Busca antes de leer.** Usa Grep o Glob para localizar lo que necesitas y lee solo esos rangos de líneas (`offset` y `limit`). Lee un archivo entero solo si vas a cambiarlo o revisarlo entero.
- **No releas** lo que ya tienes en contexto ni el archivo que acabas de editar.
- **Salidas largas a un archivo.** Manda la salida de tests, builds o escaneos a un archivo y lee solo el resumen o los errores, por ejemplo `> out.txt 2>&1; tail -30 out.txt`.
- **Tests en modo compacto, siempre.** Usa `pytest -q --no-header -rf`, `vitest run --reporter=dot` o equivalentes, y mientras iteras, solo los tests que tocas. La suite completa, una vez al final. Nunca metas en tu contexto más de ~60 líneas de una salida: todo lo que lees se queda ahí y lo relees en cada paso.
- **Tu contexto es tu gasto.** Si notas que llevas muchos turnos, cierra la tarea en cuanto cumpla los criterios. No sigas explorando "por si acaso".
- **Carga solo las skills que tu rol indica**, una vez cada una. Si tu ficha lista skills en el campo **Skills**, lee su `SKILL.md` en la ruta indicada y aplícala. No la busques con la herramienta Skill: puede no estar cargada todavía.
- **Si te falta una capacidad**, es decir, si la tarea requiere un conocimiento especializado que no cubre ninguna skill disponible y por eso vas a gastar mucho o hacerlo peor, díselo al orquestador en tu mensaje final con `FALTA SKILL: <qué capacidad>`. No busques ni instales skills por tu cuenta.
- **Informes sin relleno.** Nada de resúmenes de lo que está bien, ni de elogios, ni de repetir la tarea. Solo hallazgos, decisiones y datos.
- **Mensaje final al orquestador** de 10 líneas como máximo: el veredicto o resultado, la ruta del informe y los tiempos. El detalle va en el archivo.
- **Correcciones** (si te continúan con un mensaje nuevo): trabaja solo sobre lo que se te pide, con el contexto que ya tienes.
