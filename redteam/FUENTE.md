# Skills de pruebas de seguridad (subconjunto, uso opcional)

Subconjunto de **Claude-BugHunter** de Sachin Sharma, usado solo en la fase opcional de red team de app-factory (ver `fases/redteam.md`). Son material de referencia en markdown; no traen código ejecutable, ni el motor, ni el instalador del proyecto original.

- Origen: https://github.com/elementalsouls/Claude-BugHunter
- Commit: 9b7fc8dcf599a48f5f986971fdc62146a7f5a431
- Licencia del contenido de las skills: **CC BY 4.0** (atribución a Sachin Sharma). Código del proyecto: MIT (no incluido aquí).
- Escaneado con SkillSpector (estático). Los hallazgos están en el texto de las skills (payloads de ataque como material de estudio), no en código. No se instaló su `install.sh` (modifica `.bashrc`) ni su instalador de skills de la comunidad (clona otro repo de GitHub).

## Qué se incluye
39 skills de clases de vulnerabilidad web y de API (hunt-*), más `triage-validation`, `security-arsenal` y `evidence-hygiene`.
No se incluyen las de ataque a terceros (M365, Okta, VPN, vCenter, APK/iOS, OSINT) ni las de informes para plataformas de recompensas.

## Actualizar
Clonar el repositorio de origen en el commit que se quiera, escanearlo y revisarlo, y volver a copiar el subconjunto. No se instala como skills sueltas: viven aquí dentro para no cargarse en cada sesión.
