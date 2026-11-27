#!/usr/bin/env python3
"""Panel visual de app-factory. Solo lectura. Por defecto solo en este equipo (127.0.0.1); en modo servidor
(AF_PANEL_HOST + AF_PANEL_DATA, y AF_PANEL_AUTH para contraseña o AF_PANEL_PUBLIC=1 para ir sin ella) escucha en la red
y sirve los datos que envía `af.py publicar`.

Uso: af.py panel [puerto]   (por defecto 47321; si está ocupado, prueba los 9 siguientes y dice cuál usa)
"""
import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import sys
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import af  # noqa: E402

HTML = Path(__file__).with_name("panel.html")
DEFAULT_PORT = 47321  # poco habitual: 8000/8080/8765 suelen estar cogidos por otros servidores de desarrollo
SHOW_FINISHED_MIN = 15  # un agente que acaba de terminar sigue visible un rato, con su check
LIVE_S = 120  # transcript escrito hace menos de esto: el agente está vivo, diga lo que diga el log
STALLED_MIN = 30  # el log dice "trabajando" pero el transcript lleva este tiempo quieto: está parado
_cache = {"at": 0.0, "rows": []}


def usage_rows():
    # collect() recorre todos los transcripts de Claude Code: se cachea para no repetirlo en cada refresco
    if time.time() - _cache["at"] > 15:
        _cache.update(at=time.time(), rows=af.collect())
    return _cache["rows"]


ROLE_KEY = {"developer": "dev", "code-reviewer": "code", "security-reviewer": "sec"}  # claves de la estimación de la ficha


def minutes_in(text):
    """"~15 min" -> 15, "1,5 h" -> 90, "~8" -> 8; sin cifra ("-", "") -> None."""
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(h|hora|min|m)?\b", text or "", re.I)
    if not m:
        return None
    value = float(m[1].replace(",", "."))
    return round(value * 60) if (m[2] or "").lower().startswith("h") else round(value)


def card_minutes(docs, task, role):
    """Estimación de la ficha para ese rol: "dev ~45 · code ~10 · sec ~8"."""
    card = Path(docs) / "tareas" / f"{task}.md" if docs else None
    if not card or not card.exists() or role not in ROLE_KEY:
        return None
    # solo en la línea de la estimación: en el resto de la ficha "dev" puede ser "devuelve 422" (caso real)
    line = re.search(r"^.*estimaci[óo]n.*$", card.read_text(encoding="utf-8", errors="ignore"), re.I | re.M)
    m = re.search(rf"\b{ROLE_KEY[role]}\w*\W{{0,3}}(\d+)", line[0], re.I) if line else None
    return int(m[1]) if m else None


def last_start(entries, task, role):
    """Minutos desde el último INICIO de ese agente (su vuelta actual de trabajo)."""
    starts = [e["hora"] for e in entries if e["tarea"] == task and e["agente"] == role and e["estado"] == "INICIO"]
    try:
        return (datetime.now() - datetime.fromisoformat(starts[-1])).total_seconds() / 60 if starts else None
    except ValueError:
        return None


def time_left(reported, reported_ago, card_min, since_start):
    """Lo que dijo el agente menos lo que ha pasado desde que lo dijo; si no dijo nada, la ficha menos lo trabajado.
    Negativo = va retrasado sobre su propia estimación."""
    said = minutes_in(reported)
    if said is not None and reported_ago is not None:
        return round(said - reported_ago)
    if card_min is not None and since_start is not None:
        return round(card_min - since_start)
    return None


