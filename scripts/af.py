#!/usr/bin/env python3
"""Tablero multi-proyecto y análisis de tokens de app-factory.

Uso:
  af.py register <slug> <ruta> ["nombre"] registra un proyecto (el nombre es el que se ve en el panel)
  af.py status                             estado de todos los proyectos
  af.py tokens [slug]                      consumo de tokens por rol y tarea
  af.py budget <slug> [--alertas]          consumo de cada agente frente a su presupuesto
  af.py log <progress.log> <tarea> <agente> <estado> <qué> <restante>   añade una línea con la hora
  af.py estado <slug> [--max N]            fase, estado de cada tarea y tareas listas para lanzar en paralelo
  af.py calibrar                           recalcula los presupuestos con el consumo real medido
  af.py olas <slug> [--max N]              oleadas del plan, ruta crítica y si el plan es demasiado secuencial
  af.py panel [puerto]                     panel visual en http://127.0.0.1:47321 (solo este equipo)
  af.py publicar [host-ssh] [segundos]     envía los datos del panel a otro equipo (ver panel-remoto.json)
  af.py vigilar                            solo los problemas de todos los proyectos ("OK" si no hay ninguno)
  af.py mcp [--check] [--copilot] [--visualstudio] [--xcode]  configura o comprueba el MCP de REA (versión fijada)
  af.py captura <url|archivo> [--nombre N] [--out dir] [--anchos 1440,390] [--oscuro]  capturas con Chrome o Edge
  af.py codex <slug> <tarea> <worktree> [--revisar]  la tarea (o su revisión) con Codex; sale 3 sin Codex, 4 sin cupo
  af.py conectar [--check]                 conecta este equipo al portal (clave, alias, hooks)
  af.py autoarranque [--quitar]            el publicador arranca solo al iniciar sesión (Windows y Mac)
  af.py hooks [--ver|--check|--quitar]     hooks de Claude Code que avisan al portal en cada evento (y en Xcode)
  af.py latido                             lo llaman esos hooks: envío inmediato, como mucho cada 10 s
  af.py selftest                           comprobación rápida del script

Los tokens salen de los transcripts de Claude Code (~/.claude/projects/*/<sesión>/subagents).
Solo cuentan los agentes lanzados con description "AF <slug> <tarea> <rol>".
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

# En Xcode, Claude Agent usa CLAUDE_CONFIG_DIR=~/Library/Developer/Xcode/CodingAssistant/ClaudeAgentConfig.
HOME = Path(os.environ.get("AF_HOME") or os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
REAL_HOME = HOME  # selftest cambia HOME: entonces no se leen las carpetas reales
MACHINE = re.sub(r"[^A-Za-z0-9-]+", "-", __import__("socket").gethostname()).strip("-").lower() or "equipo"
KINDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
# Presupuesto por agente, en coste relativo (ver cost()).
# Valores base medidos en 2 proyectos (oct-2026). `af.py calibrar` los sustituye por lo medido en budgets.json.
BUDGETS = {
    "ui-researcher": 550_000, "planner": 600_000, "planner-fichas": 250_000, "diagramador": 300_000, "documentador": 400_000, "checklist": 150_000, "architect-reviewer": 400_000,
    "developer": 800_000, "code-reviewer": 450_000, "security-reviewer": 300_000, "deployer": 300_000,
    "skill-scout": 200_000, "skill-auditor": 150_000,
}


MAX_TASKS = 15  # más tareas = más agentes arrancando; con 4 en paralelo, 10-12 ya llenan las oleadas
CONTEXT_RELAY = 100_000  # medido: el 65 % del gasto es releer contexto; con más contexto, corregir con un agente nuevo y un resumen sale más barato que continuar
ORCH_RELAY = 150_000  # el orquestador necesita más memoria del proyecto; por encima, sesión nueva y "reanuda"
MIN_SAMPLES = 5  # con menos agentes medidos por rol, la mediana no es fiable y se mantiene el valor base


def registry_file():
    return HOME / "app-factory" / "projects.tsv"


def budgets_file():
    return HOME / "app-factory" / "budgets.json"


def load_budgets():
    try:
        BUDGETS.update(json.loads(budgets_file().read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError):
        pass


def calibrated(costs_by_role):
    """Presupuesto = 1,5 x mediana: el aviso del 80 % salta en ~1,2 x lo normal, no en la mitad de los agentes."""
    out = {}
    for role, costs in costs_by_role.items():
        if role in BUDGETS and len(costs) >= MIN_SAMPLES:
            s = sorted(costs)
            median = s[len(s) // 2] if len(s) % 2 else (s[len(s) // 2 - 1] + s[len(s) // 2]) / 2
            out[role] = int(round(1.5 * median, -4))
    return out


def calibrar():
    costs = defaultdict(list)
    for _, _, role, u in collect():
        costs[role].append(cost(u))
    new = calibrated(costs)
    if not new:
        print(f"Aún no hay {MIN_SAMPLES} agentes medidos de ningún rol: se mantienen los presupuestos base.")
        return
    for role, value in sorted(new.items()):
        print(f"{role:<20}{fmt(BUDGETS[role]):>8} -> {fmt(value):<8}({len(costs[role])} agentes medidos)")
    budgets_file().parent.mkdir(parents=True, exist_ok=True)
    budgets_file().write_text(json.dumps(new, indent=2), encoding="utf-8")


def registry_rows():
    """{slug: (ruta, nombre visible)}. Formato: slug<TAB>ruta[<TAB>nombre]; sin nombre se usa el de la carpeta."""
    path = registry_file()
    if not path.exists():
        return {}
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            rows[parts[0]] = (parts[1], parts[2] if len(parts) > 2 and parts[2] else Path(parts[1]).name)
    return rows


def registry():
    return {slug: path for slug, (path, _) in registry_rows().items()}


def project_name(slug):
    return registry_rows().get(slug, (None, slug))[1]


def register(slug, project, name=None):
    if not re.fullmatch(r"[A-Za-z0-9._-]+", slug):
        sys.exit("El slug solo admite letras, números, '.', '_' y '-' (va dentro de la description del agente).")
    rows = registry_rows()
    path = str(Path(project).resolve())
    # al re-registrar sin nombre se conserva el que tuviera
    keep = rows[slug][1] if slug in rows and rows[slug][1] != Path(rows[slug][0]).name else None
    rows[slug] = (path, name or keep or Path(path).name)
    registry_file().parent.mkdir(parents=True, exist_ok=True)
    registry_file().write_text("".join(f"{s}\t{p}\t{n}\n" for s, (p, n) in rows.items()), encoding="utf-8")
    print(f"Registrado {slug} ({rows[slug][1]}) -> {path}")


# $ por millón de tokens: (entrada, salida, lectura de caché). Escritura de caché = 1,25 x entrada. Fuente: claude-api, oct-2026.
# shortcut: Haiku 5.5 no publica lectura de caché en la tabla; se asume 0,1 x entrada. Revisar si cambia la tarifa.
PRICES = [
    ("claude-fable", (10.0, 50.0, 0.25)), ("claude-mythos", (10.0, 50.0, 0.25)),
    ("claude-opus-5-5", (4.0, 20.0, 0.20)), ("claude-opus", (5.0, 25.0, 0.50)),
    ("claude-sonnet-4", (3.0, 15.0, 0.30)), ("claude-sonnet", (2.0, 10.0, 0.20)),
    ("claude-haiku-5-5", (0.10, 0.50, 0.01)), ("claude-haiku", (1.0, 5.0, 0.10)),
]
HAIKU_LONG = (0.50, 2.50, 0.05)  # Haiku 5.5 con prompts de más de 100K tokens


def price(model, prompt_tokens):
    rates = next((r for prefix, r in PRICES if (model or "").startswith(prefix)), PRICES[2][1])  # desconocido: Opus 5.5
    return HAIKU_LONG if (model or "").startswith("claude-haiku-5-5") and prompt_tokens > 100_000 else rates


def usd(model, u):
    prompt = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
    inp, out, read = price(model, prompt)
    return (u.get("input_tokens", 0) * inp + 1.25 * inp * u.get("cache_creation_input_tokens", 0)
            + read * u.get("cache_read_input_tokens", 0) + out * u.get("output_tokens", 0)) / 1e6


def usage(jsonl):
    # Claude Code escribe una línea por bloque de contenido con el mismo usage: se deduplica por id de mensaje.
    # mtime: el transcript se escribe en cada paso del agente; es la señal fiable de si sigue vivo
    seen = set()
    total = {**dict.fromkeys(KINDS, 0), "usd": 0.0, "model": None, "mtime": Path(jsonl).stat().st_mtime,
             "last_tool": None, "last_cmd": "",  # qué hizo por última vez: lo usa la animación del panel
             "ended": False,  # True si su último turno terminó (end_turn): ya no está trabajando aunque el archivo cambie
             "ctx": 0}  # contexto del último turno: lo que relee en cada paso; por encima de CONTEXT_RELAY, mejor un relevo
    with open(jsonl, encoding="utf-8") as f:
        for line in f:
            try:
                rec = json.loads(line)
                msg = rec.get("message")
            except json.JSONDecodeError:
                continue  # última línea a medio escribir si el agente sigue activo
            if "start" not in total and rec.get("timestamp"):  # cuándo arrancó: para estimar sin log (agentes sin AF)
                try:
                    total["start"] = datetime.fromisoformat(rec["timestamp"].replace("Z", "+00:00")).timestamp()
                except ValueError:
                    pass
            if isinstance(msg, dict) and msg.get("role") == "user":
                total["ended"] = False  # resultado de herramienta o mensaje nuevo (SendMessage): vuelve a trabajar
            elif isinstance(msg, dict) and msg.get("role") == "assistant":
                if msg.get("stop_reason") == "tool_use":
                    total["ended"] = False
                elif msg.get("stop_reason") in ("end_turn", "stop_sequence", "max_tokens", "refusal"):
                    total["ended"] = True
            # antes de deduplicar: cada bloque de contenido llega en su propia línea con el mismo id
            if isinstance(msg, dict) and msg.get("role") == "assistant" and isinstance(msg.get("content"), list):
                for block in msg["content"]:
                    if isinstance(block, dict) and block.get("type") == "tool_use":
                        cmd = (block.get("input") or {}).get("command")
                        total["last_tool"], total["last_cmd"] = block.get("name"), (cmd or "")[:200]
                    elif isinstance(block, dict) and block.get("type") == "text" and block.get("text", "").strip():
                        total["last_tool"], total["last_cmd"] = None, ""  # escribiendo su respuesta: pensando
            if not isinstance(msg, dict) or not msg.get("usage"):
                continue
            if msg.get("id"):
                if msg["id"] in seen:
                    continue
                seen.add(msg["id"])
            for k in KINDS:
                total[k] += msg["usage"].get(k) or 0
            total["usd"] += usd(msg.get("model"), msg["usage"])
            total["model"] = msg.get("model") or total["model"]
            total["ctx"] = sum(msg["usage"].get(k) or 0 for k in KINDS[:3])  # entrada + caché escrita + caché leída
    return total


def codex_usage(path):
    """Eventos de `codex exec --json`: cada turn.completed trae los tokens de ese turno (es otro cupo: el de ChatGPT)."""
    total = {**dict.fromkeys(KINDS, 0), "usd": 0.0, "model": "codex", "engine": "codex", "mtime": path.stat().st_mtime,
             "last_tool": None, "last_cmd": "", "ended": False, "ctx": 0}
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = ev.get("item") or {}
        if ev.get("type") == "turn.completed":
            u = ev.get("usage") or {}
            cached = u.get("cached_input_tokens") or 0
            total["input_tokens"] += (u.get("input_tokens") or 0) - cached
            total["cache_read_input_tokens"] += cached
            total["output_tokens"] += (u.get("output_tokens") or 0) + (u.get("reasoning_output_tokens") or 0)
            total["ctx"] = u.get("input_tokens") or 0
        elif ev.get("type") == "item.started" and item.get("type") == "command_execution":
            total["last_tool"], total["last_cmd"] = "Bash", item.get("command") or ""
        elif ev.get("type") == "item.started" and item.get("type") == "file_change":
            total["last_tool"] = "Edit"
        total["ended"] = ev.get("type") in ("turn.completed", "turn.failed", "error")
    return total


FREE_WINDOW_H = 12  # un proyecto que no es de app-factory sale en el panel si tuvo agentes en estas horas


def norm_path(path):
    return os.path.normcase(os.path.normpath(str(path)))


def free_slug(cwd):
    name = re.split(r"[\\/]", cwd.rstrip("\\/"))[-1]  # vale para rutas de Windows aunque se lea en Mac o Linux
    return "libre-" + (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "raiz")


def transcript_cwd(jsonl):
    """La carpeta de trabajo de la sesión: Claude Code la escribe en las primeras líneas del transcript."""
    with open(jsonl, encoding="utf-8", errors="ignore") as f:
        for _, line in zip(range(20), f):
            m = re.search(r'"cwd":\s*"((?:[^"\\]|\\.)*)"', line)
            if m:
                return json.loads(f'"{m[1]}"')
    return None


def transcript_roots():
    """Dónde guarda Claude Code las sesiones. En Mac, Claude dentro de Xcode usa su propia carpeta de configuración:
    se leen las dos para que el panel vea también los agentes de Xcode. Con AF_HOME o en pruebas, solo HOME."""
    roots = [HOME / "projects"]
    if HOME == REAL_HOME and not os.environ.get("AF_HOME"):
        roots.append(Path.home() / ".claude" / "projects")
        roots += Path.home().glob("Library/Developer/Xcode/CodingAssistant/*/projects")
    seen, out = set(), []
    for root in roots:
        key = norm_path(root)
        if root.is_dir() and key not in seen:
            seen.add(key)
            out.append(root)
    return out


def collect():
    """Devuelve filas (slug, tarea, rol, usage). El orquestador es la sesión principal que lanzó agentes AF."""
    rows, sessions, untagged = [], {}, []
    for meta in (m for root in transcript_roots() for m in root.glob("*/*/subagents/*.meta.json")):
        try:
            parts = json.loads(meta.read_text(encoding="utf-8")).get("description", "").split()
        except (OSError, json.JSONDecodeError):
            continue
        jsonl = meta.with_name(meta.name.replace(".meta.json", ".jsonl"))
        if len(parts) < 4 or parts[0] != "AF":
            untagged.append((meta.parent.parent, parts, jsonl))
            continue
        slug, task, role = parts[1:4]
        if jsonl.exists():
            rows.append((slug, task, role, usage(jsonl)))
        sessions.setdefault(meta.parent.parent, slug)
    # Sesiones sin agentes AF pero con agentes recientes: se muestran igual, agrupadas por su carpeta de trabajo.
    # Si la carpeta es la de un proyecto registrado, son de ese proyecto; si no, es un proyecto "libre".
    by_path = {norm_path(path): slug for slug, path in registry().items()}
    recent = time.time() - FREE_WINDOW_H * 3600
    free, free_cwd = {}, {}
    for session_dir, parts, jsonl in untagged:
        if session_dir not in sessions and session_dir not in free and jsonl.exists() and jsonl.stat().st_mtime > recent:
            cwd = transcript_cwd(jsonl)
            if cwd:
                free[session_dir] = by_path.get(norm_path(cwd)) or free_slug(cwd)
                free_cwd.setdefault(free[session_dir], cwd)
    for session_dir, slug in free.items():
        sessions[session_dir] = slug
    # un orquestador que lanza agentes sin la etiqueta AF (caso real: rediseño "R1: iconos") sigue siendo del proyecto
    for session_dir, parts, jsonl in untagged:
        if session_dir in sessions and parts and jsonl.exists():
            tid = re.fullmatch(r"([A-Z]+\d+[a-z]?):?", parts[0])
            task, role = (tid[1], " ".join(parts[1:])) if tid and len(parts) > 1 else ("-", " ".join(parts))
            slug = sessions[session_dir]
            extra = {"untagged": True, "free": slug not in by_path.values(), "cwd": free_cwd.get(slug)}
            rows.append((slug, task, role, {**usage(jsonl), **extra}))
    for session_dir, slug in sessions.items():
        main = session_dir.parent / f"{session_dir.name}.jsonl"
        if main.exists():
            rows.append((slug, "-", "orquestador", {**usage(main), "free": slug not in by_path.values(), "cwd": free_cwd.get(slug)}))
    for slug, project in registry().items():  # tareas hechas con `af.py codex`: sus eventos quedan en el proyecto
        for events in (Path(project) / "docs" / "app-factory" / "codex").glob("*.jsonl"):
            task, rev = (events.stem[:-4], True) if events.stem.endswith("-rev") else (events.stem, False)
            u = codex_usage(events)
            rows.append((slug, task, "codex-reviewer" if rev else "codex", {**u, "model": "codex-alto"} if rev else u))
    return rows


def cost(u):
    # Coste relativo en "tokens de entrada": escritura de caché 1.25x, lectura 0.1x, salida 5x.
    return (u["input_tokens"] + 1.25 * u["cache_creation_input_tokens"]
            + 0.1 * u["cache_read_input_tokens"] + 5 * u["output_tokens"])


def fmt(n):
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.0f}k" if n >= 1e3 else f"{n:.0f}"


def tokens(slug=None):
    rows = [r for r in collect() if slug in (None, r[0])]
    if not rows:
        print("No hay agentes etiquetados 'AF <slug> <tarea> <rol>'" + (f" para {slug}." if slug else "."))
        return
    by_role = defaultdict(lambda: defaultdict(float))
    by_task, runs = defaultdict(float), defaultdict(int)
    by_model = defaultdict(lambda: [0, 0.0])
    for s, task, role, u in rows:
        for k in KINDS:
            by_role[role][k] += u[k]
        by_role[role]["coste"] += cost(u)
        by_role[role]["usd"] += u.get("usd", 0)
        by_role[role]["agentes"] += 1
        by_model[u.get("model") or "?"][0] += 1
        by_model[u.get("model") or "?"][1] += u.get("usd", 0)
        if task != "-":
            by_task[f"{s} {task}"] += cost(u)
            runs[(s, task, role)] += 1
    total = sum(r["coste"] for r in by_role.values())

    dollars = sum(r["usd"] for r in by_role.values())
    print(f"\nConsumo{' de ' + slug if slug else ''}: ~${dollars:,.2f} a precio de API "
          f"(coste relativo {fmt(total)} en tokens de entrada)\n")
    print(f"{'rol':<20}{'agentes':>8}{'entrada':>9}{'escr.cache':>11}{'lect.cache':>11}{'salida':>9}{'USD':>10}{'%':>6}")
    for role, r in sorted(by_role.items(), key=lambda x: -x[1]["usd"]):
        print(f"{role:<20}{r['agentes']:>8.0f}{fmt(r['input_tokens']):>9}{fmt(r['cache_creation_input_tokens']):>11}"
              f"{fmt(r['cache_read_input_tokens']):>11}{fmt(r['output_tokens']):>9}{r['usd']:>10.2f}"
              f"{100 * r['usd'] / (dollars or 1):>5.0f}%")
    print("\nPor modelo:")
    for model, (n, d) in sorted(by_model.items(), key=lambda x: -x[1][1]):
        print(f"  {model:<24}{n:>4} agentes  ${d:>9.2f}")

    if by_task:
        print("\nTareas más caras:")
        for task, c in sorted(by_task.items(), key=lambda x: -x[1])[:5]:
            print(f"  {task:<24}{fmt(c):>9}")

    tips = []
    for role, r in by_role.items():
        if role == "orquestador" and r["usd"] / (dollars or 1) > 0.3:
            tips.append(f"El orquestador es el {100 * r['usd'] / dollars:.0f}% del gasto: su contexto crece sin parar. "
                        "Abre una sesión nueva y di 'reanuda <proyecto>': el estado está en disco.")
        elif r["usd"] / (dollars or 1) > 0.4:
            tips.append(f"'{role}' es el {100 * r['usd'] / dollars:.0f}% del gasto: revisa qué lee, qué skills carga y su modelo.")
    avg = total / sum(r["agentes"] for r in by_role.values())
    for role, r in by_role.items():
        if role != "orquestador" and r["coste"] / r["agentes"] > 2 * avg:
            tips.append(f"Cada '{role}' cuesta más de 2x la media: contexto grande, prueba un modelo más barato o tareas más pequeñas.")
    for (s, task, role), n in runs.items():
        if n > 1:
            tips.append(f"{s} {task} lanzó {n} agentes '{role}': continúa el mismo con SendMessage en las correcciones.")
    print("\nRecomendaciones:" if tips else "\nSin señales claras de desperdicio.")
    for tip in tips:
        print(f"  - {tip}")


def amount(text):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([kKmM]?)", text.strip())
    return float(m[1]) * {"": 1, "k": 1e3, "m": 1e6}[m[2].lower()] if m else None


def granted(slug):
    """Presupuestos ampliados por el orquestador: líneas PRESUPUESTO del log. Vale la última por (tarea, rol)."""
    project = registry().get(slug)
    log = Path(project) / "docs" / "app-factory" / "progress.log" if project else None
    if not log or not log.exists():
        return {}
    return {(e["tarea"], e["agente"]): amount(e["restante"])
            for e in parse_log(log) if e["estado"] == "PRESUPUESTO" and amount(e["restante"])}


def budget(slug, *flags):
    only_alerts = "--alertas" in flags
    rows = [r for r in collect() if r[0] == slug and r[2] in BUDGETS]
    if not rows and not only_alerts:
        print(f"No hay agentes de {slug} con presupuesto.")
    extra = granted(slug)
    project = registry().get(slug)
    log_path = Path(project) / "docs" / "app-factory" / "progress.log" if project else None
    last_state = {(e["tarea"], e["agente"]): e["estado"] for e in (parse_log(log_path) if log_path and log_path.exists() else [])}
    for _, task, role, u in rows:
        limit = extra.get((task, role), BUDGETS[role])
        pct = 100 * cost(u) / limit
        # un agente que ya escribió FIN no puede ahorrar nada: avisarle solo gasta tokens del orquestador
        if only_alerts and (pct < 80 or last_state.get((task, role)) == "FIN"):
            continue
        mark = "SUPERADO" if pct >= 100 else "AVISO" if pct >= 80 else "ok"
        note = " (ampliado)" if (task, role) in extra else ""
        relay = "  -> RELEVO en la próxima corrección" if u.get("ctx", 0) > CONTEXT_RELAY else ""
        print(f"{mark:<9}{task:<6}{role:<20}{fmt(cost(u)):>7} / {fmt(limit):<6}{pct:>5.0f}%{note}  contexto {fmt(u.get('ctx', 0))}{relay}")
    orq = max((u for s, _, r, u in collect() if s == slug and r == "orquestador"), key=lambda u: u["mtime"], default=None)
    if orq and not only_alerts:  # la sesión más reciente del proyecto
        new = "  -> sesión nueva y 'reanuda'" if orq.get("ctx", 0) > ORCH_RELAY else ""
        print(f"orquestador: contexto {fmt(orq.get('ctx', 0))}{new}")


def log(path, *fields):
    # Un único comando fijo para escribir en el log: se puede preautorizar y evita "echo $(date) >>", que pide permiso.
    if len(fields) != 5:
        sys.exit("Uso: af.py log <progress.log> <tarea> <agente> <estado> <qué> <restante>")
    clean = [" ".join(f.replace("|", "/").split()) for f in fields]  # "|" y saltos de línea romperían el formato
    p = Path(path)
    # si una línea escrita a mano no terminó en salto de línea, la nueva se pegaría a ella
    lead = "\n" if p.exists() and p.stat().st_size and not p.read_bytes().endswith(b"\n") else ""
    with open(p, "a", encoding="utf-8") as f:
        f.write(lead + " | ".join([datetime.now().strftime("%Y-%m-%dT%H:%M:%S"), *clean]) + "\n")


DONE_SYNONYMS = {"FIN", "HECHO", "LISTO", "TERMINADO", "ENTREGADO", "COMPLETADO"}  # vistos en logs reales


def parse_log(path):
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        f = [x.strip() for x in line.split("|")]
        if len(f) == 6:
            e = dict(zip(("hora", "tarea", "agente", "estado", "que", "restante"), f))
            if e["estado"].upper() in DONE_SYNONYMS:
                e["estado"] = "FIN"
            entries.append(e)
    return entries


DEPS = re.compile(r"^\W*(?:dependencias|depende de|depends on)\W*:\W*(.*)$", re.I | re.M)
FILES = re.compile(r"^\W*archivos[\s*]*:[\s*]*(.*)$", re.I | re.M)  # sin \W tras ":", que se comería la primera `
SECURITY = re.compile(r"\bseguridad\W{0,4}:\W{0,4}(s[ií]|no)\b", re.I)
CRITICAL = re.compile(r"\bcr[ií]tica\W{0,4}:\W{0,4}(s[ií]|no)\b", re.I)  # sí: el developer va directo con Opus
AREA = re.compile(r"^\W*[áa]rea\W*:\W*([\wáéíóú-]+)", re.I | re.M)
# docs/app-factory/modelos.md: "- T12 -> opus", "- área:ui -> opus", "- crítica -> opus", "- rol:code-reviewer -> sonnet"
RULE = re.compile(r"^\s*-\s*([^\s>-][^\s]*)\s*-+>\s*(opus|sonnet|haiku|fable|codex-alto|codex)\b", re.I | re.M)


def model_rules(docs):
    path = docs / "modelos.md"
    if not path.exists():
        return {}
    norm = lambda s: s.lower().replace("á", "a").replace("í", "i")
    return {norm(sel): model.lower() for sel, model in RULE.findall(path.read_text(encoding="utf-8", errors="ignore"))}


def codex_turn(tid):
    return int(re.sub(r"\D", "", tid) or 0) % 3


def dev_model(tid, t, rules, codex=None):
    """Prioridad: regla de la tarea > regla del área > tarea crítica > UI (opus: lo visual premium lo pide) >
    codex si está instalado (otro cupo) > sonnet. `rol:developer -> sonnet` apaga Codex."""
    for key in (tid.lower(), f"area:{t.get('area')}" if t.get("area") else None):
        if key and key in rules:
            return rules[key]
    if t.get("critical"):
        return rules.get("critica", "opus")
    if t.get("area") == "ui":
        return "opus"
    # con seguridad también: la escribe Codex, pero la revisa siempre Opus con las skills de seguridad (review_model).
    # Medido: los planes marcan seguridad en el 50-95 % de las tareas; excluirlas dejaba a Codex sin trabajo.
    codex = shutil.which("codex") if codex is None else codex
    # Reparto 2:1 contado en agentes (cada tarea lleva autor y revisor): de cada 3 tareas, 2 cruzadas y 1 solo Claude.
    turn = codex_turn(tid)
    writes = turn != 0 if t.get("security") else turn == 1  # con seguridad revisa siempre Opus: Codex solo puede escribir
    return rules.get("rol:developer", "codex" if codex and writes else "sonnet")


def review_model(tid, t, rules, codex=None):
    """Revisión cruzada: lo que escribe Claude lo revisa Codex alto (gpt-6-astra) y al revés, Opus.
    UI y seguridad, siempre Opus: necesitan las capturas y las skills de Claude (impeccable, differential-review)."""
    if "rol:code-reviewer" in rules:
        return rules["rol:code-reviewer"]
    codex = shutil.which("codex") if codex is None else codex
    if not codex or t.get("area") == "ui" or t.get("security", True) or dev_model(tid, t, rules, codex) == "codex":
        return "opus"
    return "codex-alto" if t.get("critical") or codex_turn(tid) else "opus"  # turno 0: tarea solo de Claude, salvo críticas
PHASES = [
    ("00-brief.md", "F0 brief"), ("02-requirements.md", "F1 entrevista"), ("00b-arranque.md", "F1b arranque"),
    ("03-plan.md", "F2 plan"), ("arquitectura", "F3 revisión de arquitectura"), ("tareas", "F4 desarrollo"),
    ("05-summary.md", "F5 cierre"), ("06-deploy.md", "F6 despliegue"),
]


def verdict(path):
    """Último veredicto del archivo: las correcciones reescriben la misma revisión."""
    if not path.exists():
        return None
    found = re.findall(r"VEREDICTO\W*(APROBADO|CAMBIOS REQUERIDOS|RECHAZADO)", path.read_text(encoding="utf-8", errors="ignore"))
    return found[-1] if found else None


MINUTES = re.compile(r"estimaci[óo]n[^\n]*?total\W*?(\d+)", re.I)
MINUTES_ANY = re.compile(r"estimaci[óo]n[^\n\d]*(\d+)", re.I)


def plan_waves(cards):
    """cards: {tid: {"deps": [...], "minutes": int|None}}. Devuelve (olas, minutos de la ruta crítica, cadena crítica).

    Una tarea va en la ola siguiente a la de su dependencia más tardía. La ruta crítica pondera por minutos
    (30 si la ficha no estima). Las dependencias a tareas sin ficha cuentan como ya hechas."""
    level, crit, prev = {}, {}, {}

    def visit(tid, stack=()):
        if tid in level:
            return
        if tid in stack:
            raise ValueError(f"dependencia circular: {' -> '.join(stack + (tid,))}")
        deps = [d for d in (cards[tid]["deps"] or []) if d in cards]
        for d in deps:
            visit(d, stack + (tid,))
        level[tid] = 1 + max((level[d] for d in deps), default=0)
        best = max(deps, key=lambda d: crit[d], default=None)
        crit[tid] = (cards[tid]["minutes"] or 30) + (crit[best] if best else 0)
        prev[tid] = best

    for tid in cards:
        visit(tid)
    waves = defaultdict(list)
    for tid in sorted(cards, key=tid_key):
        waves[level[tid]].append(tid)
    end = max(crit, key=crit.get) if crit else None
    chain = []
    while end:
        chain.append(end)
        end = prev[end]
    return [waves[k] for k in sorted(waves)], (max(crit.values()) if crit else 0), chain[::-1]


def olas(slug, *flags):
    project = registry().get(slug) or sys.exit(f"Proyecto {slug} no registrado. Usa: af.py register {slug} <ruta>")
    n = int(flags[flags.index("--max") + 1]) if "--max" in flags else 4
    cards = {p.stem: read_card(p) for p in (Path(project) / "docs" / "app-factory" / "tareas").glob("T*.md")}
    if not cards:
        sys.exit("El plan no tiene fichas en tareas/: no se pueden calcular las oleadas.")
    try:
        waves, crit_min, chain = plan_waves(cards)
    except ValueError as e:
        sys.exit(f"ERROR en el plan: {e}")
    minutes = {t: c["minutes"] or 30 for t, c in cards.items()}
    total = sum(minutes.values())
    print(f"== Oleadas de {slug}: {len(cards)} tareas, ~{total} min de trabajo en total")
    for i, wave in enumerate(waves, 1):
        print(f"   Ola {i:>2} ({len(wave)} tareas, ~{max(minutes[t] for t in wave)} min): {' '.join(wave)}")
        median = sorted(minutes[t] for t in wave)[len(wave) // 2]
        long_ones = [t for t in wave if len(wave) > 1 and minutes[t] > 2 * median]
        if long_ones:
            print(f"           desequilibrio: {' '.join(long_ones)} dura más del doble que el resto de su ola; conviene partirla")
    pct = 100 * crit_min / total if total else 0
    ideal = max(crit_min, total / n)
    verdict_txt = "OK" if pct <= 40 else "REVISAR" if pct <= 60 else "DEMASIADO SECUENCIAL"
    print(f"   Ancho medio: {len(cards) / len(waves):.1f} tareas por ola (paralelismo acordado: {n})")
    print(f"   Ruta crítica: ~{crit_min} min = {pct:.0f} % del total  ->  {verdict_txt} (objetivo <= 40 %)")
    print(f"   Cadena crítica: {' -> '.join(chain)}")
    print(f"   Duración estimada con {n} en paralelo: ~{ideal:.0f} min (en serie: ~{total} min)")
    # cada tarea arranca al menos developer + revisor: el número de tareas es coste fijo
    count_txt = "OK" if len(cards) <= MAX_TASKS else "DEMASIADAS TAREAS"
    print(f"   Tareas: {len(cards)}  ->  {count_txt} (objetivo 8-{MAX_TASKS} en un MVP; cada una arranca al menos 2 agentes)")
    small = sorted((t for t, c in cards.items() if (c["minutes"] or 30) < 30), key=tid_key)
    if small:
        print(f"   Pequeñas (< 30 min), candidatas a fusionar con otra de su área: {' '.join(small)}")
    missing = [t for t, c in cards.items() if c["deps"] is None]
    if missing:
        print(f"   AVISO: sin línea de dependencias (se tratan como independientes aquí): {' '.join(sorted(missing, key=tid_key))}")


def expand(path):
    """app/{a,b}.css -> app/a.css, app/b.css"""
    m = re.search(r"\{([^{}]*)\}", path)
    if not m:
        return [path]
    return [p for alt in m[1].split(",") for p in expand(path[:m.start()] + alt.strip() + path[m.end():])]


def read_card(path):
    """Lectura conservadora: sin línea de dependencias la tarea no se lanza; sin marca, lleva revisión de seguridad."""
    text = path.read_text(encoding="utf-8", errors="ignore")
    deps, files_line, sec, crit = DEPS.search(text), FILES.search(text), SECURITY.search(text), CRITICAL.search(text)
    area = AREA.search(text)
    raw = files_line[1] if files_line else ""
    # entre comillas invertidas si las hay; si no, separados por comas e ignorando los comentarios entre paréntesis
    names = re.findall(r"`([^`]+)`", raw) or [re.sub(r"\(.*?\)", "", n) for n in raw.split(",")]
    files = {f.strip(" *").rstrip(".") for n in names for f in expand(n.strip())} - {"", "ninguno", "-"}
    return {
        # solo la lista: sin paréntesis y hasta el primer punto ("T2. Se puede hacer en paralelo con T12-T19" -> T2)
        "deps": re.findall(r"T\d+[a-z]?", re.split(r"\.(?:\s|$)", re.sub(r"\([^)]*\)", "", deps[1]))[0]) if deps else None,
        "files": files,
        "security": not sec or sec[1].lower().startswith("s"),
        "critical": bool(crit) and crit[1].lower().startswith("s"),
        "area": area[1].lower().replace("á", "a").replace("ó", "o") if area else None,
        "minutes": int(m[1]) if (m := MINUTES.search(text) or MINUTES_ANY.search(text)) else None,
    }


def tasks_state(docs, entries):
    tasks = {}
    for card in sorted((docs / "tareas").glob("T*.md"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0)):
        t = read_card(card)
        tid = card.stem
        reviews = docs / "reviews"
        code_ok = verdict(reviews / f"{tid}-code.md") == "APROBADO"
        # una sola revisión por tarea: -security.md solo existe en proyectos de antes de unificarla
        sec = reviews / f"{tid}-security.md"
        sec_ok = not sec.exists() or verdict(sec) == "APROBADO"
        mine = [e for e in entries if e["tarea"] == tid]
        if any(e["estado"] == "BLOQUEADA" for e in mine if e["agente"] == "orquestador"):
            t["status"] = "BLOQUEADA"
        elif code_ok and sec_ok:
            t["status"] = "cerrada"
        elif (reviews / f"{tid}-dev.md").exists() or any(e["agente"] != "orquestador" for e in mine):
            t["status"] = "en curso"
            agents = [e for e in mine if e["agente"] != "orquestador"]
            dev_done = (reviews / f"{tid}-dev.md").exists() or any(e["agente"] == "developer" and e["estado"] == "FIN" for e in agents)
            changes = "CAMBIOS REQUERIDOS" in (verdict(reviews / f"{tid}-code.md"), verdict(reviews / f"{tid}-security.md"))
            if agents and agents[-1]["agente"] == "developer" and agents[-1]["estado"] == "FIN":
                t["sub"] = "revisión pendiente"  # el developer acaba de entregar (también tras una corrección)
            elif changes:
                t["sub"] = "corrección"
            else:
                t["sub"] = "revisión pendiente" if dev_done else "desarrollo"
        else:
            t["status"] = "pendiente"
        tasks[tid] = t
    # dependencias de tareas hechas antes de que existieran las fichas: cuentan como cerradas si sus revisiones lo están
    for dep in {d for t in list(tasks.values()) for d in (t["deps"] or [])} - tasks.keys():
        reviews = docs / "reviews"
        sec = reviews / f"{dep}-security.md"
        closed = verdict(reviews / f"{dep}-code.md") == "APROBADO" and (not sec.exists() or verdict(sec) == "APROBADO")
        tasks[dep] = {"deps": [], "files": set(), "security": False, "critical": False, "area": None,
                      "status": "cerrada" if closed else "sin ficha"}
    return tasks


def ready_tasks(tasks, max_parallel):
    """Pendientes con todas sus dependencias cerradas y sin archivos en común con lo que ya está en marcha."""
    busy = [t for t in tasks.values() if t["status"] == "en curso"]
    taken = set().union(*(t["files"] for t in busy)) if busy else set()
    ready = []
    for tid, t in tasks.items():
        if len(ready) >= max_parallel - len(busy):
            break
        deps_ok = t["deps"] is not None and all(tasks.get(d, {}).get("status") == "cerrada" for d in t["deps"])
        if t["status"] == "pendiente" and deps_ok and not t["files"] & taken:
            ready.append(tid)
            taken |= t["files"]
    return ready


def phase_marks(oks):
    """Una fase sin hacer antes de otra ya hecha se omitió (proyecto anterior a esa fase): no es la siguiente."""
    last = max((i for i, ok in enumerate(oks) if ok), default=-1)
    marks = ["x" if ok else ("omitida" if i < last else " ") for i, ok in enumerate(oks)]
    nxt = next((i for i, ok in enumerate(oks) if not ok and i > last), None)
    return marks, nxt


def tid_key(tid):
    return int(re.sub(r"\D", "", tid) or 0)


def approved_reviews(docs):
    """Tareas con la revisión de código aprobada y, si tienen revisión de seguridad, también esa."""
    reviews = docs / "reviews"
    ids = {p.stem[:-5] for p in reviews.glob("T*-code.md") if verdict(p) == "APROBADO"} if reviews.exists() else set()
    return {t for t in ids if not (reviews / f"{t}-security.md").exists() or verdict(reviews / f"{t}-security.md") == "APROBADO"}


def last_activity(project):
    """Minutos desde el último cambio en docs/app-factory o en git (incluidos los commits de los worktrees)."""
    root = Path(project)
    paths = [*(root / "docs" / "app-factory").rglob("*"), root / ".git" / "logs" / "HEAD",
             *(root / ".git" / "worktrees").glob("*/logs/HEAD")]
    stamps = [p.stat().st_mtime for p in paths if p.is_file()]
    return (datetime.now().timestamp() - max(stamps)) / 60 if stamps else None


def snapshot(project):
    docs = Path(project) / "docs" / "app-factory"
    log_path = docs / "progress.log"
    entries = parse_log(log_path) if log_path.exists() else []
    tasks = tasks_state(docs, entries) if (docs / "tareas").exists() else {}
    legacy = None
    if not tasks and (docs / "03-plan.md").exists():
        # método antiguo, sin fichas: las tareas salen de los encabezados del plan y su estado de las revisiones
        plan = (docs / "03-plan.md").read_text(encoding="utf-8", errors="ignore")
        planned = sorted(set(re.findall(r"^#{2,4}\s*(?:Tarea\s+)?(T\d+[a-z]?)\b", plan, re.M)), key=tid_key)
        approved = approved_reviews(docs)
        legacy = {"approved": sorted(approved, key=tid_key), "pending": [t for t in planned if t not in approved],
                  "planned": planned}
    done = {
        "arquitectura": all(verdict(docs / f) == "APROBADO" for f in ("04-arch-review-arquitectura.md", "04-arch-review-seguridad.md")),
        "tareas": (bool(tasks) and all(t["status"] in ("cerrada", "BLOQUEADA") for t in tasks.values()))
                  or bool(legacy and legacy["planned"] and not legacy["pending"]),
    }
    marks, nxt = phase_marks([done.get(key, (docs / key).exists()) for key, _ in PHASES])
    return {"docs": docs, "entries": entries, "tasks": tasks, "legacy": legacy, "marks": marks,
            "next": PHASES[nxt][1] if nxt is not None else None, "idle": last_activity(project)}


def estado(slug, *flags):
    project = registry().get(slug) or sys.exit(f"Proyecto {slug} no registrado. Usa: af.py register {slug} <ruta>")
    max_parallel = int(flags[flags.index("--max") + 1]) if "--max" in flags else 4
    snap = snapshot(project)
    docs, tasks, legacy = snap["docs"], snap["tasks"], snap["legacy"]
    print(f"== {slug}  ({project})")
    if snap["idle"] is not None:
        print(f"   Última actividad: hace {snap['idle']:.0f} min")
        if snap["idle"] < 10:
            print("   AVISO: actividad reciente. Puede haber otra sesión orquestando este proyecto: "
                  "compruébalo (ListAgents) antes de lanzar nada.")
    for mark, (_, name) in zip(snap["marks"], PHASES):
        print(f"   [{mark}] {name}" if mark != "omitida" else f"   [-] {name} (omitida: el proyecto es anterior a esta fase)")
    next_phase = snap["next"]
    if legacy:
        print(f"   Sin fichas (método antiguo): no se puede planificar en paralelo. "
              f"Del plan, aprobadas {len(legacy['approved'])}: {' '.join(legacy['approved']) or 'ninguna'}; "
              f"pendientes {len(legacy['pending'])}: {' '.join(legacy['pending']) or 'ninguna'}")
    if tasks:
        by_status = defaultdict(list)
        for tid, t in tasks.items():
            by_status[t["status"]].append(f"{tid}[{t['sub']}]" if t.get("sub") else tid)
        for status in ("cerrada", "en curso", "BLOQUEADA", "pendiente", "sin ficha"):
            if by_status[status]:
                print(f"   {status:<10} ({len(by_status[status])}): {' '.join(by_status[status])}")
        ready = ready_tasks(tasks, max_parallel)
        rules = model_rules(docs)

        def label(tid, t):
            tags = [dev_model(tid, t, rules), f"rev:{review_model(tid, t, rules)}"] + (["+seguridad"] if t["security"] else [])
            return f"({', '.join(tags)})"
        listed = [f"{tid}{label(tid, tasks[tid])}" for tid in ready]
        roles = {k: v for k, v in rules.items() if k.startswith("rol:")}
        if roles:
            print(f"   Roles con modelo cambiado (modelos.md): {', '.join(f'{k[4:]}={v}' for k, v in roles.items())}")
        print(f"   LISTAS PARA LANZAR EN PARALELO (máx. {max_parallel}): {' '.join(listed) or 'ninguna'}")
        unknown = [tid for tid, t in tasks.items() if t["deps"] is None and t["status"] == "pendiente"]
        if unknown:
            print(f"   AVISO: sin línea de dependencias, no se lanzan hasta corregir la ficha: {' '.join(unknown)}")
    print(f"   Siguiente fase: {next_phase or 'terminado'}")


def ago(stamp, now):
    try:
        return f"hace {int((now - datetime.fromisoformat(stamp)).total_seconds() // 60)} min"
    except ValueError:
        return stamp


def status():
    projects = registry()
    if not projects:
        print("No hay proyectos registrados. Usa: af.py register <slug> <ruta>")
        return
    cost_by_slug = defaultdict(float)
    for s, _, _, u in collect():
        cost_by_slug[s] += cost(u)
    now = datetime.now()
    for slug, project in projects.items():
        snap = snapshot(project)
        entries = [e for e in snap["entries"] if e["estado"] != "PRESUPUESTO"]
        # la fase sale de los documentos, igual que en `estado`; el log solo añade qué se está haciendo
        phase = f"siguiente {snap['next'] or 'ninguna: terminado'}"
        idle = f"   |   última actividad hace {snap['idle']:.0f} min" if snap["idle"] is not None else ""
        cost_txt = fmt(cost_by_slug[slug]) if cost_by_slug[slug] else "sin datos (agentes sin etiqueta AF)"
        print(f"\n== {slug}  ({project})\n   Fase: {phase}   |   coste tokens: {cost_txt}{idle}")
        latest, last_by_task = {}, {}
        for i, e in enumerate(entries):
            latest[(e["tarea"], e["agente"])] = (i, e)
            last_by_task[e["tarea"]] = i
        active = [
            e for i, e in sorted(latest.values(), key=lambda x: x[0])
            if e["estado"] != "FIN" and not e["tarea"].startswith("F")
            # una espera del orquestador deja de valer en cuanto otro agente escribe en esa tarea
            and (e["agente"] != "orquestador" or last_by_task[e["tarea"]] == i)
        ]
        done = sum(1 for (t, a), (_, e) in latest.items() if e["estado"] == "FIN" and a != "orquestador")
        print(f"   Agentes terminados: {done}   activos/en espera: {len(active)}")
        for e in active:
            print(f"   - {e['tarea']:<5}{e['agente']:<18}{e['estado']:<11}{e['que']}  [{e['restante']}]  ({ago(e['hora'], now)})")


def load_panel():
    # con python -I la carpeta del script no está en sys.path: se carga panel.py por su ruta
    import importlib.util
    spec = importlib.util.spec_from_file_location("panel", Path(__file__).with_name("panel.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_panel(port=None):
    panel = load_panel()
    panel.serve(port or panel.DEFAULT_PORT)


# Servidor MCP de REA (Reverse Engineer Anything). Versión fijada: su skill usa "npx -y rea-agents@latest" y
# SkillSpector lo marca como riesgo de rug pull; aquí solo cambia cuando se sube a mano tras revisarla.
REA_PACKAGE = "rea-agents@6.8.0"


BROWSERS = {  # Chrome primero, Edge si no hay Chrome: los dos son Chromium y aceptan las mismas opciones
    "nt": [r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
           r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
           r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"],
    "darwin": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
               "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"],
    "linux": ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"],
}


def find_browser():
    import shutil
    key = "nt" if os.name == "nt" else sys.platform if sys.platform == "darwin" else "linux"
    for cand in BROWSERS[key]:
        path = os.path.expandvars(cand) if os.name == "nt" else cand
        found = path if os.path.isfile(path) else shutil.which(path)
        if found:
            return found
    # último recurso: el Chromium que descarga Playwright (el más reciente)
    cache = {"nt": Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright", "darwin": user_home() / "Library" / "Caches" / "ms-playwright"}
    pattern = {"nt": "chromium-*/chrome-win*/chrome.exe", "darwin": "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium"}
    base = cache.get(key, user_home() / ".cache" / "ms-playwright")
    found = sorted(base.glob(pattern.get(key, "chromium-*/chrome-linux*/chrome")), key=lambda p: p.stat().st_mtime) if base.exists() else []
    return str(found[-1]) if found else None


def capture_targets(name, widths, dark):
    """Nombres de archivo de cada captura: <nombre>-<ancho>[-oscuro].png, con alto de escritorio o de móvil."""
    return [(w, 900 if w >= 768 else 844, f"{name}-{w}{'-oscuro' if dark else ''}.png") for w in widths]


def captura(url=None, *flags):
    """Capturas de una página o del mock a varios anchos con Chrome o Edge sin interfaz (ver ui-premium.md)."""
    import subprocess
    import time
    if not url:
        sys.exit("Uso: af.py captura <url o archivo .html> [--nombre T3-inicio] [--out carpeta] [--anchos 1440,390] [--oscuro]")
    opt = lambda k, d: flags[flags.index(k) + 1] if k in flags else d
    browser = find_browser() or sys.exit("No encuentro Chrome ni Edge. Instala uno de los dos o usa Playwright.")
    if os.path.exists(url):  # un archivo local, como 01-mock.html
        url = Path(url).resolve().as_uri()
    name = opt("--nombre", re.sub(r"[^\w-]+", "-", url.split("//")[-1]).strip("-")[:60] or "captura")
    out = Path(opt("--out", "docs/app-factory/capturas"))
    out.mkdir(parents=True, exist_ok=True)
    widths = [int(w) for w in opt("--anchos", "1440,390").split(",")]
    dark = "--oscuro" in flags
    for width, height, filename in capture_targets(name, widths, dark):
        target = (out / filename).resolve()
        target.unlink(missing_ok=True)
        # perfil propio: no se engancha al navegador que el usuario tenga abierto; puede seguir en uso al salir
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            cmd = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                   f"--user-data-dir={profile}", f"--window-size={width},{height}", "--virtual-time-budget=6000",
                   # tema explícito: si no, el navegador copia el del sistema (Windows en oscuro daba capturas "claras" oscuras)
                   *(["--force-dark-mode", "--blink-settings=preferredColorScheme=0"] if dark else ["--blink-settings=preferredColorScheme=1"]),
                   f"--screenshot={target}", url]
            subprocess.run(cmd, capture_output=True, timeout=90)
            for _ in range(60):  # en Windows el ejecutable vuelve antes de escribir la captura
                if target.exists() and target.stat().st_size:
                    size = target.stat().st_size
                    time.sleep(0.5)
                    if target.stat().st_size == size:
                        break
                time.sleep(0.5)
        print(f"{width}px  {target}" if target.exists() and target.stat().st_size else f"{width}px  ERROR: no se generó la captura")


def user_home():
    """La carpeta de usuario del entorno que llama: en Windows, Python ignora el HOME de Git Bash y usaría la real."""
    return Path(os.environ["HOME"]) if os.environ.get("HOME") else Path.home()


def rea_env():
    """Rutas de los motores (JDK 25, Ghidra 12.1.4, jadx-headless-mcp) que deja install-tools.sh."""
    try:
        return json.loads((user_home() / "tools" / "rea-env.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def rea_launch():
    args = ["-y", REA_PACKAGE, "--mcp"]
    return ("cmd", ["/c", "npx", *args]) if os.name == "nt" else ("npx", args)  # en Windows npx necesita cmd /c


def find_claude():
    """CLI de Claude Code: en el PATH o, si solo está la extensión de VS Code, su binario incluido."""
    import shutil
    found = shutil.which("claude")
    if found:
        return found
    bins = sorted((user_home() / ".vscode" / "extensions").glob("anthropic.claude-code-*/resources/native-binary/claude*"),
                  key=lambda p: p.stat().st_mtime)
    return str(bins[-1]) if bins else None


def vscode_user_dir():
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", user_home() / "AppData" / "Roaming")) / "Code" / "User"
    if sys.platform == "darwin":
        return user_home() / "Library" / "Application Support" / "Code" / "User"
    return user_home() / ".config" / "Code" / "User"


OWN = "propio: ya hay un 'rea' con otra configuración y se respeta (af.py mcp --forzar para reemplazarlo)"


def merge_mcp_json(path, section, entry, check, force=False):
    """Añade el servidor "rea" a un archivo JSON de MCP sin tocar los demás servidores.
    Un "rea" que ya funciona con otra configuración (otra versión, otras rutas) no se pisa sin --forzar."""
    path = Path(path)
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    try:
        data = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError:  # JSON con comentarios (VS Code lo permite): no se reescribe para no perderlos
        return f"no se puede editar automáticamente (tiene comentarios): añade 'rea' a mano en {path}"
    if data.get(section, {}).get("rea") == entry:
        return "OK"
    if "rea" in data.get(section, {}) and not force:
        return OWN
    if check:
        return "FALTA"
    if path.exists():
        path.with_name(path.name + ".bak").write_text(text, encoding="utf-8")
    data.setdefault(section, {})["rea"] = entry
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return "configurado"


def claude_mcp(claude, check, config_dir=None, force=False):
    import subprocess
    # sin config_dir es el Claude Code de terminal (~/.claude.json): desde el agente de Xcode se hereda
    # CLAUDE_CONFIG_DIR y, si no se quita, "Claude Code" sería en realidad la configuración de Xcode
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
    if config_dir:
        env["CLAUDE_CONFIG_DIR"] = str(config_dir)
    have = subprocess.run([claude, "mcp", "get", "rea"], capture_output=True, text=True, env=env)
    engines = rea_env()
    pinned = have.returncode == 0 and REA_PACKAGE in have.stdout and all(v in have.stdout for v in engines.values())
    if pinned:
        return "OK"
    if have.returncode == 0 and not force:
        return OWN
    if check:
        return "FALTA"
    if have.returncode == 0:
        subprocess.run([claude, "mcp", "remove", "rea", "--scope", "user"], capture_output=True, env=env)
    cmd, args = rea_launch()
    env_flags = [x for k, v in engines.items() for x in ("-e", f"{k}={v}")]
    # el nombre va antes de -e: -e acepta varios valores y se tragaría "rea"
    r = subprocess.run([claude, "mcp", "add", "--scope", "user", "rea", *env_flags, "--", cmd, *args],
                       capture_output=True, text=True, env=env)
    return "configurado" if r.returncode == 0 else f"error: {(r.stderr or r.stdout).strip()[:160]}"


def mcp(*flags):
    """Configura (o con --check, comprueba) el servidor MCP "rea" en Claude Code, VS Code/Copilot, Copilot CLI y Xcode."""
    check = "--check" in flags
    force = "--forzar" in flags
    cmd, args = rea_launch()
    engines = rea_env()  # rutas de JDK 25, Ghidra y jadx-headless-mcp para el servidor
    results = []
    claude = find_claude()
    results.append(("Claude Code", claude_mcp(claude, check, force=force) if claude else "omitido: Claude Code no está instalado"))
    if vscode_user_dir().exists():  # VS Code: lo usa GitHub Copilot en modo agente
        results.append(("VS Code / Copilot", merge_mcp_json(vscode_user_dir() / "mcp.json", "servers",
                                                           {"type": "stdio", "command": cmd, "args": args, "env": engines}, check, force)))
    if "--copilot" in flags:
        results.append(("Copilot CLI", merge_mcp_json(user_home() / ".copilot" / "mcp-config.json", "mcpServers",
                                                     {"type": "local", "command": cmd, "args": args, "env": engines, "tools": ["*"]}, check, force)))
    if "--visualstudio" in flags:  # Visual Studio (IDE de Windows): MCP global en %USERPROFILE%\.mcp.json
        results.append(("Visual Studio", merge_mcp_json(user_home() / ".mcp.json", "servers",
                                                       {"type": "stdio", "command": cmd, "args": args, "env": engines}, check, force)))
    if "--xcode" in flags:
        xcode_cfg = user_home() / "Library" / "Developer" / "Xcode" / "CodingAssistant" / "ClaudeAgentConfig"
        results.append(("Xcode", claude_mcp(claude, check, xcode_cfg, force) if claude else "sin CLI de Claude: añádelo desde Xcode"))
    for where, status in results:
        print(f"{where:<20} {status}")
    if check and any(s != "OK" and not s.startswith(("omitido", "propio")) for _, s in results):
        sys.exit(1)


def remote_config():
    path = HOME / "app-factory" / "panel-remoto.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def autoarranque(*flags):
    """Deja `af.py publicar` arrancando solo al iniciar sesión: tarea programada en Windows, launchd en Mac."""
    import subprocess
    script = Path(__file__).resolve()
    remove = "--quitar" in flags
    if os.name == "nt":  # carpeta Inicio del usuario: una tarea programada al iniciar sesión pide administrador
        startup = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        launcher = startup / "AppFactory publicar.cmd"
        if remove:
            launcher.unlink(missing_ok=True)
            print("Quitado.")
            return
        pyw = Path(sys.executable).with_name("pythonw.exe")  # sin ventana de consola
        exe = pyw if pyw.exists() else Path(sys.executable)
        launcher.write_text(f'@start "" "{exe}" -I "{script}" publicar\r\n', encoding="utf-8")
        subprocess.Popen(["cmd", "/c", str(launcher)], creationflags=0x08000000)  # arranca ya, sin esperar al reinicio
        print(f"Instalado: {launcher}")
        return
    if sys.platform == "darwin":
        plist = Path.home() / "Library" / "LaunchAgents" / "com.appfactory.publicar.plist"
        subprocess.run(["launchctl", "unload", str(plist)], capture_output=True)
        if remove:
            plist.unlink(missing_ok=True)
            print("Quitado.")
            return
        log = HOME / "app-factory" / "publicar.log"
        plist.parent.mkdir(parents=True, exist_ok=True)
        args = "".join(f"<string>{a}</string>" for a in (sys.executable, "-I", str(script), "publicar"))
        plist.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.appfactory.publicar</string>
<key>ProgramArguments</key><array>{args}</array>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/>
<key>StandardOutPath</key><string>{log}</string><key>StandardErrorPath</key><string>{log}</string>
</dict></plist>
""", encoding="utf-8")
        r = subprocess.run(["launchctl", "load", str(plist)], capture_output=True, text=True)
        print(f"Instalado: {plist}" if not r.returncode else r.stderr.strip())
        sys.exit(r.returncode)
    sys.exit("En Linux usa un servicio de systemd --user que ejecute: af.py publicar")


