# Estándar de calidad (no negociable)

Lo cumplen los desarrolladores y lo aplican los revisores. Romper cualquiera de los puntos de **Bloqueante** impide cerrar la tarea.

## Bloqueante
- **Sin código muerto ni de relleno**: nada de TODOs sin resolver, código comentado, funciones vacías, `console.log` o `print` de depuración, mocks en código de producción ni datos falsos hardcodeados que se hagan pasar por reales.
- **Sin abstracciones especulativas**: no se crean interfaces, factorías, capas, opciones de configuración ni parámetros "por si acaso". Cada pieza la exige un requisito actual.
- **Sin duplicación**: antes de escribir algo, busca si ya existe en el repo o en una dependencia instalada y reutilízalo.
- **Sin dependencias innecesarias**: no se añade una librería para algo que se resuelve en pocas líneas o que ya da la plataforma. Cada dependencia nueva se justifica en el informe.
- **Tests reales**: cada comportamiento nuevo tiene un test que falla sin el cambio. Los tests comprueban el comportamiento, no los detalles de implementación. No se aceptan tests que solo comprueban que un mock fue llamado ni asserts triviales.
- **Tests fiables**:
  - **Fixtures del productor real.** Los datos de prueba se generan con el código que produce esos datos (su `build`, su colector, su serializador), no escritos a mano. Un fixture con un campo o una forma que el productor nunca emite oculta fallos de integración.
  - **Sin reloj real.** Ningún test depende de la fecha o la hora actuales (`today()`, `now()`): se inyecta una fecha fija que case con los datos.
  - **Independientes del orden.** Cada test pasa solo y en cualquier orden: la base de datos y el estado global se inicializan en el propio test o fixture, nunca por un import o un test anterior.
- **Ausencia ≠ cero**: un dato que no se pudo obtener (fuente caída, sin permiso, sin respuesta) nunca se muestra ni se calcula como `0`, "sin hallazgos" o "vacío". Se distingue con un estado o una bandera explícita de "no disponible".
- **Unidades explícitas**: cada valor numérico que cruza un límite (API, base de datos, UI) tiene una unidad acordada en el contrato, por ejemplo fracción 0–1 o porcentaje 0–100, y se convierte en un único sitio.
- **Errores**: no se silencian excepciones ni se usan `catch` vacíos. Los errores se manejan donde se puede hacer algo útil y se propagan con contexto.
- **Seguridad**: toda entrada externa se valida en el límite de confianza. Las consultas van parametrizadas. No hay secretos en el código ni en archivos commiteados. La autorización se comprueba en el servidor. No se registran datos sensibles en logs.
- **Frontera y confianza** (disciplina de tipos y datos): la entrada externa se valida y se convierte a su tipo una sola vez, donde entra; a partir de ahí el código la trata como de confianza. La lógica de negocio vive en funciones puras, separada de la entrada/salida. Donde el tipo pueda impedir un valor inválido, se usa el tipo en lugar de una comprobación en tiempo de ejecución.
- **Idempotencia**: una operación que puede repetirse (reintento, reanudación tras un fallo a medias, mensaje duplicado) deja el mismo estado al ejecutarse dos veces. Si repetirla causaría un cobro doble, un registro duplicado o un envío de más, es bloqueante.
- **Tests que no se pueden vaciar**: un test que seguiría pasando si todas las funciones del código bajo prueba devolvieran vacío o un valor fijo no vale; comprueba el resultado que vería quien usa el código, no que se llamó a algo.
- **Tipos**: no hay `any`, `# type: ignore` ni casts forzados sin un comentario que explique el motivo.
- **Accesibilidad (UI)**: HTML semántico, foco visible, labels en los formularios, contraste AA y navegación con teclado.
- **Calidad visual (UI)**: se cumple `ui-premium.md`. Si la pantalla parece hecha por una IA, es bloqueante.

## Importante
- Los nombres dicen qué hace cada cosa. No se usan `data`, `info`, `helper`, `manager` ni `utils2`.
- Las funciones son cortas y hacen una sola cosa. Hay pocos niveles de anidación; se prefieren los returns tempranos.
- Los comentarios explican el **porqué**, nunca el qué.
- El código sigue las convenciones y la estructura que ya tiene el proyecto.
- Si se toma un atajo consciente, se deja un comentario con este formato: `shortcut: <límite>, <cuándo mejorarlo>`.
- **Refactor demostrado**: al cambiar la estructura sin cambiar el comportamiento, primero se fija el comportamiento con tests que pasan, después se reestructura, y al final esos mismos tests siguen pasando sin tocarlos.
- **Ataca la premisa**: si dos intentos de arreglo que comparten una misma suposición fallan la revisión por lo mismo, escribe esa suposición en una frase y revísala en vez de intentar un tercer arreglo sobre ella. (Encaja con el escalado tras 2 ciclos de `SKILL.md`.)

## Sugerencia
- Rendimiento obvio: evitar N+1, bucles anidados sobre datos grandes y renders innecesarios.