TOOL_ACTIVITY = {
    "Read": "leer", "Grep": "leer", "Glob": "leer", "WebFetch": "leer", "WebSearch": "leer", "ToolSearch": "leer",
    "Skill": "leer", "Edit": "escribir", "Write": "escribir", "NotebookEdit": "escribir",
    "Bash": "ejecutar", "PowerShell": "ejecutar", "Monitor": "ejecutar", "TaskStop": "ejecutar", "SendMessage": "hablar",
}
# Muchos agentes leen con la shell: esos comandos cuentan como "leer", no como "ejecutar"
READ_CMD = re.compile(r"^(?:cd [^&;]*(?:&&|;)\s*)?(?:grep|rg|cat|sed -n|head|tail|ls|find|wc|tree|"
                      r"git (?:log|show|diff|status|blame|grep)|Get-Content|Select-String|Get-ChildItem)\b", re.I)


def activity(state, live, last_tool, last_cmd=""):
    """Qué está haciendo el agente, para moverlo por la oficina del panel."""
    if state == "FIN":
        return "salir"
    if state == "PARADO":
        return "dormir"
    if not live:
        return "cafe" if state == "ESPERANDO" else "pensar"
    act = TOOL_ACTIVITY.get(last_tool, "pensar")
    if act == "ejecutar" and READ_CMD.match((last_cmd or "").strip()):
        return "leer"
    return act


def task_real_minutes(entries, tid):
    """Del primer INICIO al último FIN de la tarea, entre todos sus agentes."""
    starts = [e["hora"] for e in entries if e["tarea"] == tid and e["agente"] != "orquestador" and e["estado"] == "INICIO"]
    ends = [e["hora"] for e in entries if e["tarea"] == tid and e["agente"] != "orquestador" and e["estado"] == "FIN"]
    try:
        minutes = (datetime.fromisoformat(max(ends)) - datetime.fromisoformat(min(starts))).total_seconds() / 60
    except ValueError:  # sin INICIO o sin FIN (max/min de lista vacía) o fecha ilegible
        return None
    return minutes if minutes > 0 else None


def project_eta(tasks, entries, agents, parallel=4):
    """Minutos que faltan para terminar las tareas abiertas, con dependencias y `parallel` tareas a la vez.

    Las estimaciones de las fichas se corrigen con lo que han tardado de verdad las tareas cerradas
    (con 3 o más muestras); las tareas en curso cuentan lo que dicen sus agentes que les falta."""
    pairs = [(task_real_minutes(entries, t), v["minutes"]) for t, v in tasks.items() if v["status"] == "cerrada" and v.get("minutes")]
    pairs = [(real, est) for real, est in pairs if real]
    factor = min(3.0, max(0.3, sum(r for r, _ in pairs) / sum(e for _, e in pairs))) if len(pairs) >= 3 else 1.0
    agent_left = {}
    for a in agents:
        if a.get("eta") is not None:
            agent_left[a["task"]] = max(agent_left.get(a["task"], 0), a["eta"])
    cards = {}
    for tid, t in tasks.items():
        if "minutes" not in t or t["status"] in ("cerrada", "BLOQUEADA"):
            continue  # cerradas no suman; las bloqueadas no avanzan sin intervención y se cuentan aparte
        est = (t["minutes"] or 30) * factor
        if t["status"] == "en curso":
            est = agent_left.get(tid, est / 2)  # sin estimación de sus agentes: la mitad de lo previsto
        cards[tid] = {"deps": t["deps"], "minutes": max(1, round(est))}
    if not cards:
        return None
    try:
        _, critical, _ = af.plan_waves(cards)
    except ValueError:
        return None
    total = sum(c["minutes"] for c in cards.values())
    return {"minutes": round(max(critical, total / parallel)), "factor": round(factor, 2), "samples": len(pairs),
            "open": len(cards), "blocked": sum(1 for t in tasks.values() if t["status"] == "BLOQUEADA")}


