# Puerta de arranque

Es la **última interacción obligatoria** con el usuario. Después, el proyecto llega solo hasta el final, despliegue incluido, sin depender de que esté delante. Aquí se pregunta, se verifica y se autoriza todo lo que hará falta más adelante.

Guarda las respuestas en `docs/app-factory/00b-arranque.md`. Nunca escribas ahí secretos, solo los nombres de las variables.

## 1. Preguntas
Haz una sola ronda, con AskUserQuestion. Si hacen falta más de 4 preguntas, usa dos llamadas seguidas.

1. **Modo**:
   - `Autónomo`: no se te vuelve a preguntar; el orquestador decide según la política del apartado 4. Es la opción recomendada si vas a estar fuera.
   - `Con puertas`: se te pide aprobar el plan y resolver los conflictos.
2. **Datos del destino**: el destino ya está en `00-brief.md`. Pregunta solo los datos necesarios para ese destino (apartado 2).
3. **Qué hacer al terminar**:
   - con el despliegue: `desplegar` o `dejarlo listo sin desplegar`;
   - con el repositorio git remoto (GitHub, GitLab, Gitea…): `subir privado`, `subir público` o `no subir`.
4. **Paralelismo**: cuántas tareas de desarrollo pueden ir a la vez: 3, 4 (recomendado) o 6. Más tareas a la vez acaban antes, pero cargan más el equipo, porque cada worktree compila y ejecuta tests, y llegan antes al límite de uso de la cuenta.
5. **Techo de tokens del proyecto**: 1,5 veces la estimación, 2 veces, o sin techo. La estimación se calcula después del plan como la suma de `BUDGETS` de cada agente previsto.
6. **Credenciales y servicios externos** que la app necesita, según `02-requirements.md`:
   - Crea `.env.example` con los nombres de las variables.
   - Pide al usuario que rellene `.env` ahora. Comprueba que cada nombre tiene un valor sin imprimir ninguno, por ejemplo con `grep -c '^NOMBRE=.\+' .env`.
   - Comprueba que `.env` está en `.gitignore`.
7. **Skills nuevas**:
   - Selección múltiple con los candidatos de `skills-propuestas.md`, mostrando para cada uno su hueco, su autor y si trae scripts. Todos pasarán por el escaneo y la auditoría.
   - La política para el resto del proyecto: `preguntar`, `automática si pasa escaneo y auditoría` (máximo 2) o `no instalar más`.
8. **Prioridades del proyecto, para decidir dónde va Opus**: propón tú lo que es clave según el brief y los requisitos, y que el usuario lo confirme o lo cambie. Ejemplos:
   - web, landing, portfolio o app de consumo → **lo visual**: `área:ui -> opus` y `rol:ui-researcher -> opus`;
   - pagos, fintech o datos sensibles → **la lógica y la seguridad**: `área:datos -> opus` y que las tareas de dinero se marquen como críticas;
   - API o servicio interno → **el backend**: suele bastar con la tabla por defecto.
   Escribe las reglas aceptadas en `docs/app-factory/modelos.md`. En modo autónomo, si el usuario no responde a esto, aplica tu propuesta.
9. **Pruebas de red team (opcional), solo si la app tiene web, API o servicio en red**: ¿quieres que, al final, un agente ataque la app en local o en staging para encontrar fallos explotables antes de entregarla (IDOR, lógica de negocio, inyecciones, SSRF, subida de archivos, sesión…)? Si acepta, fija el objetivo exacto (URL local o de staging; nunca producción salvo que lo autorice aquí por escrito) y guárdalo en `00b-arranque.md`. Los hallazgos confirmados se corrigen por el carril medio antes de entregar. Detalle en `fases/redteam.md`. En modo autónomo, por defecto **no** se hace salvo que el usuario lo marque: ataca solo con permiso explícito.
10. **Aprobación visual (obligatoria, también en modo autónomo):**
   - Pídele al usuario que abra `docs/app-factory/01-mock.html` en el navegador. Enséñale también la Design Read, los diales y los momentos firma en 5 líneas.
   - Pregúntale si lo aprueba o qué cambiaría. Si pide cambios, el ui-researcher hace **una** ronda de ajuste con esa respuesta antes del plan.
   - Es la única forma de detectar a tiempo que algo "parece hecho por IA": rehacerlo al final cuesta muchos más tokens.
   - Si el ui-researcher aún no ha terminado, espera: esta pregunta no se salta.

## 2. Verificaciones (las ejecutas tú antes de soltar al usuario)
Enséñale una tabla con el resultado `OK` o `FALLA` de cada comprobación. Todo lo que falle se resuelve **ahora**, con él delante.

