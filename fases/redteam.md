# Fase opcional — Red team de la app

Solo si en la puerta de arranque (`00b-arranque.md`) el usuario pidió pruebas de red team. Se ejecuta **al final**, después de F5 (y de F6 si se desplegó a staging), cuando la app ya está construida, revisada y arrancable. Si no se pidió, se omite sin más.

Requisito: la app tiene superficie atacable (web, API o servicio en red). Para una librería o CLI sin red, no aplica; anótalo y omite.

## Pasos
1. **Objetivo.** Confirma la URL local o de staging de `00b-arranque.md`. Nunca producción salvo autorización escrita ahí. Arranca la app con su README si hace falta.
2. **Lanza `agents/redteam.md`** (`AF <slug> RT redteam`, `opus`/`high`), con salida `docs/app-factory/redteam.md`. El agente lee las skills de `<base>/redteam/` por ruta y ataca solo el objetivo acordado. Puede ir con Codex si el reparto 2:1 lo pide, pero por defecto es Claude: necesita `fp-check` y criterio de seguridad.
3. **Correcciones.** Cada hallazgo `BLOQUEANTE` o `IMPORTANTE` confirmado entra como cambio por el **carril medio** (ficha `C<n>`, un developer y una revisión que incluye seguridad), como cualquier otro cambio. Los `BLOQUEANTE` no se entregan sin arreglar; los `IMPORTANTE` se arreglan o se anotan como riesgo aceptado con el usuario.
4. **Re-prueba.** Cuando estén corregidos, relanza el agente **solo sobre esos hallazgos** para confirmar que están cerrados. Igual que la segunda pasada de una revisión.
5. **Cierre.** Añade al `05-summary.md` una línea con el resultado (objetivo, clases probadas, hallazgos y su estado) y enlaza `redteam.md`. Si se corrigió código, actualiza la documentación afectada y vuelve a subirlo al repositorio.

## Regla
No se prueba nada que no sea la app de este proyecto. El objetivo quedó fijado en la puerta de arranque; si no está claro o no es del usuario, no se ejecuta esta fase y se dice en el resumen.