def agents_for(slug, entries, rows, docs=None):
    # El log dice qué hace cada agente, pero solo si el agente lo escribe (al continuarlo con SendMessage a veces
    # no lo hace). El transcript se escribe siempre: manda sobre el log para decidir si está vivo o parado.
    usage = {}
    for s, task, role, u in rows:
        if s == slug and role != "orquestador" and ((task, role) not in usage or u["mtime"] > usage[(task, role)]["mtime"]):
            usage[(task, role)] = u
    extra = af.granted(slug)
    # agentes que no escriben en el log: se estima con la mediana de lo que tardaron los ya terminados del proyecto
    done = sorted((u["mtime"] - u["start"]) / 60 for s, _, r, u in rows
                  if s == slug and r != "orquestador" and u.get("ended") and u.get("start"))
    typical = done[len(done) // 2] if len(done) >= 3 else None
    latest = {}
    for e in entries:
        if e["agente"] != "orquestador" and e["estado"] != "PRESUPUESTO":
            latest[(e["tarea"], e["agente"])] = e
    now, now_ts = datetime.now(), time.time()
    agents = []
    # sin log, el transcript es lo único que hay: se enseña mientras pueda seguir trabajando (un comando largo no escribe)
    for key in latest.keys() | {k for k, u in usage.items() if now_ts - u["mtime"] < STALLED_MIN * 60}:
        task, role = key
        e, u = latest.get(key), usage.get(key)
        idle_min = (now_ts - u["mtime"]) / 60 if u else None
        # vivo = en mitad de un turno: el archivo cambia también después de terminar, así que no basta con la hora
        ended = bool(u and u.get("ended"))
        live = idle_min is not None and idle_min * 60 < LIVE_S and not ended
        try:
            log_min = (now - datetime.fromisoformat(e["hora"])).total_seconds() / 60 if e else None
        except ValueError:
            log_min = None
        state, what = (e["estado"], e["que"]) if e else ("EN CURSO", "trabajando (aún no ha escrito en el log)")
        if live and state == "FIN":
            state, what = "EN CURSO", f"continuado tras: {what}"  # lo reactivaron para corregir
        # sin transcript (se lanzó y se sustituyó al momento, caso real T33-fix2) cuenta la edad de su línea en el log
        elif not live and state != "FIN" and (idle_min if idle_min is not None else log_min or 0) > STALLED_MIN:
            state = "PARADO"
        elif ended and e is None:  # sin log (agente sin AF): turno terminado = trabajo terminado
            state, what = "FIN", "terminado"
        elif ended and state in ("INICIO", "EN CURSO"):
            state, what = "ESPERANDO", f"turno terminado, esperando al orquestador: {what}"  # no escribió FIN
        shown_min = log_min if e else idle_min
        if state == "FIN" and not live and (shown_min is None or shown_min > SHOW_FINISHED_MIN):
            continue
        limit = extra.get(key, af.BUDGETS.get(role))
        ago = idle_min if idle_min is not None else log_min
        eta = None
        # tras un FIN, el último campo del log es el tiempo total, no lo que falta: sin nuevo INICIO no hay estimación
        if state in ("INICIO", "EN CURSO", "ESPERANDO") and not (e and e["estado"] == "FIN"):
            start = last_start(entries, task, role)
            eta = time_left(e["restante"] if e else None, log_min, card_minutes(docs, task, role), start)
        guess = eta is None and e is None and live and typical is not None and bool(u.get("start"))
        if guess:
            eta = round(typical - (now_ts - u["start"]) / 60)
        agents.append({
            "eta_guess": guess,
            "task": task, "role": role, "state": state, "what": what, "remaining": e["restante"] if e else "",
            "ago": None if ago is None else round(ago), "live": live, "model": (u or {}).get("model"),
            "pct": round(100 * af.cost(u) / limit) if u and limit else None,
            "tokens": sum(u[k] for k in af.KINDS) if u else None, "eta": eta, "ctx": (u or {}).get("ctx"), "untagged": bool((u or {}).get("untagged")),
            "activity": activity(state, live, (u or {}).get("last_tool"), (u or {}).get("last_cmd")),
        })
    order = {"EN CURSO": 0, "INICIO": 0, "ESPERANDO": 1, "PARADO": 2, "FIN": 3}
    return sorted(agents, key=lambda a: (order.get(a["state"], 1), af.tid_key(a["task"])))


def project_data(slug, path, rows):
    snap = af.snapshot(path)
    tasks = snap["tasks"]
    ready = set(af.ready_tasks(tasks, 4)) if tasks else set()
    cards = {t: v for t, v in tasks.items() if "minutes" in v}  # sin las dependencias que no tienen ficha
    waves = None
    if cards:
        try:
            w, crit, chain = af.plan_waves(cards)
            total = sum(c["minutes"] or 30 for c in cards.values())
            waves = {"waves": w, "crit_pct": round(100 * crit / total), "chain": chain}
        except ValueError as e:
            waves = {"error": str(e)}
    rules = af.model_rules(snap["docs"])
    agents = agents_for(slug, snap["entries"], rows, snap["docs"])
    mine = [u for s, _, _, u in rows if s == slug and u.get("engine") != "codex"]  # Codex es otro cupo: aparte
    codex_rows = [u for s, _, _, u in rows if s == slug and u.get("engine") == "codex"]
    return {
        "slug": slug, "name": af.project_name(slug), "path": str(path), "next": snap["next"],
        "phases": [{"name": name, "mark": mark} for mark, (_, name) in zip(snap["marks"], af.PHASES)],
        "idle": None if snap["idle"] is None else round(snap["idle"]),
        # con suscripción no se paga por token: se muestran los tokens procesados, no dólares
        "tokens": {k: sum(u[k] for u in mine) for k in af.KINDS},
        "codex_tokens": sum(u[k] for u in codex_rows for k in af.KINDS),
        "agents": agents, "eta": project_eta(tasks, snap["entries"], agents),
        "tasks": [{"id": t, "status": v["status"], "sub": v.get("sub"), "critical": v.get("critical"),
                   "security": v.get("security"), "ready": t in ready,
                   "model": af.dev_model(t, v, rules) if "minutes" in v else None,
                   "reviewer": af.review_model(t, v, rules) if "minutes" in v else None}
                  for t, v in sorted(tasks.items(), key=lambda kv: af.tid_key(kv[0]))],
        "legacy": snap["legacy"], "waves": waves,
    }


def payload():
    rows = usage_rows()
    projects = []
    for slug, path in af.registry().items():
        try:
            projects.append(project_data(slug, path, rows))
        except Exception as e:  # un proyecto roto no debe tumbar el panel de los demás
            projects.append({"slug": slug, "name": af.project_name(slug), "path": str(path), "error": f"{type(e).__name__}: {e}"})
    # proyectos que no son de app-factory pero tienen agentes recientes: solo su oficina y sus tokens
    for slug in sorted({s for s, _, _, u in rows if u.get("free")}):
        cwd = next(u["cwd"] for s, _, _, u in rows if s == slug and u.get("cwd"))
        agents = agents_for(slug, [], rows)
        mine = [u for s, _, _, u in rows if s == slug]
        projects.append({"slug": slug, "name": Path(cwd).name, "path": cwd, "free": True, "next": None,
                         "phases": [], "tasks": [], "agents": agents, "eta": None, "codex_tokens": 0,
                         "idle": round(min((time.time() - u["mtime"]) / 60 for u in mine)),
                         "tokens": {k: sum(u[k] for u in mine) for k in af.KINDS}})
    return {"updated": datetime.now().strftime("%H:%M:%S"), "projects": projects}


# Modo servidor (portal, p. ej. una Raspberry Pi): los datos llegan por SSH a un archivo y la página exige contraseña.
DATA_FILE = os.environ.get("AF_PANEL_DATA")  # si está, /api sirve este archivo en vez de calcular los datos
AUTH_FILE = os.environ.get("AF_PANEL_AUTH")  # "usuario:sal_hex:hash_hex" (PBKDF2-SHA256)
PBKDF2_ROUNDS = 200_000


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS).hex()