# Portal opcional (un servidor propio, p. ej. una Raspberry Pi, que junta los paneles de varios equipos).
# Se activa con AF_PORTAL_HOST, AF_PORTAL_USER y AF_PORTAL_URL; sin ellas, no hay portal y nada falla.
PORTAL = {"alias": "af-portal", "ip": os.environ.get("AF_PORTAL_HOST", ""), "user": os.environ.get("AF_PORTAL_USER", ""),
          "url": os.environ.get("AF_PORTAL_URL", ""), "data": os.environ.get("AF_PORTAL_DATA", "/var/lib/af-panel/data.json")}


def ssh_alias_block(alias, ip, user, key):
    return f"\nHost {alias}\n  HostName {ip}\n  User {user}\n  IdentityFile {key}\n  IdentitiesOnly yes\n"


def has_ssh_alias(config_text, alias):
    return any(line.split()[1:2] == [alias] for line in config_text.splitlines() if line.strip().lower().startswith("host "))


def conectar(*flags):
    """Conecta este equipo al portal: clave SSH propia, alias, panel-remoto.json, alta de la clave
    (pide la contraseña del portal una vez) y hooks. Lo llama install.sh; se puede repetir sin romper nada."""
    import subprocess
    if not (PORTAL["ip"] and PORTAL["user"] and PORTAL["url"]):
        print("--   portal: no configurado (opcional). Para usarlo, define AF_PORTAL_HOST, AF_PORTAL_USER y AF_PORTAL_URL"
              " y repite 'af.py conectar'. Ver docs/en/configuration.md.")
        return
    quiet = {"creationflags": 0x08000000} if os.name == "nt" else {}
    ssh_ok = lambda: subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=6", PORTAL["alias"], "true"],
                                    capture_output=True, **quiet).returncode == 0
    cfg_path = HOME / "app-factory" / "panel-remoto.json"
    if "--check" in flags:
        ok = cfg_path.exists() and ssh_ok()
        print(f"{'OK   ' if ok else 'FALTA'} portal ({PORTAL['url']})"
              + ("" if ok else ": ejecuta 'af.py conectar'"))
        hooks_cmd("--check")
        return
    ssh_dir = Path.home() / ".ssh"
    ssh_dir.mkdir(mode=0o700, exist_ok=True)
    key = ssh_dir / "af_panel"
    if not key.exists():
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", f"af-panel-{MACHINE}", "-f", str(key)], check=True)
        print(f"Clave creada: {key}")
    config = ssh_dir / "config"
    text = config.read_text(encoding="utf-8") if config.exists() else ""
    if not has_ssh_alias(text, PORTAL["alias"]):
        with open(config, "a", encoding="utf-8") as f:
            f.write(ssh_alias_block(PORTAL["alias"], PORTAL["ip"], PORTAL["user"], "~/.ssh/af_panel"))
        print(f"Alias '{PORTAL['alias']}' añadido a {config}")
    if not ssh_ok():
        pub = key.with_suffix(".pub").read_text(encoding="utf-8").strip()
        # lo lanzó Claude (CLAUDECODE) o un script: nadie puede escribir la contraseña. En Windows, isatty() da True
        # con NUL, así que no basta con mirarlo.
        if not sys.stdin.isatty() or os.environ.get("CLAUDECODE"):
            print("PORTAL SIN CONECTAR: falta dar de alta la clave de este equipo en el servidor del portal. Dos opciones:\n"
                  f"  a) en una terminal propia: python -I \"{Path(__file__).resolve()}\" conectar  (pide la contraseña)\n"
                  "  b) pasar esta clave pública a Claude en un equipo ya conectado para que la añada:\n"
                  f"     {pub}")
            sys.exit(2)
        print(f"Dando de alta la clave en el servidor del portal: escribe la contraseña de {PORTAL['user']}@{PORTAL['ip']}.")
        add = "umask 077; mkdir -p ~/.ssh && grep -qxF \"$K\" ~/.ssh/authorized_keys 2>/dev/null || echo \"$K\" >> ~/.ssh/authorized_keys"
        subprocess.run(["ssh", "-o", "ConnectTimeout=8", "-o", "PreferredAuthentications=password,keyboard-interactive",
                        f"{PORTAL['user']}@{PORTAL['ip']}", f"K='{pub}'; {add}"])
        if not ssh_ok():
            print("No se pudo dar de alta la clave. Pásale esta línea a quien administre el servidor del portal (o a Claude en un "
                  f"equipo ya conectado) para añadirla a ~/.ssh/authorized_keys y repite 'af.py conectar':\n{pub}")
            sys.exit(1)
    if not cfg_path.exists():  # solo con el SSH funcionando: así una actualización posterior lo vuelve a detectar
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text(json.dumps({k: PORTAL[k] for k in ("url", "data")} | {"host": PORTAL["alias"]}, indent=2),
                            encoding="utf-8")
    print(f"Conectado al portal: {PORTAL['url']}  (este equipo se verá como '{MACHINE}')")
    hooks_cmd()
    if "--sin-autoarranque" not in flags:
        autoarranque()


