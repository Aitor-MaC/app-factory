# Modelos a medida

**Modelos a medida (`docs/app-factory/modelos.md`)**: tienen prioridad sobre la tabla.
- **Formato**, una regla por línea, con el motivo detrás:

  ```
  - área:ui -> opus            (lo visual es clave en esta web)
  - T12 -> opus                (pedido por el usuario)
  - rol:ui-researcher -> opus
  - rol:code-reviewer -> sonnet
  ```

- **Selectores**: `T<n>` (una tarea), `área:<área>` (todas las tareas de esa área), `crítica`, y `rol:<rol>` (cualquier rol). Para el developer, la prioridad es: tarea > área > crítica > tabla. `af.py estado` ya muestra el modelo resultante de cada tarea lista, por ejemplo `T5(opus, +seguridad)`.
- **El usuario puede cambiarlo en cualquier momento por el chat**, con frases como "lo visual hazlo con Opus", "T12 con Opus", "las revisiones de código con Sonnet" o "todo lo de pagos con Opus". Ante una frase así:
  1. Tradúcela a reglas, añádelas a `modelos.md` y apúntalo en el log.
  2. Confírmalo en una línea con lo que cambia, por ejemplo "área:ui -> opus: afecta a T5, T9 y T14".
  3. Se aplica a todo lo que se lance desde ese momento, incluidas las revisiones pendientes.
  4. Si hay agentes en marcha que entran en la regla, termina su ciclo actual. En la siguiente corrección o escalado, relánzalos con el nuevo modelo sobre el mismo worktree. Si el usuario dice "también lo que está en curso", detenlos ya con TaskStop y relánzalos.
- Si la regla es sobre "lo visual" (`área:ui`), aplícala también, salvo que el usuario diga otra cosa, al `ui-researcher` y a las auditorías de UI del code-reviewer.
- **Lo importante de cada proyecto lo propones tú** en la puerta de arranque (`preflight.md`, prioridades), y el resultado se escribe en `modelos.md`.