def auth_line(user, password):
    salt = secrets.token_bytes(16)
    return f"{user}:{salt.hex()}:{hash_password(password, salt)}"


def check_auth(header, line):
    """header: valor de la cabecera Authorization. line: contenido de AUTH_FILE."""
    if not header or not header.startswith("Basic "):
        return False
    try:
        user, _, password = base64.b64decode(header[6:]).decode("utf-8").partition(":")
        want_user, salt, want_hash = line.strip().split(":")
    except (ValueError, UnicodeDecodeError, binascii.Error):
        return False
    ok_user = hmac.compare_digest(user, want_user)
    ok_pass = hmac.compare_digest(hash_password(password, bytes.fromhex(salt)), want_hash)
    return ok_user and ok_pass


def file_payload(path):
    """Junta lo que publica cada equipo (data-<equipo>.json). Un proyecto en dos equipos: gana el dato más reciente."""
    p = Path(path)
    files = sorted(p.parent.glob("data-*.json")) or ([p] if p.exists() else [])
    if not files:
        return {"updated": "sin datos todavía", "projects": [], "stale_s": None, "sources": []}
    now, sources, best = time.time(), [], {}
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue  # a medio escribir: se lee en el siguiente refresco
        name = f.stem[5:] if f.stem.startswith("data-") else "PC"
        age = round(now - f.stat().st_mtime)
        sources.append({"name": name, "stale_s": age, "updated": data.get("updated")})
        for proj in data.get("projects", []):
            if proj["slug"] not in best or age < best[proj["slug"]][0]:
                best[proj["slug"]] = (age, {**proj, "source": name})
    order = [s for s, _ in sorted(best.items(), key=lambda kv: kv[1][1].get("free", False))]  # los de app-factory, primero
    return {"updated": max((s["updated"] or "" for s in sources), default=""), "sources": sources,
            "stale_s": min((s["stale_s"] for s in sources), default=None), "projects": [best[s][1] for s in order]}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if AUTH_FILE and not check_auth(self.headers.get("Authorization"), Path(AUTH_FILE).read_text(encoding="utf-8")):
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="App Factory", charset="UTF-8"')
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path.startswith("/api"):
            data = file_payload(DATA_FILE) if DATA_FILE else payload()
            body, ctype = json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8"
        elif self.path in ("/", "/index.html"):
            body, ctype = HTML.read_bytes(), "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # sin ruido en la consola por cada refresco