def publish_once(host, pnl, cfg):
    """Un envío de los datos de este equipo al portal (data-<equipo>.json). Devuelve el error o None."""
    import shlex
    import subprocess
    # cada equipo en su archivo: el servidor los junta y nadie pisa los datos de otro
    data = cfg.get("data", "/var/lib/af-panel/data.json")
    dest = shlex.quote(f"{data.rsplit('/', 1)[0]}/data-{MACHINE}.json")
    body = json.dumps(pnl.payload(), ensure_ascii=False).encode("utf-8")
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", host,
                        f"umask 027; cat > {dest}.tmp && mv -f {dest}.tmp {dest}"], input=body, capture_output=True,
                       # sin esto, desde pythonw o un proceso en segundo plano Windows abre una consola en cada envío
                       creationflags=0x08000000 if os.name == "nt" else 0)
    return r.stderr.decode(errors="ignore").strip()[-200:] if r.returncode else None


def publicar(host=None, every="15"):
    """Envía los datos del panel a otro equipo por SSH cada `every` segundos. Ese equipo no se conecta a este PC."""
    import time
    cfg = remote_config()
    host = host or cfg.get("host") or sys.exit("Indica el alias SSH: af.py publicar <host>  (o crea panel-remoto.json)")
    pnl = load_panel()
    pnl.af.load_budgets()
    print(f"Publicando el panel de {MACHINE} en {host} cada {every} s ({cfg.get('url', '')}). Ctrl+C para parar.", flush=True)
    while True:
        error = publish_once(host, pnl, cfg)
        if error:  # sin red o portal apagado: se reintenta en el siguiente ciclo
            print(f"{datetime.now():%H:%M:%S} no se pudo enviar: {error}", flush=True)
        time.sleep(int(every))