| Qué | Cómo comprobarlo |
|---|---|
| Herramientas del stack | `git --version` y el runtime: `node -v`/`npm -v`, `python3 --version`/`uv --version`, `xcodebuild -version`. |
| Codex (opcional) | `codex login status`. Si responde con sesión iniciada, 1 de cada 3 agentes va a Codex (reparto 2:1, tabla de `SKILL.md`). Si no, todo va con Claude; no es un fallo. |
| Semgrep (opcional) | `semgrep --version`. Si falta, propón instalarlo ahora (`pipx install semgrep` o `brew install semgrep`) o seguir sin él. |
| Credencial del repositorio (si se va a subir) | `GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true git ls-remote <url del remoto>` (o `gh auth status` en GitHub), redirigiendo la salida a `/dev/null`. Sirve el código de salida; **nunca** muestres el token. |
| **Vercel** | `vercel whoami` responde (sesión iniciada) o existe `VERCEL_TOKEN` en `.env`. Pregunta también el equipo o scope, el nombre del proyecto y si va a producción o a preview. |
| **Raspberry Pi / servidor** | `ssh -o BatchMode=yes -o ConnectTimeout=5 <usuario>@<host> 'uname -m; head -2 /etc/os-release; df -h / \| tail -1; sudo -n true && echo SUDO_OK'`. La arquitectura (`aarch64` o `armv7l`) define cómo se compila. Pregunta también el puerto, cómo se ejecuta (`systemd` o `docker compose`) y si la app se expone en la red local o en Internet. |
| **Servidor con Docker** | La comprobación SSH anterior, más `docker version` y `docker compose version` en el destino. |
| **Hostinger** | Que las herramientas MCP de Hostinger están disponibles. Confirma el dominio exacto y si ya tiene contenido, porque desplegar lo sobrescribe. |
| **App Store / TestFlight** | El equipo de firma en Xcode. Para subir sin el usuario hace falta una clave de API de App Store Connect en `.env`. Si no la hay, el resultado será un `.xcarchive` listo para subir a mano. |

## 3. Permisos (una sola aprobación)
Prepara la lista según el stack y el destino y enséñasela al usuario. Si la aprueba, **combínala** con lo que ya haya en `<proyecto>/.claude/settings.local.json`, sin borrar nada. Así los agentes no tienen que pedir permiso más adelante.

En Xcode los permisos se gestionan en sus propios ajustes: enséñale la lista para que los configure allí.

```json
{
  "permissions": {
    "defaultMode": "acceptEdits",
    "allow": [
      "Bash(<comando af.py>:*)",
      "Bash(git status:*)", "Bash(git diff:*)", "Bash(git log:*)", "Bash(git show:*)",
      "Bash(git add:*)", "Bash(git commit:*)", "Bash(git branch:*)", "Bash(git checkout:*)",
      "Bash(git switch:*)", "Bash(git merge:*)", "Bash(git worktree:*)", "Bash(git stash:*)",
      "Bash(<tests>:*)", "Bash(<lint>:*)", "Bash(<typecheck>:*)", "Bash(<build>:*)", "Bash(<instalar dependencias>:*)",
      "Bash(semgrep:*)", "Bash(<comando af.py> codex:*)",
      "Bash(<comandos de despliegue del destino: vercel, ssh usuario@host, rsync, scp, docker>:*)",
      "Bash(git push:*)",
      "Bash(skillspector scan:*)",
      "WebSearch", "WebFetch"
    ],
    "deny": [
      "Bash(git push --force:*)", "Bash(git push -f:*)", "Bash(git reset --hard:*)",
      "Bash(rm -rf /:*)", "Bash(rm -rf ~:*)", "Bash(sudo rm:*)",
      "Read(./.env)"
    ]
  }
}
```

- Sustituye `<comando af.py>` por la invocación exacta que darás a los agentes, por ejemplo `python3 /Users/<usuario>/.claude/skills/app-factory/scripts/af.py`.
- Sustituye los demás `<…>` por los comandos reales del plan. Si el plan todavía no existe, usa los del stack elegido.
- **Nunca** pongas `bypassPermissions`. Tampoco autorices `sync.py update ... --force`: saltarse el escaneo siempre requiere al usuario.
- En Windows el ejecutable es `python`, no `python3`.
- Si el plan añade comandos nuevos después, en modo autónomo los agentes buscan alternativas dentro de la lista (`progress.md`). Solo si no hay ninguna, la acción queda pendiente para el final.

## 4. Política del modo autónomo
El orquestador decide sin preguntar y apunta cada decisión en `docs/app-factory/decisiones.md`, con la fecha, la situación, la opción elegida, la alternativa descartada y el motivo.

| Situación | Qué hace el orquestador |
|---|---|
| Los dos arquitectos aprueban el plan | El plan queda aprobado. El usuario lo verá en el resumen final. |
| Los arquitectos no se ponen de acuerdo tras 3 rondas | Elige la opción más segura y, a igualdad, la más simple. |
| Una tarea sigue bloqueada tras 3 ciclos de revisión | La marca como `BLOQUEADA` y sigue con las tareas que no dependen de ella. Si bloquea todo lo que queda, para en un punto estable y avisa. |
| Un agente pide una segunda ampliación de presupuesto | La concede si el total del proyecto sigue por debajo del techo. Si lo superaría, para en un punto estable y avisa. |
| Aparece un requisito ambiguo | Toma la interpretación más conservadora. Nunca añade funcionalidades. |
| Hace falta un comando que no está autorizado | Busca una alternativa autorizada. Si no la hay, lo deja pendiente en `decisiones.md` y sigue. |
| Falla el despliegue | Vuelve a la versión anterior. Como máximo hace 2 intentos y después avisa. |

**Nunca se hace sin aprobación explícita**, ni siquiera en modo autónomo: gastar dinero (planes de pago, dominios), cambiar DNS, exponer un puerto a Internet, publicar en tiendas, borrar datos fuera del proyecto o reescribir el historial de git. Si el usuario quiere alguna de estas cosas, se aprueba aquí, en la puerta de arranque, y se anota en `00b-arranque.md`.

## 5. Avisos al usuario
Carga PushNotification con ToolSearch, si está disponible. Úsala solo en tres casos: al terminar, al quedar bloqueado y al llegar al techo de tokens. Si no está disponible, el aviso queda en el resumen final.