class Server(ThreadingHTTPServer):
    # En Windows, SO_REUSEADDR deja que dos programas compartan puerto y el panel arrancaría "bien" sin recibir
    # nada: se pide uso exclusivo, para que un puerto ocupado dé error y se pruebe el siguiente.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def serve(port=DEFAULT_PORT):
    af.load_budgets()
    # Solo se escucha en la red en modo servidor y con contraseña; si no, únicamente en esta máquina.
    host = os.environ.get("AF_PANEL_HOST", "127.0.0.1")
    # en la red, sin contraseña solo si se pide explícitamente (red local de confianza, panel informativo)
    if host != "127.0.0.1" and not AUTH_FILE and os.environ.get("AF_PANEL_PUBLIC") != "1":
        sys.exit("Para escuchar en la red hace falta AF_PANEL_AUTH (contraseña) o AF_PANEL_PUBLIC=1 (sin contraseña).")
    for candidate in range(int(port), int(port) + 10):
        try:
            httpd = Server((host, candidate), Handler)
            break
        except OSError:
            continue
    else:
        sys.exit(f"Los puertos {port}-{int(port) + 9} están ocupados. Indica otro: af.py panel <puerto>")
    print(f"Panel de app-factory en http://{host}:{candidate}  (Ctrl+C para cerrarlo)", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    serve(*sys.argv[1:2])