LATIDO_MIN_S = 10  # como mucho un envío cada 10 s, aunque haya decenas de eventos


def latido(*flags):
    """Lo llaman los hooks de Claude Code en cada evento (herramienta, subagente, fin de turno), sin gastar tokens.
    Apunta la hora y, si no hay ya un envío en marcha, lanza uno en segundo plano para no frenar a Claude.
    El que envía repite mientras lleguen eventos nuevos: el último evento siempre llega al portal."""
    import subprocess
    import time
    if not remote_config().get("host"):
        return  # este equipo no publica en ningún portal
    state = HOME / "app-factory"
    stamp, lock = state / "latido.hora", state / "latido.lock"
    if "--enviar" not in flags:
        state.mkdir(parents=True, exist_ok=True)
        stamp.write_text(str(time.time()), encoding="utf-8")
        try:  # un candado viejo es de un envío que murió (equipo suspendido, red caída)
            if time.time() - lock.stat().st_mtime > 120:
                lock.unlink()
        except FileNotFoundError:
            pass
        if not lock.exists():
            hidden = {"creationflags": 0x08000008} if os.name == "nt" else {"start_new_session": True}  # sin ventana
            subprocess.Popen([sys.executable, "-I", str(Path(__file__).resolve()), "latido", "--enviar"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **hidden)
        return
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return  # otro envío ya está en marcha y recogerá este evento
    os.close(fd)
    try:
        cfg = remote_config()
        pnl = load_panel()
        pnl.af.load_budgets()
        while True:
            started = time.time()
            publish_once(cfg["host"], pnl, cfg)
            time.sleep(max(0, LATIDO_MIN_S - (time.time() - started)))
            try:
                if float(stamp.read_text(encoding="utf-8")) <= started:
                    break  # no hubo eventos durante el envío: lo enviado ya es lo último
            except (OSError, ValueError):
                break
    finally:
        lock.unlink(missing_ok=True)


HOOK_EVENTS = ("SessionStart", "PostToolUse", "SubagentStop", "Stop")


def hook_command():
    return f'"{sys.executable}" -I "{Path(__file__).resolve()}" latido'


def settings_files():
    """settings.json de Claude Code en este equipo; en Mac también el de Claude dentro de Xcode."""
    return [root.parent / "settings.json" for root in transcript_roots()] or [HOME / "settings.json"]


def with_hooks(settings, command, remove=False):
    """Añade (o quita) el latido en cada evento, sin tocar los demás hooks del usuario."""
    hooks = settings.setdefault("hooks", {})
    for event in HOOK_EVENTS:
        groups = [g for g in hooks.get(event, [])
                  if not any("latido" in (h.get("command") or "") and "af.py" in (h.get("command") or "")
                             for h in g.get("hooks", []))]
        if not remove:
            groups.append({"matcher": "*", "hooks": [{"type": "command", "command": command, "timeout": 10}]}
                          if event == "PostToolUse" else {"hooks": [{"type": "command", "command": command, "timeout": 10}]})
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)
    if not hooks:
        settings.pop("hooks")
    return settings


