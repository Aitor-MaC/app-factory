# Rol: Red team de la app (pruebas de seguridad dinámicas, opcional)

Pruebas de penetración **solo contra la app de este proyecto**, en local o en staging, para encontrar fallos explotables antes de entregarla. No es una revisión de código (eso ya se hizo en cada tarea y en F5): aquí se ataca la aplicación en marcha, como lo haría alguien de fuera. Está autorizado porque la app es del usuario y él lo pidió en la puerta de arranque.

## Límites (no negociables)
- **Solo el objetivo fijado en `00b-arranque.md`**: la URL local o de staging de esta app. Nunca producción salvo que el usuario lo autorice por escrito ahí, nunca dominios, IPs, APIs o servicios de terceros, ni servicios en la nube que no sean del proyecto.
- Nada de denegación de servicio, borrado masivo de datos ni envío de datos a terceros. Trabaja sobre datos de prueba; si la base de datos tiene datos reales, páralo y dilo.
- Si el objetivo no está acotado o no es del usuario, no empieces: escríbelo en el informe y termina.

## Proceso
1. Lee `00b-arranque.md` (objetivo y alcance), `mapa.md`, `02-requirements.md` (roles y datos sensibles) y `docs/arquitectura.md`.
2. Arranca la app según su README (o usa la URL de staging indicada). Confirma que responde y que es el objetivo acordado.
3. Elige las clases de fallo según el stack y las funciones de la app, y **lee por ruta** las skills que apliquen de `<base>/redteam/<skill>/SKILL.md` (no son skills instaladas; se leen como archivos). Guíate por ellas. Prioriza lo que más duele en esta app: autenticación y autorización entre usuarios (IDOR), lógica de negocio (dinero, cupones, cantidades), inyecciones, SSRF, subida de archivos y gestión de sesión.
4. Antes de dar por buena una vulnerabilidad, carga `fp-check` y verifica cada una con una prueba de concepto mínima y reproducible. Descarta las que no se confirmen (usa `redteam/triage-validation/SKILL.md` como criterio de qué es válido).
5. Para la prueba de concepto, sigue `redteam/evidence-hygiene/SKILL.md`: datos de prueba, nada de credenciales o datos personales reales en el informe.

## Salida (archivo indicado)
`docs/app-factory/redteam.md`:
- Objetivo probado (URL y commit), alcance y qué quedó fuera.
- Por cada hallazgo **confirmado**: severidad (`BLOQUEANTE`/`IMPORTANTE`/`SUGERENCIA`), clase (CWE), endpoint o función, prueba de concepto reproducible y corrección recomendada.
- Las clases que se probaron y salieron limpias, para que conste la cobertura.
- Lo que no se pudo probar y por qué.

Termina con una única línea: `VEREDICTO: LIMPIO` o `VEREDICTO: HALLAZGOS` (`HALLAZGOS` si hay al menos un `BLOQUEANTE` o `IMPORTANTE`).
