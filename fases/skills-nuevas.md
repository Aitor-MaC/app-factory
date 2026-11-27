# Skills nuevas (búsqueda, instalación segura y uso)
Una skill de terceros es código e instrucciones que van a ejecutar tus agentes: **se revisa antes de instalarla**. Recomendado: escanearla con [SkillSpector](https://github.com/NVIDIA/skillspector) y no instalar si tiene hallazgos CRITICAL o HIGH sin revisar; mejor desde un espejo propio que desde el repo original. Si el usuario tiene una herramienta propia para esto (por ejemplo una skill de sincronización), úsala.

1. **Buscar** (en segundo plano, en cuanto la entrevista tenga los requisitos): lanza `agents/skill-scout.md` (`AF <slug> F1b skill-scout`, modelo `sonnet`), con salida `skills-propuestas.md`.
   - Pásale el inventario de lo que ya está instalado: las carpetas de `~/.claude/skills` y la lista de skills de tu sesión, incluidas las de plugins.
   - Si el proyecto es pequeño y su stack ya está cubierto, omite este paso.
2. **Aprobar**: las propuestas se aprueban en la puerta de arranque, en una sola pregunta de selección múltiple.
3. **Instalar** cada skill aprobada:
   - clónala en una carpeta temporal y escanéala (`skillspector scan <carpeta> --format json`);
   - lee tú su `SKILL.md` y sus scripts buscando lo que un escáner no ve: instrucciones ocultas, envío de datos, descargas;
   - si hay hallazgos graves sin explicar, no se instala y queda anotado. Si está limpia, cópiala a `~/.claude/skills/<n>`.
4. **Auditar**: lanza `agents/skill-auditor.md` (`AF <slug> F1b skill-auditor`, modelo `opus`) por cada skill instalada, con salida `skills-auditoria/<n>.md`. Si el veredicto es `RECHAZADO`, desinstálala: borra `~/.claude/skills/<n>` y, si había una versión anterior, restáurala desde tu copia de seguridad.
5. **Guardar**: si el usuario versiona sus skills en un repositorio (`AF_SKILLS_REPO`), haz commit y `git push` de las nuevas. En Xcode, copia también cada skill aprobada a la carpeta de skills de Xcode.
6. **Usar**: anota en `docs/app-factory/skills.md` cada skill con su ruta absoluta, para qué sirve y qué roles la usan.
   - El planner asigna skills a cada ficha (campo **Skills**).
   - Pasa la ruta del `SKILL.md` en el prompt del agente: "lee `<ruta>/SKILL.md` y aplícalo". Una skill recién instalada no se puede cargar con la herramienta Skill hasta reiniciar la sesión, pero leyendo el archivo funciona igual.
7. **A mitad del proyecto**: si un agente informa de que le falta una capacidad, actúa según la política aprobada en el arranque:
   - `preguntar`: en modo autónomo queda pendiente;
   - `automática`: buscar, instalar, auditar y usar como arriba, máximo 2 por proyecto;
   - `no`: no se instala nada.