def hooks_cmd(*flags):
    """af.py hooks [--check|--quitar|--ver]: instala los hooks de latido en la configuración de Claude Code."""
    import shutil as _shutil
    command = hook_command()
    if "--ver" in flags:
        print(json.dumps(with_hooks({}, command)["hooks"], indent=2, ensure_ascii=False))
        return
    for path in settings_files():
        current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        has = all(any(command == h.get("command") for g in current.get("hooks", {}).get(e, []) for h in g.get("hooks", []))
                  for e in HOOK_EVENTS)
        if "--check" in flags:
            print(f"{'OK   ' if has else 'FALTA'} {path}")
            continue
        new = with_hooks(json.loads(json.dumps(current)), command, remove="--quitar" in flags)
        if new == current:
            print(f"sin cambios {path}")
            continue
        if path.exists():
            _shutil.copy2(path, path.with_name(path.name + ".antes-de-af"))  # copia por si hay que volver atrás
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(new, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{'quitados' if '--quitar' in flags else 'instalados'} {path}")


CODEX_LIMIT = re.compile(r"usage limit|rate limit|quota|too many requests|429", re.I)


def codex_prompt(task, card, docs, base):
    return f"""Eres el developer de la tarea {task} de un proyecto app-factory. Trabaja solo en el directorio actual (un worktree de git con su propia rama).

Lee y sigue, en este orden:
1. La ficha de la tarea: {card}
2. El mapa del proyecto: {docs / 'mapa.md'}
3. Tu rol: {base / 'agents' / 'developer.md'}. Ignora lo que hable de herramientas de Claude (Agent, SendMessage, Skill, ToolSearch) y de escribir en progress.log: de eso se encarga el orquestador.
4. El estándar de calidad: {base / 'quality-bar.md'}

Reglas: TDD (el test falla antes del cambio), tests en modo compacto, nada fuera de la ficha, ningún secreto en el código. No hagas commit: lo hace el orquestador al terminar.

Tu último mensaje es el informe para el revisor, en español: qué hiciste, archivos tocados, tests y el comando para ejecutarlos, decisiones tomadas y lo que no pudiste hacer."""


CODEX_MODELS = {"developer": "gpt-6.1-sol", "reviewer": "gpt-6-astra"}  # equivalentes de Sonnet y de Opus en Codex


def codex_review_prompt(task, card, docs, base, previous):
    second = (f"\n\nSEGUNDA PASADA: tu revisión anterior está en {previous}. Comprueba solo que sus hallazgos están "
              "corregidos, sin regresiones. No reabras la revisión entera.") if previous else ""
    return f"""Eres el revisor de código de la tarea {task} de un proyecto app-factory. El directorio actual es su worktree.
NO modifiques ningún archivo: solo lees, ejecutas los tests y escribes tu revisión como último mensaje.

Lee y sigue: la ficha {card}, el mapa {docs / 'mapa.md'}, tu rol {base / 'agents' / 'code-reviewer.md'} (ignora lo de \
herramientas de Claude y de capturas) y {base / 'quality-bar.md'}. Revisa el diff de esta rama frente a la principal \
(git merge-base con la rama principal que muestre `git branch`).

Tu último mensaje es la revisión, en español, con el formato de salida de tu rol. Termina con una única línea: \
`VEREDICTO: APROBADO` o `VEREDICTO: CAMBIOS REQUERIDOS`.{second}"""


CACHES = ("__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules", ".venv")


def codex_commit(git, task, head):
    """Codex no puede escribir en el .git del proyecto principal: se hace aquí. Sin cambios, la tarea no está hecha."""
    skip = [f":(glob,exclude)**/{c}/**" for c in CACHES]  # por si el proyecto no los ignora
    git("add", "-A", "--", ".", *skip)
    if not git("diff", "--cached", "--quiet").returncode:
        return git("rev-parse", "HEAD").stdout.strip() != head  # sin nada nuevo: solo vale si Codex hizo commit
    return git("commit", "-q", "-m", f"{task}: desarrollo con Codex").returncode == 0


def codex(slug=None, task=None, worktree=None, *flags):
    import subprocess
    if not (slug and task and worktree):
        sys.exit("Uso: af.py codex <slug> <tarea> <worktree> [--revisar]")
    review = "--revisar" in flags
    project = registry().get(slug) or sys.exit(f"Proyecto {slug} no registrado.")
    docs = Path(project) / "docs" / "app-factory"
    card = docs / "tareas" / f"{task}.md"
    if not card.exists():
        sys.exit(f"No existe la ficha {card}")
    exe = shutil.which("codex")
    if not exe:
        print("SIN_CODEX: no está instalado; lanza la tarea con un developer de Claude (sonnet)")
        sys.exit(3)
    (docs / "codex").mkdir(exist_ok=True)
    (docs / "reviews").mkdir(exist_ok=True)
    base = Path(__file__).resolve().parent.parent
    role = "codex-reviewer" if review else "codex"
    events = docs / "codex" / f"{task}{'-rev' if review else ''}.jsonl"
    report, progress = docs / "reviews" / f"{task}-{'code' if review else 'dev'}.md", docs / "progress.log"
    if review:
        previous = None
        if verdict(report) == "CAMBIOS REQUERIDOS":  # -o la sobrescribe: se guarda para la segunda pasada
            previous = report.with_name(f"{task}-code-anterior.md")
            previous.write_text(report.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
        prompt = codex_review_prompt(task, card, docs, base, previous)
    else:
        prompt = codex_prompt(task, card, docs, base)
        if verdict(report.with_name(f"{task}-code.md")) == "CAMBIOS REQUERIDOS":
            prompt += (f"\n\nCORRECCIÓN: corrige los BLOQUEANTE y los IMPORTANTE de la revisión "
                       f"{report.with_name(f'{task}-code.md')}. Solo eso.")
    what = "revisión con Codex" if review else "desarrollo con Codex"
    log(str(progress), task, role, "INICIO", what, f"~{read_card(card)['minutes'] or 30} min")
    latido()  # Codex no ejecuta los hooks de Claude: el aviso lo da este comando
    model = CODEX_MODELS["reviewer" if review else "developer"]
    # Codex solo escribe en el worktree; su índice de git vive en el .git del proyecto principal: el commit se hace aquí.
    # En Windows, las carpetas que Python crea con permisos privados (caché de pytest) quedarían bloqueadas para el
    # usuario normal: se desactiva esa caché. "unelevated" no sirve: Windows rechaza lanzar la shell con ese token.
    env = {**os.environ, "PYTEST_ADDOPTS": (os.environ.get("PYTEST_ADDOPTS", "") + " -p no:cacheprovider").strip()}
    git = lambda *a: subprocess.run(["git", "-C", worktree, *a], capture_output=True, text=True)
    head = git("rev-parse", "HEAD").stdout.strip()
    with open(events, "a", encoding="utf-8") as out:  # el panel lee este archivo mientras Codex trabaja; se acumula
        r = subprocess.run([exe, "exec", "-C", worktree, "-s", "workspace-write", "-m", model, "--json",
                            "-o", str(report), "-"],
                           input=prompt, stdout=out, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                           env=env)
    u = codex_usage(events)
    tokens = fmt(sum(u[k] for k in KINDS))
    latido()
    done = r.returncode == 0 and report.exists() and report.stat().st_size and (not review or verdict(report))
    if done and not review:
        done = codex_commit(git, task, head)
    if done:
        extra = f" {verdict(report)}" if review else ""
        log(str(progress), task, role, "FIN", f"{report.name}{extra}, {tokens} tokens de Codex", "0")
        print(f"OK {task}:{extra} {report} ({tokens} tokens de Codex)")
        return
    tail = (r.stderr or "").strip().splitlines()[-1:] or ["sin salida"]
    if CODEX_LIMIT.search(r.stderr or "") or CODEX_LIMIT.search(events.read_text(encoding="utf-8", errors="ignore")):
        log(str(progress), task, role, "ESPERANDO", "Codex sin cupo: pasa a Claude", "-")
        print(f"LIMITE: Codex sin cupo ({tail[0][:200]}); relanza {task} con Claude ({'opus' if review else 'sonnet'})")
        sys.exit(4)
    if r.returncode == 0 and report.exists():  # terminó bien pero sin cambios ni veredicto: su informe dice por qué
        tail = [f"sin cambios ni veredicto, mira {report.name}: " + " ".join(report.read_text(encoding="utf-8").split())[:150]]
    log(str(progress), task, role, "ESPERANDO", f"Codex falló: {tail[0][:120]}", "-")
    print(f"ERROR {task}: Codex terminó con código {r.returncode}: {tail[0][:300]}")
    sys.exit(1)


def alerts_from(data, remote_stale_s=None, remote_error=None):
    """Solo lo que requiere atención; una lista vacía significa que todo va bien."""
    alerts = []
    for p in data["projects"]:
        if p.get("free"):  # no es de app-factory: el panel lo enseña, pero no se vigila
            continue
        name = p.get("name", p["slug"])
        if "error" in p:
            alerts.append(f"{name}: no se pudo leer el proyecto ({p['error']})")
            continue
        closed = {t["id"] for t in p["tasks"] if t["status"] == "cerrada"}
        for a in p["agents"]:
            base = re.match(r"T\d+[a-z]?", a["task"])  # "T33-fix2" es un relanzamiento de T33
            if a["state"] == "PARADO" and a["task"] not in closed and not (base and base[0] in closed):
                alerts.append(f"{name}: {a['task']} {a['role']} parado, sin actividad hace {a['ago']} min y la tarea sigue abierta")
            if a.get("live") and (a.get("ctx") or 0) > CONTEXT_RELAY:
                alerts.append(f"{name}: {a['task']} {a['role']} con {fmt(a['ctx'])} de contexto: relévalo con un resumen")
            if a.get("live") and a.get("untagged"):
                alerts.append(f"{name}: {a['task']} {a['role']} lanzado sin etiqueta AF: va sin presupuesto ni modelo elegido")
            if a.get("live") and (a.get("pct") or 0) >= 200:
                alerts.append(f"{name}: {a['task']} {a['role']} trabajando al {a['pct']} % de su presupuesto")
        blocked = [t["id"] for t in p["tasks"] if t["status"] == "BLOQUEADA"]
        if blocked:
            alerts.append(f"{name}: tareas bloqueadas: {' '.join(blocked)}")
        working = [a for a in p["agents"] if a["state"] not in ("FIN", "PARADO")]
        ready = [t["id"] for t in p["tasks"] if t["ready"]]
        if ready and not working and (p.get("idle") or 0) > 30:
            alerts.append(f"{name}: {len(ready)} tareas listas ({' '.join(ready)}) y nadie trabajando desde hace {p['idle']} min")
    if remote_error:
        alerts.append(f"Panel del portal: no responde ({remote_error})")
    elif remote_stale_s is not None and remote_stale_s > 120:
        alerts.append(f"Panel del portal: sin datos nuevos desde hace {remote_stale_s // 60} min (¿se paró 'af.py publicar'?)")
    return alerts


def vigilar():
    import urllib.request
    pnl = load_panel()
    pnl.af.load_budgets()
    stale = error = None
    url = remote_config().get("url")
    if url:
        try:
            with urllib.request.urlopen(url.rstrip("/") + "/api", timeout=10) as r:
                served = json.loads(r.read().decode("utf-8"))
                mine = [s for s in served.get("sources", []) if s.get("name") == MACHINE]
                stale = mine[0]["stale_s"] if mine else served.get("stale_s")  # solo vigila lo que envía este equipo
        except OSError as e:
            error = str(e)[:120]
    alerts = alerts_from(pnl.payload(), stale, error)
    print("\n".join(f"- {a}" for a in alerts) if alerts else "OK")


def selftest():
    global HOME
    with tempfile.TemporaryDirectory() as tmp:
        HOME = Path(tmp)
        sub = HOME / "projects" / "p" / "s1" / "subagents"
        sub.mkdir(parents=True)
        (sub / "agent-a.meta.json").write_text(json.dumps({"description": "AF demo T1 developer"}), encoding="utf-8")
        msg = {"message": {"id": "m1", "usage": {"input_tokens": 100, "output_tokens": 10}}}
        (sub / "agent-a.jsonl").write_text("\n".join([json.dumps(msg)] * 2 + ["{roto"]), encoding="utf-8")
        (sub / "agent-b.meta.json").write_text(json.dumps({"description": "R1: iconos y fuente"}), encoding="utf-8")
        (sub / "agent-b.jsonl").write_text(json.dumps(msg), encoding="utf-8")
        other = HOME / "projects" / "p" / "s2" / "subagents"  # sesión sin agentes AF: no es de ningún proyecto
        other.mkdir(parents=True)
        (other / "agent-c.meta.json").write_text(json.dumps({"description": "otra cosa"}), encoding="utf-8")
        (other / "agent-c.jsonl").write_text(json.dumps(msg), encoding="utf-8")
        (HOME / "projects" / "p" / "s1.jsonl").write_text(json.dumps(
            {"message": {"id": "m2", "usage": {"input_tokens": 50, "output_tokens": 0}}}), encoding="utf-8")

        rows = sorted(collect(), key=lambda r: r[2])
        assert [r[:3] for r in rows] == [("demo", "T1", "developer"), ("demo", "R1", "iconos y fuente"),
                                         ("demo", "-", "orquestador")], rows
        rows = [r for r in rows if r[1] != "R1"]
        # sesión que no es de app-factory con un agente reciente: proyecto "libre" con el nombre de su carpeta
        libre = HOME / "projects" / "q" / "s3" / "subagents"
        libre.mkdir(parents=True)
        (libre / "agent-d.meta.json").write_text(json.dumps({"description": "Traducir grupo 1"}), encoding="utf-8")
        (libre / "agent-d.jsonl").write_text(json.dumps({"cwd": "X:\\Mi Libro", **msg}), encoding="utf-8")
        got = [r for r in collect() if r[0] == "libre-mi-libro"]
        assert [(r[1], r[2], r[3]["free"], r[3]["cwd"]) for r in got] == [("-", "Traducir grupo 1", True, "X:\\Mi Libro")], got
        assert cost(rows[0][3]) == 150  # 100 + 5*10, la línea duplicada no cuenta
        assert rows[0][3]["ctx"] == 100  # contexto del último turno: entrada + caché, sin la salida
        assert rows[0][3]["model"] is None and abs(rows[0][3]["usd"] - (100 * 4 + 10 * 20) / 1e6) < 1e-12  # sin modelo: Opus 5.5
        assert abs(usd("claude-haiku-5-5", {"input_tokens": 50_000}) - 0.005) < 1e-9  # 0,10/M
        assert abs(usd("claude-haiku-5-5", {"input_tokens": 200_000}) - 0.10) < 1e-9  # >100K: tarifa larga, 0,50/M
        assert abs(usd("claude-fable-5-1", {"output_tokens": 1_000_000}) - 50) < 1e-9
        assert abs(usd("claude-sonnet-5-5", {"cache_read_input_tokens": 1_000_000}) - 0.20) < 1e-9

        proj = HOME / "demo"
        (proj / "docs" / "app-factory").mkdir(parents=True)
        (proj / "docs" / "app-factory" / "progress.log").write_text("\n".join([
            "2026-01-01T10:00:00 | F4 | orquestador | INICIO | desarrollo | ~60 min",
            "2026-01-01T10:00:01 | T2 | orquestador | ESPERANDO | depende de T1 | ~20 min",
            "2026-01-01T10:00:02 | T1 | developer | FIN | entregado | 12 min",
            "2026-01-01T10:00:03 | T3 | orquestador | ESPERANDO | depende de T1 | ~20 min",
            "2026-01-01T10:00:04 | T2 | developer | EN CURSO | tests | ~8 min",
        ]), encoding="utf-8")
        register("demo", str(proj))
        assert registry() == {"demo": str(proj.resolve())} and project_name("demo") == "demo"  # nombre de la carpeta
        register("demo", str(proj), "Demo de pruebas")
        register("demo", str(proj))  # re-registrar sin nombre conserva el que tenía
        assert project_name("demo") == "Demo de pruebas" and registry() == {"demo": str(proj.resolve())}
        from io import StringIO
        out, sys.stdout = sys.stdout, StringIO()
        try:
            status()
            text = sys.stdout.getvalue()
        finally:
            sys.stdout = out
        assert "siguiente F0 brief" in text and "terminados: 1" in text and "activos/en espera: 2" in text, text
        assert "depende de T1  [~20 min]" in text and text.count("depende de T1") == 1, text  # la espera de T2 ya no vale

        BUDGETS["developer"] = 100  # el developer de prueba cuesta 150
        out, sys.stdout = sys.stdout, StringIO()
        try:
            budget("demo")
            budget("otro", "--alertas")  # sin agentes: en modo alertas no imprime nada
            text = sys.stdout.getvalue()
        finally:
            sys.stdout = out
        assert text.startswith("SUPERADO T1") and "150%" in text and text.endswith("orquestador: contexto 50\n"), text
        assert "contexto 100" in text and "RELEVO" not in text, text

        assert phase_marks([True, False, True, False]) == (["x", "omitida", "x", " "], 3)  # F1b saltada en proyecto antiguo
        assert phase_marks([False, False]) == ([" ", " "], 0)
        assert phase_marks([True, True]) == (["x", "x"], None)

        log_path = proj / "docs" / "app-factory" / "progress.log"
        log_path.write_text(log_path.read_text(encoding="utf-8")
                       + "\n2026-01-01T10:05:00 | T1 | developer | PRESUPUESTO | ampliado: falta T1.b | 180", encoding="utf-8")
        out, sys.stdout = sys.stdout, StringIO()
        try:
            budget("demo")
            status()
            text = sys.stdout.getvalue()
        finally:
            sys.stdout = out
        assert text.startswith("AVISO    T1") and "83%" in text and "(ampliado)" in text, text  # 150 / 180
        assert "activos/en espera: 2" in text, text  # la línea PRESUPUESTO no es un agente activo

        def alerts():
            out, sys.stdout = sys.stdout, StringIO()
            try:
                budget("demo", "--alertas")
                return sys.stdout.getvalue()
            finally:
                sys.stdout = out
        log(str(log_path), "T1", "developer", "EN CURSO", "corrigiendo", "~5 min")
        assert alerts().startswith("AVISO    T1"), alerts()  # activo al 83 %: avisa
        log(str(log_path), "T1", "developer", "FIN", "entregado", "12 min")
        assert alerts() == "", alerts()  # ya terminó: avisarle solo gastaría tokens

        log(str(log_path), "T99", "developer", "HECHO", "entregado", "-")
        assert parse_log(log_path)[-1]["estado"] == "FIN"  # sinónimo usado por agentes reales
        log(str(proj / "docs" / "app-factory" / "progress.log"), "T4", "developer", "INICIO", "a|b\nc", "~5 min")
        last = parse_log(proj / "docs" / "app-factory" / "progress.log")[-1]
        assert (last["tarea"], last["estado"], last["que"], last["restante"]) == ("T4", "INICIO", "a/b c", "~5 min"), last

        # estado: T1 cerrada; T2 en curso (informe de dev); T4 en curso (por la línea de log de arriba);
        # T3 depende de T1 pero comparte app/db.py con T2; T5 depende de T2; T6 libre;
        # T7 tiene el código aprobado pero le falta la revisión de seguridad.
        docs = proj / "docs" / "app-factory"
        (docs / "tareas").mkdir()
        (docs / "reviews").mkdir()
        cards = {
            "T1": ("ninguna", "`app/main.py`", "no"), "T2": ("T1", "app/db.py", "no"),
            "T3": ("T1", "app/db.py, app/api.py", "no"), "T4": ("T1", "app/ui.py", "no"),
            "T5": ("T2", "app/x.py", "no"), "T6": ("ninguna", "app/y.py", "no"), "T7": ("ninguna", "app/auth.py", "sí"),
        }
        for tid, (deps, files, sec) in cards.items():
            (docs / "tareas" / f"{tid}.md").write_text(
                f"# {tid}\n- **Dependencias**: {deps}\n- **Archivos**: {files}\n- **seguridad**: {sec}\n", encoding="utf-8")
        (docs / "reviews" / "T1-code.md").write_text("VEREDICTO: CAMBIOS REQUERIDOS\n...\n**VEREDICTO: APROBADO**", encoding="utf-8")
        (docs / "reviews" / "T2-dev.md").write_text("informe", encoding="utf-8")
        (docs / "reviews" / "T7-dev.md").write_text("informe", encoding="utf-8")
        (docs / "reviews" / "T7-code.md").write_text("VEREDICTO: APROBADO", encoding="utf-8")
        tasks = tasks_state(docs, parse_log(log_path))
        states = {tid: t["status"] for tid, t in tasks.items()}
        # T7 (seguridad: sí) se cierra con su única revisión; un -security.md antiguo pendiente aún la bloquea
        assert states == {"T1": "cerrada", "T2": "en curso", "T3": "pendiente", "T4": "en curso",
                          "T5": "pendiente", "T6": "pendiente", "T7": "cerrada"}, states
        (docs / "reviews" / "T7-security.md").write_text("VEREDICTO: CAMBIOS REQUERIDOS", encoding="utf-8")
        assert tasks_state(docs, parse_log(log_path))["T7"]["status"] != "cerrada"
        (docs / "reviews" / "T7-security.md").unlink()
        assert ready_tasks(tasks, 4) == ["T6"], ready_tasks(tasks, 4)  # T3 choca con T2 en app/db.py; T5 espera a T2
        assert tasks["T2"]["sub"] == "revisión pendiente" and tasks["T4"]["sub"] == "desarrollo", tasks
        (docs / "reviews" / "T2-code.md").write_text("VEREDICTO: CAMBIOS REQUERIDOS", encoding="utf-8")
        assert tasks_state(docs, parse_log(log_path))["T2"]["sub"] == "corrección"
        (docs / "reviews" / "T2-code.md").unlink()

        # proyecto antiguo sin fichas: tareas del plan frente a revisiones aprobadas
        old_proj = HOME / "antiguo"
        (old_proj / "docs" / "app-factory" / "reviews").mkdir(parents=True)
        (old_proj / "docs" / "app-factory" / "03-plan.md").write_text("### T1. Base\n### T2. API\n", encoding="utf-8")
        (old_proj / "docs" / "app-factory" / "reviews" / "T1-code.md").write_text("VEREDICTO: APROBADO", encoding="utf-8")
        snap = snapshot(old_proj)
        assert snap["legacy"]["pending"] == ["T2"] and snap["next"].startswith("F3"), snap  # hay plan: falta F3
        (old_proj / "docs" / "app-factory" / "reviews" / "T2-code.md").write_text("VEREDICTO: APROBADO", encoding="utf-8")
        assert snapshot(old_proj)["legacy"]["pending"] == [] and snapshot(old_proj)["idle"] < 1
        assert ready_tasks(tasks, 2) == [], ready_tasks(tasks, 2)  # ya hay 2 en curso (T2, T4)

        # formato antiguo de ficha, visto en un proyecto real
        old = docs / "tareas" / "T8.md"
        old.write_text("- **Depende de:** T1 (usa su modelo).\n"
                       "- **Archivos:** `app/static/css/{tokens,app}.css`, `app/main.py` (CSRF, montaje)\n"
                       "- **Marcas:** `seguridad: no` · `auditoria-ui: sí`\n"
                       "- **Estimación:** dev ~45 · code ~10 · sec ~8 · total ~63 min\n", encoding="utf-8")
        card = read_card(old)
        assert card == {"deps": ["T1"], "files": {"app/static/css/tokens.css", "app/static/css/app.css", "app/main.py"},
                        "security": False, "critical": False, "area": None, "minutes": 63}, card
        old.write_text("- **Archivos:** a.py, b.py (nuevo)\n- **crítica**: sí\n", encoding="utf-8")
        assert read_card(old) == {"deps": None, "files": {"a.py", "b.py"}, "security": True, "critical": True,
                                  "area": None, "minutes": None}, read_card(old)

        old.write_text("- **Depende de:** T2. Crea `x.py`; se puede hacer en paralelo con T12-T19.\n", encoding="utf-8")
        assert read_card(old)["deps"] == ["T2"], read_card(old)  # caso real: la explicación no son dependencias
        old.write_text("- **Depende de:** T14, T10 (bucle del worker T99), T20 (`compute_score`).\n", encoding="utf-8")
        assert read_card(old)["deps"] == ["T14", "T10", "T20"], read_card(old)

        # oleadas: T1 -> (T2, T3) -> T4 ; T5 independiente. Ruta crítica ponderada por minutos.
        cards = {"T1": {"deps": [], "minutes": 10}, "T2": {"deps": ["T1"], "minutes": 50},
                 "T3": {"deps": ["T1"], "minutes": 20}, "T4": {"deps": ["T2", "T3"], "minutes": 10},
                 "T5": {"deps": None, "minutes": 5}, "T6": {"deps": ["T0"], "minutes": 5}}  # T0 sin ficha: ya hecha
        waves, crit_min, chain = plan_waves(cards)
        assert waves == [["T1", "T5", "T6"], ["T2", "T3"], ["T4"]], waves
        assert crit_min == 70 and chain == ["T1", "T2", "T4"], (crit_min, chain)
        try:
            plan_waves({"T1": {"deps": ["T2"], "minutes": 1}, "T2": {"deps": ["T1"], "minutes": 1}})
            raise AssertionError("debía detectar el ciclo")
        except ValueError as e:
            assert "circular" in str(e)

        # reglas de modelo: tarea > área > crítica > sonnet
        (docs / "modelos.md").write_text("# Modelos\n- área:ui -> opus   (lo visual es clave)\n- T6 -> sonnet\n"
                                         "- rol:code-reviewer -> sonnet\n", encoding="utf-8")
        rules = model_rules(docs)
        assert rules == {"area:ui": "opus", "t6": "sonnet", "rol:code-reviewer": "sonnet"}, rules
        ui = {"area": "ui", "critical": False}
        assert dev_model("T5", ui, rules) == "opus"
        assert dev_model("T6", ui, rules) == "sonnet"  # la regla de la tarea gana a la del área
        assert dev_model("T7", {"area": "backend", "critical": True}, rules) == "opus"
        assert dev_model("T7", {"area": "backend", "critical": False}, rules, codex=False) == "sonnet"
        assert dev_model("T8", {"area": "backend", "critical": False, "security": False}, rules, codex=True) == "sonnet"
        routine = {"area": "backend", "critical": False, "security": False}
        assert dev_model("T7", routine, {}, codex=True) == "codex"
        assert review_model("T7", routine, {}, codex=True) == "opus"  # Codex escribe, Claude revisa
        assert dev_model("T8", routine, {}, codex=True) == "sonnet"
        assert review_model("T8", routine, {}, codex=True) == "codex-alto"  # Claude escribe, Codex revisa
        assert dev_model("T9", routine, {}, codex=True) == "sonnet"
        assert review_model("T9", routine, {}, codex=True) == "opus"  # una de cada tres, solo Claude
        for card in (routine, {**routine, "security": True}):  # 2 agentes Claude por cada Codex, contando autor y revisor
            used = [m for n in range(1, 7) for m in (dev_model(f"T{n}", card, {}, codex=True), review_model(f"T{n}", card, {}, codex=True))]
            assert sum(m.startswith("codex") for m in used) == 4 and len(used) == 12, used
        assert review_model("T7", {**routine, "critical": True}, {}, codex=True) == "codex-alto"  # Opus escribe
        assert review_model("T7", {**routine, "area": "ui"}, {}, codex=True) == "opus"  # UI: capturas y skills
        assert review_model("T7", {**routine, "security": True}, {}, codex=True) == "opus"
        assert review_model("T7", routine, {}, codex=False) == "opus"
        assert dev_model("T8", {"area": "backend", "critical": False, "security": True}, {}, codex=True) == "codex"
        assert review_model("T8", {"area": "backend", "critical": False, "security": True}, {}, codex=True) == "opus"
        assert dev_model("T7", {"area": "backend", "security": False}, {"rol:developer": "sonnet"}, codex=True) == "sonnet"
        assert dev_model("T9", {"area": "backend", "critical": False, "security": True}, {}, codex=True) == "sonnet"
        ev = HOME / "T9.jsonl"
        ev.write_text("\n".join(json.dumps(e) for e in [{"type": "turn.started"},
            {"type": "item.started", "item": {"type": "command_execution", "command": "pytest -q"}},
            {"type": "turn.completed", "usage": {"input_tokens": 1000, "cached_input_tokens": 800, "output_tokens": 50,
                                                 "reasoning_output_tokens": 10}}]), encoding="utf-8")
        cu = codex_usage(ev)
        assert (cu["input_tokens"], cu["cache_read_input_tokens"], cu["output_tokens"], cu["ctx"]) == (200, 800, 60, 1000), cu
        assert cu["ended"] and cu["last_cmd"] == "pytest -q" and cu["engine"] == "codex"
        assert dev_model("T8", {"area": "ui", "critical": False}, {}) == "opus"  # UI premium: opus por defecto
        assert dev_model("T8", {"area": "ui", "critical": False}, {"area:ui": "sonnet"}) == "sonnet"  # salvo regla
        (docs / "tareas" / "T6.md").write_text("- **Dependencias**: ninguna\n- **Archivos**: app/y.py\n"
                                               "- **Área**: UI\n", encoding="utf-8")
        assert read_card(docs / "tareas" / "T6.md")["area"] == "ui"
        tasks = tasks_state(docs, parse_log(log_path))
        assert "T8" not in ready_tasks(tasks, 10), ready_tasks(tasks, 10)  # sin dependencias legibles no se lanza

        # T9 depende de T0, hecha antes de las fichas: vale lo que digan sus revisiones
        (docs / "tareas" / "T9.md").write_text("- **Dependencias**: T0\n- **Archivos**: app/z.py\n", encoding="utf-8")
        assert "T9" not in ready_tasks(tasks_state(docs, []), 10)
        (docs / "reviews" / "T0-code.md").write_text("VEREDICTO: APROBADO", encoding="utf-8")
        tasks = tasks_state(docs, [])
        assert tasks["T0"]["status"] == "cerrada" and "T9" in ready_tasks(tasks, 10), ready_tasks(tasks, 10)

        assert calibrated({"developer": [100, 200, 300, 400, 500000], "planner": [1, 2]}) == {"developer": 0}
        assert calibrated({"developer": [600_000] * 5}) == {"developer": 900_000}

        # panel: los datos del proyecto de prueba se sirven completos y en JSON válido
        pnl = load_panel()
        pnl.af.HOME = HOME  # el panel carga su propia copia de este módulo
        demo = next(p for p in json.loads(json.dumps(pnl.payload()))["projects"] if p["slug"] == "demo")
        assert "error" not in demo and demo["tasks"] and demo["phases"], demo
        assert "usd" not in demo and demo["tokens"]["input_tokens"] == 250, demo["tokens"]  # tokens, no dólares; incluye R1, sin etiqueta AF
        assert any(a["task"] == "T4" and a["state"] == "INICIO" for a in demo["agents"]), demo["agents"]
        # portal: junta los equipos; un proyecto en dos equipos se queda con el dato más reciente
        srv = HOME / "srv"
        srv.mkdir()
        for name, age, slug in (("pc", 30, "a"), ("mac", 5, "a"), ("mac2", 900, "b")):
            f = srv / f"data-{name}.json"
            f.write_text(json.dumps({"updated": name, "projects": [{"slug": slug, "agents": [], "from": name}]}), encoding="utf-8")
            os.utime(f, (pnl.time.time() - age,) * 2)
        merged = pnl.file_payload(srv / "data.json")
        assert {s["name"] for s in merged["sources"]} == {"pc", "mac", "mac2"}, merged
        assert [(x["slug"], x["source"]) for x in merged["projects"]] == [("a", "mac"), ("b", "mac2")], merged
        # sin log: faltan ~ mediana de los terminados (20 min) menos lo que lleva (5 min)
        t = pnl.time.time()
        run = lambda ago, took, ended: {**dict.fromkeys(KINDS, 0), "mtime": t - ago * 60, "start": t - (ago + took) * 60,
                                        "ended": ended, "ctx": 0, "last_tool": None, "last_cmd": ""}
        rows_g = [("g", f"R{i}", "x", run(60, m, True)) for i, m in enumerate((10, 20, 30))] + [("g", "R9", "y", run(0, 5, False))]
        guessed = next(a for a in pnl.agents_for("g", [], rows_g) if a["task"] == "R9")
        assert guessed["eta"] == 15 and guessed["eta_guess"], guessed
        # vigilar: solo avisa de lo que requiere atención
        sample = {"projects": [{"slug": "a", "name": "A", "idle": 45,
                                "tasks": [{"id": "T1", "status": "cerrada", "ready": False},
                                          {"id": "T2", "status": "pendiente", "ready": True},
                                          {"id": "T3", "status": "BLOQUEADA", "ready": False}],
                                "agents": [{"task": "T1", "role": "security-reviewer", "state": "PARADO", "ago": 70, "live": False, "pct": 120},
                                           {"task": "T4", "role": "developer", "state": "PARADO", "ago": 40, "live": False, "pct": 50}]}]}
        got = alerts_from(sample, remote_stale_s=600)
        assert len(got) == 4 and "T4 developer parado" in got[0] and "bloqueadas: T3" in got[1] \
            and "1 tareas listas (T2)" in got[2] and "10 min" in got[3], got  # T1 parado pero cerrada: no avisa
        live = {"name": "Y", "slug": "y", "tasks": [], "agents": [
            {"task": "R2", "role": "alta", "state": "EN CURSO", "live": True, "ctx": 120_000, "untagged": True}]}
        got = alerts_from({"projects": [live]})
        assert len(got) == 2 and "120k de contexto" in got[0] and "sin etiqueta AF" in got[1], got
        assert alerts_from({"projects": []}) == []
        # hooks: se añaden sin tocar los del usuario, no se duplican y se quitan limpios
        mine = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo mio"}]}]}, "model": "x"}
        once = with_hooks(json.loads(json.dumps(mine)), "py af.py latido")
        assert len(once["hooks"]["Stop"]) == 2 and set(once["hooks"]) == set(HOOK_EVENTS), once
        assert with_hooks(json.loads(json.dumps(once)), "py af.py latido") == once  # idempotente
        assert with_hooks(once, "py af.py latido", remove=True) == mine
        ssh_cfg = "Host otro\n  HostName x\nHost af-portal nas\n  HostName 192.0.2.10\n"
        assert has_ssh_alias(ssh_cfg, "af-portal") and not has_ssh_alias("Host af-portal2\n", "af-portal")
        assert capture_targets("T3-inicio", [1440, 390], False) == [(1440, 900, "T3-inicio-1440.png"), (390, 844, "T3-inicio-390.png")]
        assert capture_targets("m", [1440], True) == [(1440, 900, "m-1440-oscuro.png")]
        # MCP: se añade "rea" sin tocar los demás servidores, y no se reescribe un JSON con comentarios
        mj = HOME / "mcp.json"
        mj.write_text('{"servers": {"otro": {"command": "x"}}}', encoding="utf-8")
        entry = {"type": "stdio", "command": "npx", "args": ["-y", REA_PACKAGE, "--mcp"]}
        assert merge_mcp_json(mj, "servers", entry, check=True) == "FALTA"
        assert merge_mcp_json(mj, "servers", entry, check=False) == "configurado"
        saved = json.loads(mj.read_text(encoding="utf-8"))["servers"]
        assert saved["otro"] == {"command": "x"} and saved["rea"] == entry and (HOME / "mcp.json.bak").exists()
        assert merge_mcp_json(mj, "servers", entry, check=True) == "OK"
        assert merge_mcp_json(mj, "servers", {**entry, "args": ["otro"]}, check=False) == OWN
        assert json.loads(mj.read_text(encoding="utf-8"))["servers"]["rea"] == entry
        assert merge_mcp_json(mj, "servers", {**entry, "args": ["otro"]}, check=False, force=True) == "configurado"
        assert merge_mcp_json(mj, "servers", entry, check=False, force=True) == "configurado"
        mj.write_text('{ // comentario\n "servers": {} }', encoding="utf-8")
        assert "comentarios" in merge_mcp_json(mj, "servers", entry, check=False)
        sample["projects"][0]["agents"] = [{"task": "T1-fix2", "role": "developer", "state": "PARADO", "ago": 43, "live": False, "pct": 10}]
        assert not any("T1-fix2" in a for a in alerts_from(sample)), alerts_from(sample)  # relanzamiento de una tarea cerrada

        # tiempo restante: lo estimado menos lo transcurrido; sin estimación del agente, la de la ficha
        assert [pnl.minutes_in(x) for x in ("~15 min", "1,5 h", "~8", "-", "", None)] == [15, 90, 8, None, None, None]
        assert pnl.time_left("~15 min", 10, None, None) == 5
        assert pnl.time_left("~15 min", 23, None, None) == -8          # va retrasado
        assert pnl.time_left("-", 3, 45, 20) == 25                     # sin estimación: ficha dev ~45 menos 20 trabajados
        assert pnl.time_left(None, None, None, 5) is None
        (docs / "tareas" / "T6.md").write_text("- **Estimación:** dev ~45 · code ~10 · sec ~8 · total ~63 min\n", encoding="utf-8")
        assert [pnl.card_minutes(docs, "T6", r) for r in ("developer", "code-reviewer", "security-reviewer", "planner")] == [45, 10, 8, None]
        (docs / "tareas" / "T6.md").write_text("- **Aceptación:** un pago mayor que el saldo devuelve 422.\n"
                                               "- **Estimación:** dev ~100 · code ~18 · total ~135 min\n", encoding="utf-8")
        assert pnl.card_minutes(docs, "T6", "developer") == 100  # caso real: no confundir "devuelve 422" con dev

        # animación: la última herramienta del transcript decide adónde camina el agente
        tj = HOME / "tools.jsonl"
        tool = lambda name, cmd=None: {"message": {"role": "assistant", "id": name, "content": [
            {"type": "tool_use", "name": name, "input": {"command": cmd} if cmd else {}}]}}
        tj.write_text("\n".join(json.dumps(x) for x in (tool("Read"), tool("Bash", "uv run pytest -q"))), encoding="utf-8")
        assert (usage(tj)["last_tool"], usage(tj)["last_cmd"]) == ("Bash", "uv run pytest -q")
        tj.write_text(json.dumps({"message": {"role": "assistant", "content": [{"type": "text", "text": "Listo"}]}}), encoding="utf-8")
        assert usage(tj)["last_tool"] is None  # escribiendo su respuesta: pensando
        # turno terminado (end_turn) frente a trabajando: caso real, el archivo cambia aunque el agente haya acabado
        end = {"message": {"role": "assistant", "stop_reason": "end_turn", "content": [{"type": "text", "text": "hecho"}]}}
        resume = {"message": {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}}
        tj.write_text(json.dumps(end), encoding="utf-8")
        assert usage(tj)["ended"] is True
        tj.write_text(json.dumps(end) + "\n" + json.dumps(resume), encoding="utf-8")
        assert usage(tj)["ended"] is False  # lo reactivaron: vuelve a trabajar
        act = pnl.activity
        assert act("EN CURSO", True, "Bash", "uv run pytest -q") == "ejecutar"
        assert act("EN CURSO", True, "Bash", "cd /e/wt/x && grep -n foo app") == "leer"  # leer con la shell es leer
        assert act("EN CURSO", True, "Grep") == "leer" and act("EN CURSO", True, "Edit") == "escribir"
        assert act("EN CURSO", True, None) == "pensar" and act("EN CURSO", True, "SendMessage") == "hablar"
        assert act("ESPERANDO", False, "Bash") == "cafe" and act("PARADO", False, "Edit") == "dormir"
        assert act("FIN", False, "Edit") == "salir"

        # tiempo que falta del proyecto: dependencias, paralelismo y calibración con lo real
        mk = lambda st, deps, m: {"status": st, "deps": deps, "minutes": m}
        log_e = lambda t, s, h: {"hora": f"2026-01-01T{h}", "tarea": t, "agente": "developer", "estado": s, "que": "", "restante": ""}
        closed = {f"C{i}": mk("cerrada", [], 60) for i in range(3)}  # estimadas en 60, tardaron 30: factor 0,5
        ents = [x for i in range(3) for x in (log_e(f"C{i}", "INICIO", "10:00:00"), log_e(f"C{i}", "FIN", "10:30:00"))]
        tks = {**closed, "T1": mk("pendiente", [], 100), "T2": mk("pendiente", ["T1"], 100),
               "T3": mk("en curso", [], 80), "T4": mk("BLOQUEADA", [], 50)}
        got = pnl.project_eta(tks, ents, [{"task": "T3", "eta": 12}], parallel=4)
        assert got == {"minutes": 100, "factor": 0.5, "samples": 3, "open": 3, "blocked": 1}, got  # T1 50 + T2 50 en cadena
        assert pnl.project_eta({"T9": mk("cerrada", [], 10)}, [], []) is None  # nada abierto
        assert pnl.task_real_minutes([log_e("X", "INICIO", "10:00:00")], "X") is None  # sin FIN todavía

        # el transcript manda sobre el log: casos vistos en un proyecto real
        import time as _t
        now_ts, old_ts = _t.time(), _t.time() - 3600
        entries = [{"hora": datetime.now().isoformat(timespec="seconds"), "tarea": "T16", "agente": "developer",
                    "estado": "FIN", "que": "entregado", "restante": "~150 min"},  # caso real: tiempo total, no lo que falta
                   {"hora": "2026-01-01T10:00:00", "tarea": "T21", "agente": "security-reviewer", "estado": "ESPERANDO", "que": "aviso", "restante": "0"}]
        rows = [("x", "T16", "developer", {**dict.fromkeys(KINDS, 0), "usd": 0, "model": None, "mtime": now_ts}),
                ("x", "T21", "security-reviewer", {**dict.fromkeys(KINDS, 0), "usd": 0, "model": None, "mtime": old_ts}),
                ("x", "T30", "developer", {**dict.fromkeys(KINDS, 0), "usd": 0, "model": None, "mtime": now_ts})]
        got = {a["task"]: (a["state"], a["live"]) for a in pnl.agents_for("x", entries, rows)}
        assert got == {"T16": ("EN CURSO", True),     # reactivado con SendMessage sin escribir en el log
                       "T21": ("PARADO", False),      # el log dice "esperando" pero lleva una hora quieto
                       "T30": ("EN CURSO", True)}, got  # trabajando aunque aún no haya escrito en el log
        ended_rows = [("x", "T50", "developer", {**dict.fromkeys(KINDS, 0), "usd": 0, "model": None, "mtime": now_ts, "ended": True})]
        ended_entries = [{"hora": datetime.now().isoformat(timespec="seconds"), "tarea": "T50", "agente": "developer",
                          "estado": "EN CURSO", "que": "tests", "restante": "~5 min"}]
        a50 = pnl.agents_for("x", ended_entries, ended_rows)[0]
        assert (a50["state"], a50["live"]) == ("ESPERANDO", False), a50  # terminó el turno sin escribir FIN
        ghost = [{"hora": "2026-01-01T10:00:00", "tarea": "T60", "agente": "developer", "estado": "INICIO", "que": "ciclo 2", "restante": "~30 min"}]
        assert pnl.agents_for("x", ghost, [])[0]["state"] == "PARADO"  # sin transcript y con el log viejo: no está trabajando
        etas = {a["task"]: a["eta"] for a in pnl.agents_for("x", entries, rows)}
        assert etas["T16"] is None, etas  # el "~150 min" del FIN era el tiempo total: no se muestra como "faltan 147"
        # modo servidor: contraseña con PBKDF2 y datos desde archivo
        import base64
        line = pnl.auth_line("admin", "s3cr3to")
        basic = lambda u, p: "Basic " + base64.b64encode(f"{u}:{p}".encode()).decode()
        assert pnl.check_auth(basic("admin", "s3cr3to"), line)
        assert not pnl.check_auth(basic("admin", "otra"), line) and not pnl.check_auth(basic("otro", "s3cr3to"), line)
        assert not pnl.check_auth(None, line) and not pnl.check_auth("Basic !!!", line)
        data_file = HOME / "data.json"
        assert pnl.file_payload(data_file)["projects"] == []  # aún no ha llegado nada
        data_file.write_text(json.dumps({"updated": "x", "projects": [demo]}), encoding="utf-8")
        assert pnl.file_payload(data_file)["projects"][0]["slug"] == "demo" and pnl.file_payload(data_file)["stale_s"] <= 1
        # puerto ocupado: el segundo servidor debe fallar en vez de compartir el puerto en silencio
        first = pnl.Server(("127.0.0.1", 0), pnl.Handler)
        try:
            pnl.Server(("127.0.0.1", first.server_address[1]), pnl.Handler).server_close()
            raise AssertionError("dos paneles compartieron el mismo puerto")
        except OSError:
            pass
        finally:
            first.server_close()
    print("selftest OK")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("status", [])
    commands = {"register": register, "status": status, "tokens": tokens, "budget": budget, "log": log,
                "estado": estado, "calibrar": calibrar, "olas": olas, "selftest": selftest,
                "panel": run_panel, "publicar": publicar, "vigilar": vigilar, "mcp": mcp, "captura": captura, "codex": codex,
                "autoarranque": autoarranque, "latido": latido, "hooks": hooks_cmd, "conectar": conectar}
    if cmd != "selftest":
        load_budgets()
    if cmd not in commands:
        sys.exit(__doc__)
    commands[cmd](*args)
