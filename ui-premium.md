# Estándar visual premium (no negociable en toda app con interfaz)

Lo cumplen el investigador de UI, los developers de tareas de UI y los revisores. Incumplir un punto de **Bloqueante** impide cerrar la tarea, igual que `quality-bar.md`.

**La prueba de fuego:** si alguien puede mirar la pantalla y decir sin dudar "esto lo hizo una IA", ha fallado. Es el *AI slop test* de `impeccable`. Por debajo hay tres capas: la estética (taste), el movimiento (emil) y lo que invita a una persona a usar la app.

## Bloqueante
- **Nada de los reflejos por defecto de los LLM** (`taste-skill` §0.D y prohibiciones absolutas de `impeccable`):
  - degradados violeta de IA y texto con degradado;
  - hero centrado sobre fondo oscuro difuminado;
  - tres tarjetas iguales con icono, título y texto, o rejillas de tarjetas idénticas;
  - glassmorphism decorativo;
  - la plantilla de "número enorme con etiqueta pequeña";
  - bordes laterales de color de más de 1 px como acento;
  - Inter con slate-900 porque sí;
  - emojis como iconos;
  - modales como primera opción;
  - animaciones en bucle infinito.
- **Color con intención:** la paleta no se puede adivinar a partir de la categoría ("finanzas → azul marino y dorado", "observabilidad → azul oscuro"). Pasa las dos alturas de la *category-reflex check* de `impeccable`.
- **Tipografía con carácter:** un par tipográfico elegido a propósito, con una escala clara y sin más de 2 familias. Pesos, tamaños e interlineado deliberados, también en tablas y formularios.
- **Cada elemento interactivo tiene todos sus estados:** reposo, hover, foco visible, activo, deshabilitado y cargando. Cada vista tiene sus estados de vacío, cargando (skeleton, no un spinner a pantalla completa) y error.
- **Movimiento con propósito** (marco de decisión de `emil-design-eng`):
  - toda interacción responde en menos de 100 ms;
  - entradas y salidas de 150 a 250 ms con ease-out, y springs para lo que se arrastra;
  - no se anima nada que se usa decenas de veces al día si ralentiza;
  - se respeta `prefers-reduced-motion`.
- **Invita a usarla:**
  - **Primer uso:** el estado vacío explica en una frase qué hacer y tiene **un** botón principal. Si ayuda, ofrece datos de ejemplo.
  - **Camino feliz:** la tarea principal se completa en 3 pasos o menos.
  - **Lenguaje humano:** sin jerga técnica ni códigos de error; los errores dicen qué hacer.
  - **Confianza:** la acción da un resultado visible (confirmación, cambio de estado) y los procesos largos muestran su progreso.
  - **Deshacer** antes que "¿estás seguro?".
- **Responsive real:** se ve bien a 390 px y a 1440 px, sin desbordes ni texto cortado.
- **Accesibilidad AA:** contraste, foco visible, navegación con teclado, labels y tamaños táctiles.

## Importante
- **Momentos firma:** 2 o 3 interacciones o detalles memorables y propios del producto. Por ejemplo: cómo aparece un resultado, una transición entre vistas, un microdetalle de feedback.
- **Herramientas de trabajo diario:** atajos de teclado y paleta de comandos (Ctrl/⌘ K) para las acciones frecuentes.
- **Iconografía:** un único set de iconos, coherente en grosor y estilo.
- **Ritmo:** espaciado consistente (la escala de los tokens), alineaciones exactas y aire alrededor de lo importante.
- **Textos:** cada palabra se gana su sitio, sin títulos repetidos ni rayas largas (regla de copy de `impeccable`).

## Cómo se verifica (sin capturas no se aprueba una tarea de UI)
1. Se hace una captura de cada pantalla tocada **a 1440 y a 390 px**, y también en oscuro si la app tiene ese tema, **siempre con el comando de la skill**. Busca Chrome, Edge o el Chromium de Playwright y lo abre sin interfaz, con un perfil temporal y el tema fijado:
   ```bash
   <python> <base>/scripts/af.py captura <url o 01-mock.html> --nombre T<n>-<pantalla> --out docs/app-factory/capturas
   <python> <base>/scripts/af.py captura <url> --nombre T<n>-<pantalla> --out docs/app-factory/capturas --oscuro
   ```
   Para la app, arranca antes su servidor de desarrollo y usa su URL local. Mira las capturas con la herramienta Read, que muestra imágenes: comprobar que existen no basta.
2. Se comparan con `01-mock.html`, el mock aprobado por el usuario, y con los tokens de `01-design-direction.md`.
3. Se pasan el *AI slop test* y el modo audit de `impeccable` sobre las capturas.
4. Las capturas se guardan en `docs/app-factory/capturas/T<n>-<pantalla>-<ancho>.png` y se citan en la revisión.
