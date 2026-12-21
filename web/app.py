"""Web UI + API.  Run from the repo root:   uv run uvicorn web.app:app --reload --port 8000

Every request carries a client id — a random secret the browser tab keeps — and everything that client makes lives
under working-files/jobs/<client>/, so several people can use one server without seeing each other's work.

POST /api/slice        multipart: client, mode, params=<json>, and one of  model=<file> | example=<name> | job=<id> (re-slice the same model)
                       → {job, plan (with 3D facets + sheet placement), sheets: [svg…], estimate: {total, sheets} (cut/score/engrave mm, pierces), model: url of the processed mesh (STL)}
GET  /api/modes        mode schemas (drive the form)
GET  /api/examples     bundled test models
GET  /api/project      {version}: the project file layout this server writes (and the page saves)
GET  /api/session?client=<id>                                                  → what that client sliced last
GET  /api/progress?client=<id>                                                 → the stage the client's slice is in; model and
                       parts: where its preview mesh and its parts before nesting (the plan with `partial`: true) are, once written
GET  /api/job/{client}/{job}/export?fmt=svg,dxf,pdf,eps&labels=1&per_piece=0&grouped=1   → zip of cut files
GET  /api/job/{client}/{job}/stl?part=<label>                                  → assembled solid (or one part) as STL
GET  /api/job/{client}/{job}/step?part=<label>                                 → the same as STEP: true solids for CAD
GET  /api/job/{client}/{job}/key?units=mm                                      → the assembly key, as text
GET  /api/job/{client}/{job}/standoffs?fit=0                                   → the standoffs' 3MF (fit=1: the fit test's)
GET  /api/job/{client}/{job}/contents?<proto's settings>                       → {print_set: [names in the zip], fit_standoffs: n}

Only with LAMINA_LIBRARY=<folder> set (the library kept by this server, for every browser; 404 without it), and only
on this server's own names (403 else: library_host):
GET    /api/library                      → {name, problem, files: [{file, size, mtime}]}: the project files in the folder
GET    /api/library/<file>               → the file as it is
PUT    /api/library/<file>[?expect=absent | ?size=&mtime=]  body=text  → {size, mtime}; 412 when the file is no longer
                                           what the page compared (not there / exactly that size and mtime)
DELETE /api/library/<file>[?size=&mtime=] → {removed}: with size and mtime, only while the file still has them
"""

from __future__ import annotations
import asyncio, base64, contextlib, errno, hashlib, io, ipaddress, itertools, json, os, pathlib, re, shutil, stat, sys, tempfile, threading, time, zipfile
from typing import Literal
from fastapi import Depends, FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response, StreamingResponse
from core import progress as build_progress
from core.plan import build, MODES, swap_in
from core.mesh import CAD_SUFFIXES
from core.export import design_name, export, key_text, measure_sheets, svg_doc, items_for_sheet, sheet_title
from core.calibrate import kerf_test
from core.solid import fit_plan, fit_set, fit_sheets, proto_plan, proto_set, solid_bytes, standoff_files

HERE = pathlib.Path(__file__).resolve().parent
# Jobs go under the folder Lamina is started from: the repo, /app in Docker and the browser, the starter's own folder.
JOBS = pathlib.Path("working-files", "jobs").resolve()
JOBS.mkdir(parents=True, exist_ok=True)


def bundled(name):
    """examples/ and CHANGELOG.md sit beside web/ in the repo; the installed package (uvx lamina3d) carries them inside web/."""
    return HERE / name if (HERE / name).exists() else HERE.parent / name


EXAMPLES = bundled("examples")
MESH_SUFFIXES = {".stl", ".obj", ".3mf", ".ply", ".off", ".glb", ".gltf"} | CAD_SUFFIXES
CLIENT_ID = re.compile(r"[A-Za-z0-9_-]{16,64}")  # long enough that nobody guesses somebody else's
JOB_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")  # no dots: these two build every path under jobs/


def inside(base: pathlib.Path, *parts: str, status: int = 400) -> pathlib.Path:
    """A path under `base` built from request values. The ids are matched against CLIENT_ID / JOB_ID first, which admit
    neither a separator nor a dot; this then normalises the joined path and checks it still starts with the base — the
    one shape of check a code scanner recognises, so every path under jobs/ is seen to be safe, not only known to be."""
    p = os.path.normpath(os.path.join(base, *parts))
    if not p.startswith(os.path.normpath(base) + os.sep):
        raise HTTPException(status, "bad path")
    return pathlib.Path(p)


def client_dir(client: str) -> pathlib.Path:
    """The client's own directory. Its id is the only way in — nothing under jobs/ can be listed — so one person's
    models, cut files and session stay out of reach of everyone else on the server."""
    if not CLIENT_ID.fullmatch(client):
        raise HTTPException(400, "bad client id")
    return inside(JOBS, client)


def job_dir(client: str, job: str) -> pathlib.Path:
    if not JOB_ID.fullmatch(job):
        raise HTTPException(400, "bad job id")
    return inside(client_dir(client), job)


TTL = float(os.environ.get("LAMINA_TTL_HOURS", 24)) * 3600  # 0 = never: only "clear my data" deletes
# No cap by default: this server is your own computer, and the only real limit is the memory the slice needs. Set
# LAMINA_MAX_UPLOAD_MB when you put it on a public address, where a stranger's 2 GB scan is not yours to hold.
MAX_UPLOAD = int(float(os.environ.get("LAMINA_MAX_UPLOAD_MB", 0)) * 1e6)
# The library kept by this server, for every browser that opens the page (a Docker volume above all). Unset, and in
# the browser build: the page keeps its projects in the browser or in a folder linked there, and no api/library
# answers. No accounts: whoever can open the page can read, change and delete the projects in this folder.
LIBRARY = pathlib.Path(os.environ["LAMINA_LIBRARY"]).expanduser().resolve() if os.environ.get("LAMINA_LIBRARY") else None
# Names the library also answers on, besides this server's own addresses (own_host): a reverse proxy's domain, say.
# Comma-separated, without a port
HOSTS = {h.strip().lower() for h in os.environ.get("LAMINA_HOSTS", "").split(",") if h.strip()}


def sweep():
    """Drop clients nobody has touched for LAMINA_TTL_HOURS. A closed tab cannot tell us it is gone (and a refresh
    would look the same), so the models, cut files and session of an idle one time out instead of piling up.
    Only directories that are client ids: anything else under jobs/ was put there by someone else and is not ours
    to delete."""
    if TTL <= 0:
        return
    for d in JOBS.iterdir():
        if d.is_dir() and CLIENT_ID.fullmatch(d.name) and d.stat().st_mtime < time.time() - TTL:
            shutil.rmtree(d, ignore_errors=True)


def model_name(jd):
    """The model's own file name: kept in name.txt for uploads (the copy itself is renamed), else the example's."""
    src = pathlib.Path((jd / "source.txt").read_text())
    return (jd / "name.txt").read_text().strip() if (jd / "name.txt").exists() else src.name


def model_b64(jd):
    """The uploaded model by name and as base64: what a project file embeds, so a cut file leads back to its model."""
    src = pathlib.Path((jd / "source.txt").read_text())
    return {"name": model_name(jd), "b64": base64.b64encode(src.read_bytes()).decode()}


@contextlib.asynccontextmanager
async def serving(_app):
    """The parts before nesting go to the page only while the app is served (_parts): a process that just imports this
    module — the tests, the browser build, which puts in its own — keeps core's no-op, and its builds make no second plan."""
    before, build_progress.parts = build_progress.parts, _parts
    if MM_DATA.is_dir():
        _mm_copia_pronto(5)                             # al abrir la app, una copia de lo que haya
    try:
        yield
    finally:
        build_progress.parts = before


app = FastAPI(title="Lamina", lifespan=serving)

# Where the build is up to, so the page can say "sectioning 12 / 29 · 48 %" instead of "slicing…" for a minute. A
# slice runs in the threadpool, one build per thread, so the file to write to rides on the thread that is building.
_building = threading.local()
# Each change on the page sends a slice, and the page throws away all but the newest answer. The server used to
# compute every one to the end anyway, so a slider dragged across five values ran five builds side by side, each five
# times slower under the GIL. Now a client's newer slice stops its older one at the older one's next stage.
_latest: dict[str, int] = {}                       # client → the number of the slice it sent last
_numbers = itertools.count()


class Superseded(Exception):
    """A newer slice of the same client started: nobody is waiting for this one's answer."""


def _superseded():
    if getattr(_building, "client", None) and _latest.get(_building.client) != _building.n:
        raise Superseded


def _url(path):
    """A file the build has written under the jobs tree, as the page fetches it: a new URL each time it is written."""
    return f"/jobs/{pathlib.Path(path).resolve().relative_to(JOBS.resolve()).as_posix()}?v={int(time.time() * 1000)}"


def _report(text, frac, artifact=None):
    _superseded()
    f = getattr(_building, "file", None)
    if f:
        if artifact:              # a file the build has already written, under the jobs tree: the page can fetch it
            _building.model = _url(artifact)
        _building.stage = text, frac
        d = {"progress": text, "frac": frac}
        # the mesh and the parts stay in every later stage too: the page reads this file twice a second, and the stage
        # that wrote the mesh is over in milliseconds — announced once, it would be missed nearly every time
        for k in ("model", "parts"):
            if getattr(_building, k, None):
                d[k] = getattr(_building, k)
        # two slices of one client at once share this file, and a stage half written is not worth failing a build
        # over: all it ever does is draw a progress bar
        with contextlib.suppress(OSError):
            f.write_text(json.dumps(d))


def _parts(plan):
    """The parts, cut and not yet nested (core.progress.parts), beside the job for the 3D view: it draws them while
    the sheets are laid out, nearly half of a slice. Announced at once, in the stage under way: the next stage comes
    only once the nesting is done. A newer slice of the page stops this one here, before its parts are written."""
    _superseded()
    jd = getattr(_building, "job", None)
    if jd:
        text = json.dumps(plan)                    # now: the build's own lists grow after this call
        if swap_in(lambda tmp: tmp.write_text(text), jd / "parts.json"):   # beside, then swapped in: the page may still be reading the last one
            _building.parts = _url(jd / "parts.json")
            _report(*_building.stage)


build_progress.report = _report


@app.get("/api/progress")
def progress(client: str):
    """The stage the client's slice is in. Nothing readable (no build yet, or a stage half written) = empty."""
    try:
        return json.loads((client_dir(client) / "progress.json").read_text())
    except (OSError, ValueError):
        return {}


@app.middleware("http")
async def refuse_oversize_bodies(request, call_next):
    """The upload cap before the body is read: the multipart parser spools the whole request to disk before a handler
    sees it, so a request that announces more than the cap (plus room for the form fields) is refused unread. The
    library has its own cap (library_cap): a project file carries its model as base64, a third bigger than the model."""
    if MAX_UPLOAD and not request.url.path.startswith("/api/library/") and int(request.headers.get("content-length") or 0) > MAX_UPLOAD + 1_000_000:
        return Response("request too large", status_code=413)
    return await call_next(request)


@app.middleware("http")
async def mm_sin_cache_vieja(request, call_next):
    """Páginas y archivos de la app: el navegador pregunta siempre si cambiaron (si no, le contestan 304 y usa el suyo),
    así después de una actualización nadie queda con la versión vieja guardada y no hace falta Ctrl+F5."""
    r = await call_next(request)
    p = request.url.path
    if request.method == "GET" and (p in ("/", "/inicio", "/inicio/", "/admin", "/admin/") or p.startswith("/static/")):
        r.headers["Cache-Control"] = "no-cache"
    return r


app.mount("/jobs", StaticFiles(directory=JOBS), name="jobs")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/inicio")
@app.get("/inicio/")
def inicio():
    """Metromaderas: la pantalla de inicio (accesos, trabajos recientes y lo que falta cobrar)."""
    return FileResponse(HERE / "static" / "inicio.html")


@app.get("/admin")
@app.get("/admin/")
def admin():
    """Metromaderas: la pestaña de administración (muebles, laca, placas y presupuestos)."""
    return FileResponse(HERE / "static" / "admin.html")


# Metromaderas: lo que guarda Administración (ajustes, trabajos, clientes, presupuestos) queda en la PC del taller, en
# working-files/metromaderas/, para que no dependa del navegador y lo vean todas las PCs que abren esta dirección.
MM_DATA = pathlib.Path("working-files", "metromaderas").resolve()
MM_KEYS = ("cfg", "projs", "estado", "clientes", "presus", "gastos")


# Cuentas: tres fijas. "Administración" (rol admin) entra sólo a Administración; "CNC" (rol taller) sólo a Diseño CNC;
# "Franco" (rol todo) a las dos, y para los datos cuenta como administración. Es oculta: no figura en ninguna lista; se
# entra eligiendo cualquiera de las otras dos y escribiendo su contraseña.
# Las contraseñas no están escritas acá: sólo su huella (PBKDF2), la misma que usa la versión web en mm-login.js.
# Las sesiones se guardan en working-files/metromaderas/_sesiones.json (sólo la huella de cada cookie), así un reinicio
# de la app (por ejemplo al actualizarse sola) no saca a nadie. La cookie dura lo que el navegador abierto.
MM_PRIVADO = ("clientes", "presus", "gastos")
MM_ROLES = ("admin", "taller", "todo")
MM_SESIONES: dict[str, dict] = {}
MM_HORAS = 12
MM_CUENTAS = {
    "administracion": {"nombre": "Administración", "rol": "admin", "sal": "6d6d2d61646d2d74616c6c6572",
                       "hash": "77dd8ef27cd064289ba9e5161fcdf40beed45ea39827d54aeeb9615431c88ea3"},
    "cnc": {"nombre": "CNC", "rol": "taller", "sal": "6d6d2d636e632d74616c6c6572",
            "hash": "2878b27e023fac80a79b03124812c99efa088ff18df489b57f3f0a22436e1665"},
    "franco": {"nombre": "Franco", "rol": "todo", "oculta": True, "sal": "6d6d2d6672616e636f2d74616c6c6572",
               "hash": "94dcf82978169620e04b38c7f3afcc993a4b26578466b11e4deea414ef54fbba"},
}


def _mm_hash(clave: str, sal: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), 200_000).hex()


def _mm_usuarios() -> dict:
    return MM_CUENTAS


def _mm_k(usuario: str) -> str:
    """El nombre de la cuenta sin mayúsculas ni tildes: "Administración", "administracion" y "ADMINISTRACION" son la misma."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", usuario.strip().lower()) if unicodedata.category(c) != "Mn")


_MM_SES_DE: list = [None]          # de qué archivo se leyeron las sesiones guardadas (una vez por carpeta de datos)


def _mm_tok(tok: str) -> str:
    return hashlib.sha256(tok.encode()).hexdigest()


def _mm_ses_cargar():
    f = MM_DATA / "_sesiones.json"
    if _MM_SES_DE[0] == f:
        return
    _MM_SES_DE[0] = f
    try:
        guardadas = json.loads(f.read_text(encoding="utf-8"))
        if isinstance(guardadas, dict):
            for k, v in guardadas.items():
                MM_SESIONES.setdefault(k, v)
    except (OSError, ValueError):
        pass


def _mm_ses_guardar():
    import time
    ahora = time.time()
    for k in [k for k, v in MM_SESIONES.items() if v.get("hasta", 0) < ahora]:
        MM_SESIONES.pop(k, None)
    try:
        MM_DATA.mkdir(parents=True, exist_ok=True)
        t = MM_DATA / "_sesiones.json.tmp"
        t.write_text(json.dumps(MM_SESIONES), encoding="utf-8")
        t.replace(MM_DATA / "_sesiones.json")
    except OSError:
        pass


def _mm_sesion(request: Request) -> dict | None:
    """Quién entró en este navegador: {usuario, rol}, o None."""
    import time
    _mm_ses_cargar()
    s = MM_SESIONES.get(_mm_tok(request.cookies.get("mm_s", "")))
    if not s or s["hasta"] < time.time():
        return None
    u = _mm_usuarios().get(s["clave"])
    return {"usuario": u["nombre"], "rol": u["rol"]} if u else None


def _mm_admin(request: Request) -> bool:
    s = _mm_sesion(request)
    return bool(s) and s["rol"] in ("admin", "todo")


def _mm_entra(usuario: str, clave: str) -> str | None:
    import hmac
    bien = lambda u: hmac.compare_digest(_mm_hash(clave, u["sal"]), u["hash"])   # noqa: E731
    k = _mm_k(usuario)
    u = _mm_usuarios().get(k)
    if u and bien(u):
        return k
    return next((k for k, u in _mm_usuarios().items() if u.get("oculta") and bien(u)), None)   # la cuenta oculta


def _mm_cookie(k: str, cuerpo: dict) -> Response:
    import time
    tok = base64.urlsafe_b64encode(os.urandom(24)).decode()
    _mm_ses_cargar()
    MM_SESIONES[_mm_tok(tok)] = {"clave": k, "hasta": time.time() + MM_HORAS * 3600}
    _mm_ses_guardar()
    r = Response(json.dumps(cuerpo), media_type="application/json")
    r.set_cookie("mm_s", tok, httponly=True, samesite="strict")     # sin max_age: se va al cerrar el navegador
    return r


def _mm_json(f: pathlib.Path):
    """Lee un .json de Metromaderas. Se guarda en UTF-8; los que guardó una versión anterior en Windows quedaron en
    la codificación de Windows (cp1252), y una tilde («Gómez») hacía fallar la lectura: esos se leen igual."""
    b = f.read_bytes()
    try:
        return json.loads(b.decode("utf-8-sig"))
    except UnicodeDecodeError:
        return json.loads(b.decode("cp1252", errors="replace"))


def _mm_leer(key: str):
    f = MM_DATA / f"{key}.json"
    return _mm_json(f) if f.exists() else None


def _mm_escribir(key: str, data):
    import time
    MM_ULTIMA_ESCRITURA[0] = time.time()
    MM_DATA.mkdir(parents=True, exist_ok=True)
    f = MM_DATA / f"{key}.json"
    if f.exists():                                      # una copia del anterior, por si algo sale mal
        shutil.copyfile(f, f.with_suffix(".bak"))
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, f)
    _mm_copia_pronto()


# Copia de seguridad automática: un archivo por día (metromaderas_copia_AAAA-MM-DD.json, el mismo formato que «Copia de
# seguridad» en Cartera, así se vuelve con «Restaurar copia») en una carpeta que elige Administración en Ajustes, pensada
# para la carpeta de Google Drive de la PC: Drive para escritorio la sube sola. Se rehace un minuto después de cada
# cambio y quedan las últimas MM_COPIAS_DIAS. Si nadie eligió carpeta, usa «Metromaderas copias» dentro de Mi unidad.
MM_COPIAS_DIAS = 60
MM_COPIA = {"ultima": None, "archivo": None, "error": None, "timer": None}
_mm_copia_lock = threading.Lock()


def _mm_drive() -> pathlib.Path | None:
    """La carpeta «Mi unidad» de Google Drive para escritorio, si está en esta PC."""
    nombres = ("Mi unidad", "My Drive")
    bases = [pathlib.Path(f"{l}:/") for l in "GHIJKLMNOPQRSTUVWXYZDEF"] if os.name == "nt" else []
    bases += [pathlib.Path.home() / "Google Drive", pathlib.Path.home() / "Mi unidad"]
    for b in bases:
        for n in nombres:
            with contextlib.suppress(OSError):
                if (b / n).is_dir():
                    return b / n
        with contextlib.suppress(OSError):
            if b.name in nombres and b.is_dir():
                return b
    return None


def _mm_copias_cfg() -> dict:
    f = MM_DATA / "copias.json"
    with contextlib.suppress(OSError, ValueError):
        return _mm_json(f)
    return {}


def _mm_carpeta() -> pathlib.Path | None:
    c = str(_mm_copias_cfg().get("carpeta") or "").strip()
    if c:
        return pathlib.Path(os.path.expandvars(os.path.expanduser(c)))
    d = _mm_drive()
    return d / "Metromaderas copias" if d else None


def _mm_hacer_copia() -> dict:
    with _mm_copia_lock:
        MM_COPIA["timer"] = None
        dest = _mm_carpeta()
        if not dest:
            MM_COPIA["error"] = "No hay carpeta elegida y no se encontró Google Drive en esta PC."
            return MM_COPIA
        try:
            dest.mkdir(parents=True, exist_ok=True)
            todo = {"version": 1, "fecha": int(time.time() * 1000), "cfg": _mm_leer("cfg") or {},
                    "proyectos": _mm_leer("projs") or {}, "clientes": _mm_leer("clientes") or {},
                    "presupuestos": _mm_leer("presus") or {}, "gastos": _mm_leer("gastos") or {}}
            f = dest / f"metromaderas_copia_{time.strftime('%Y-%m-%d')}.json"
            tmp = f.with_name(f.name + ".tmp")
            tmp.write_text(json.dumps(todo, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, f)
            viejas = sorted(dest.glob("metromaderas_copia_????-??-??.json"))[:-MM_COPIAS_DIAS]
            for v in viejas:
                with contextlib.suppress(OSError):
                    v.unlink()
            MM_COPIA.update(ultima=time.time(), archivo=str(f), error=None)
        except OSError as e:
            MM_COPIA["error"] = f"No se pudo guardar en {dest}: {e.strerror or e}"
        return MM_COPIA


def _mm_copia_pronto(seg: float = 60):
    """Programa una copia para dentro de un minuto (si ya hay una esperando, no agrega otra)."""
    with _mm_copia_lock:
        if MM_COPIA["timer"] is None:
            t = threading.Timer(seg, _mm_hacer_copia)
            t.daemon = True
            try:
                t.start()
                MM_COPIA["timer"] = t
            except RuntimeError:                        # sin hilos (la versión web): no hay copia automática
                pass


def _mm_copias_estado() -> dict:
    d, c = _mm_drive(), _mm_carpeta()
    archivos = sorted((x.name for x in c.glob("metromaderas_copia_????-??-??.json")), reverse=True) if c and c.is_dir() else []
    return {"carpeta": str(_mm_copias_cfg().get("carpeta") or ""), "usada": str(c) if c else "", "drive": str(d) if d else "",
            "ultima": MM_COPIA["ultima"], "error": MM_COPIA["error"], "archivos": archivos[:10], "cantidad": len(archivos),
            "dias": MM_COPIAS_DIAS}


@app.get("/api/mm/ping")
def mm_ping():
    return {"ok": True}


# Actualización sola mientras la app está abierta. La versión que corre es la de .version-metromaderas (la escribe
# actualizar-metromaderas.ps1). Con METROMADERAS_AUTOACTUALIZAR=1 (lo pone el arrancador), cada media hora se fija en
# GitHub; si hay una nueva, espera a que nadie haya guardado nada por 10 minutos y sale con el código 75: el arrancador
# se vuelve a abrir, baja la versión nueva y levanta la app. Las páginas ven que cambió la versión y se recargan solas.
MM_RAIZ = HERE.parent
MM_REPO = "FrancoTantera/Metromaderas"
MM_ULTIMA_ESCRITURA = [0.0]
MM_NUEVA = {"sha": ""}
MM_REINICIO = 75


def _mm_version_local() -> str:
    try:
        return (MM_RAIZ / ".version-metromaderas").read_text(encoding="ascii").strip()
    except (OSError, ValueError):
        return ""


MM_VERSION = _mm_version_local() or f"dev-{os.getpid()}-{int(time.time())}"


@app.get("/api/mm/version")
def mm_version():
    return {"version": MM_VERSION, "nueva": bool(MM_NUEVA["sha"])}


def _mm_github_sha() -> str:
    import urllib.request
    req = urllib.request.Request(f"https://api.github.com/repos/{MM_REPO}/branches/metromaderas",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "metromaderas-actualizador"})
    with urllib.request.urlopen(req, timeout=20) as r:   # noqa: S310 — dirección fija de GitHub
        return str(json.load(r)["commit"]["sha"])


def _mm_vigia(cada: float = 1800, quieto: float = 600, primera: float = 120, salir=None):
    """Busca versión nueva cada `cada` segundos; con una nueva, sale apenas pasan `quieto` segundos sin guardados."""
    import time
    salir = salir or (lambda: os._exit(MM_REINICIO))
    time.sleep(primera)
    ultima_busqueda = 0.0
    while True:
        ahora = time.time()
        if not MM_NUEVA["sha"] and ahora - ultima_busqueda >= cada:
            ultima_busqueda = ahora
            try:
                sha = _mm_github_sha()
                if sha and sha != _mm_version_local():
                    MM_NUEVA["sha"] = sha
                    print("Hay una version nueva de Metromaderas: se instala sola cuando nadie este cargando datos.", flush=True)
            except Exception:                                   # noqa: BLE001 — sin internet: se prueba más tarde
                pass
        if MM_NUEVA["sha"] and time.time() - MM_ULTIMA_ESCRITURA[0] >= quieto:
            print("Instalando la version nueva de Metromaderas: vuelve en un minuto.", flush=True)
            return salir()
        time.sleep(60)


def _mm_vigia_arrancar():
    if os.environ.get("METROMADERAS_AUTOACTUALIZAR") == "1" and _mm_version_local():
        threading.Thread(target=_mm_vigia, daemon=True, name="metromaderas-actualizador").start()


@app.get("/api/mm/acceso")
def mm_acceso(request: Request):
    s = _mm_sesion(request)
    hay = bool(_mm_usuarios())
    return {"usuarios": hay, "usuario": s["usuario"] if s else None, "rol": s["rol"] if s else None,
            "clave": hay, "admin": bool(s) and s["rol"] in ("admin", "todo"), "cuentas": [u["nombre"] for u in _mm_usuarios().values() if not u.get("oculta")]}


@app.post("/api/mm/entrar")
async def mm_entrar(request: Request):
    b = await request.json()
    k = _mm_entra(str(b.get("usuario", "")), str(b.get("clave", "")))
    if not k:
        await asyncio.sleep(1.5)                        # adivinar de a muchas no sirve
        raise HTTPException(403, "Usuario o contraseña incorrectos")
    u = _mm_usuarios()[k]
    return _mm_cookie(k, {"ok": True, "usuario": u["nombre"], "rol": u["rol"]})


@app.post("/api/mm/salir")
def mm_salir(request: Request):
    _mm_ses_cargar()
    MM_SESIONES.pop(_mm_tok(request.cookies.get("mm_s", "")), None)
    _mm_ses_guardar()
    r = Response(b'{"ok":true}', media_type="application/json")
    r.delete_cookie("mm_s")
    return r


@app.get("/api/mm/usuarios")
def mm_usuarios(request: Request):
    if not _mm_admin(request):
        raise HTTPException(403, "Sólo administración")
    return [{"usuario": u["nombre"], "rol": u["rol"]} for u in _mm_usuarios().values() if not u.get("oculta")]


@app.post("/api/mm/usuarios")
@app.delete("/api/mm/usuarios/{nombre}")
def mm_usuario_fijo(request: Request):
    raise HTTPException(400, "Las cuentas son fijas: Administración y CNC")


# Precio al día de un producto de San Francisco (cantos, herrajes): la app instalada lo pregunta a la tienda al elegirlo.
MM_SF_CACHE: dict[str, tuple[float, dict]] = {}


@app.get("/api/mm/sfprecio")
def mm_sfprecio(u: str, request: Request):
    if not _mm_sesion(request):
        raise HTTPException(401, "Hay que entrar con usuario y contraseña")
    if not re.fullmatch(r"https://(www\.)?sanfrancisco-tienda\.ar/catalogue/[\w\-]+/", u):
        raise HTTPException(400, "Sólo productos de San Francisco")
    hit = MM_SF_CACHE.get(u)
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    import urllib.request
    try:
        html = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=15).read().decode("utf-8", "replace")
    except Exception as e:                              # sin internet o la tienda no responde: se usa el precio del catálogo
        raise HTTPException(502, f"No se pudo consultar la tienda: {e}") from None
    m = re.search(r'class="price_color">\s*([\d.,]+)', html)
    if not m:
        raise HTTPException(502, "La tienda no muestra precio para ese producto")
    st = re.search(r"En stock \((\d+) disponible", html)
    out = {"precio": float(m.group(1).replace(".", "").replace(",", ".")), "stock": int(st.group(1)) if st else (0 if "Sin stock" in html or "Agotado" in html else None),
           "fecha": time.strftime("%Y-%m-%d")}
    MM_SF_CACHE[u] = (time.time(), out)
    return out


@app.get("/api/mm/copias")
def mm_copias(request: Request):
    if not _mm_admin(request):
        raise HTTPException(403, "Sólo administración")
    return _mm_copias_estado()


@app.post("/api/mm/copias")
async def mm_copias_guardar(request: Request):
    """Con {"carpeta": ...} cambia dónde se guardan; siempre hace una copia en el momento."""
    if not _mm_admin(request):
        raise HTTPException(403, "Sólo administración")
    b = json.loads(await request.body() or b"{}")
    if "carpeta" in b:
        MM_DATA.mkdir(parents=True, exist_ok=True)
        (MM_DATA / "copias.json").write_text(json.dumps({"carpeta": str(b["carpeta"] or "").strip()}, ensure_ascii=False), encoding="utf-8")
    await run_in_threadpool(_mm_hacer_copia)
    return _mm_copias_estado()


@app.get("/api/mm/{key}")
def mm_get(key: str, request: Request):
    if key not in MM_KEYS:
        raise HTTPException(404, "no existe")
    ses = _mm_sesion(request)
    if not ses:
        raise HTTPException(401, "Hay que entrar con usuario y contraseña")
    admin = ses["rol"] in ("admin", "todo")
    if key in MM_PRIVADO and not admin:
        raise HTTPException(403, "Sólo administración")
    data = _mm_leer(key)
    if key == "projs" and not admin and isinstance(data, dict):
        data = {k: {**v, "doc": None} for k, v in data.items()}   # el trabajo sí, su presupuesto no
    return data


@app.put("/api/mm/{key}")
async def mm_put(key: str, request: Request):
    if key not in MM_KEYS:
        raise HTTPException(404, "no existe")
    ses = _mm_sesion(request)
    if not ses:
        raise HTTPException(401, "Hay que entrar con usuario y contraseña")
    admin = ses["rol"] in ("admin", "todo")
    if key in MM_PRIVADO and not admin:
        raise HTTPException(403, "Sólo administración")
    data = json.loads(await request.body())
    if key in MM_LISTAS:
        data = _mm_mezclar(key, data, admin)
    elif key == "cfg" and isinstance(data, dict):
        antes = _mm_leer("cfg") or {}
        if _mm_num(antes.get("_mod")) > _mm_num(data.get("_mod")):   # otra PC guardó ajustes más nuevos
            return {"ok": True, "viejo": True}
    _mm_escribir(key, data)
    return {"ok": True}


# Tres PCs guardan a la vez: trabajos, clientes y presupuestos se mezclan uno por uno y de cada uno queda el más nuevo
# (por su hora: fecha, mod o guardado), así una PC con la lista vieja no pisa lo que cargó otra. Lo borrado se anota
# en <clave>_borrados.json para que una PC que todavía lo tiene no lo vuelva a subir.
MM_LISTAS = ("projs", "presus", "clientes", "gastos")


def _mm_num(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _mm_hora(v: dict) -> float:
    return max(_mm_num(v.get(k)) for k in ("mod", "fecha", "guardado"))


def _mm_mezclar(key: str, body, admin: bool) -> dict:
    datos, borrados = (body.get("datos") or {}, body.get("borrados") or []) if isinstance(body, dict) and "datos" in body else (body, [])
    guardado = _mm_leer(key) or {}
    tf = MM_DATA / f"{key}_borrados.json"
    tumbas = set(_mm_json(tf)) if tf.exists() else set()
    if borrados:
        for i in borrados:
            guardado.pop(str(i), None)
            tumbas.add(str(i))
        MM_DATA.mkdir(parents=True, exist_ok=True)
        tf.write_text(json.dumps(sorted(tumbas)), encoding="utf-8")
    for i, v in (datos or {}).items():
        if i in tumbas or not isinstance(v, dict):
            continue
        viejo = guardado.get(i)
        if key == "projs" and not admin:               # el personal no ve los presupuestos: se conserva el guardado
            v["doc"] = (viejo or {}).get("doc")
        if viejo is None or _mm_hora(v) >= _mm_hora(viejo):
            guardado[i] = v
    return guardado


@app.get("/changelog.md")
def changelog():
    """What's new, read from the one CHANGELOG.md in the repo — the published build copies it here too, so the
    dialog fetches the same relative path whichever way Lamina is being run."""
    return FileResponse(bundled("CHANGELOG.md"), media_type="text/markdown")


@app.get("/api/modes")
def modes():
    return [m.schema() for m in MODES.values()]


# The project file's layout version. The page writes it when it saves, this server writes it into every export zip, and
# the page reads it back to tell an old project from a current one (before 4 a `size` ran along the view's axes, from
# 4 on along the model's): one number, here, so no writer can claim a layout it does not write. Bump it when the layout
# changes, and give the page's openProjectText (web/static/js/project.js) the migration for the version below.
PROJECT_VERSION = 4


@app.get("/api/project")
def project():
    """What the page needs to know about project files before it saves one, and with LAMINA_LIBRARY set, `library`:
    the server's folder by name, and what is wrong with it ('' when nothing). A field of this call, not a call of its
    own: the page asks it first thing, and web/static/browser.js takes a 404 from the first call for "no server here"
    and runs the page without one."""
    out = {"version": PROJECT_VERSION}
    if LIBRARY:
        out["library"] = {"name": LIBRARY.name, "problem": library_problem()}
    return out


# ---------------------------------------------------------------- the library kept by this server (LAMINA_LIBRARY)
# What the page's serverStore (web/static/js/store.js) calls: the same list, read, write, remove and conditional remove
# the browser's own store answers. The folder is flat, one <name>_v<rev>.lamina.json per revision, as a linked folder.
# What library.js's legal() leaves in a file name; lib_path checks the ending every project file has and where it leads.
# One class and no ending in the pattern: nothing to backtrack over, however long the name
LIB_FILE = re.compile(r'[^\\/:*?"<>|\x00-\x1f]+')


def os_reason(e: OSError) -> str:
    """What the page is told of an OS error: the system's own words (Permission denied, No space left on device), never
    the exception's text, which can carry a path on the server."""
    return e.strerror or type(e).__name__


def library_cap() -> int:
    """The biggest project file the library takes. A project carries its model as base64 (4/3 of the model): with
    LAMINA_MAX_UPLOAD_MB set, the project of the biggest model the server takes, plus 1 MB for settings and picture.
    Unset, 2^29 bytes (537 MB): Chrome cannot build a longer text, so no project a page sends is refused, and a runaway
    request still cannot fill the disk."""
    return MAX_UPLOAD * 4 // 3 + 1_000_000 if MAX_UPLOAD else 1 << 29


def library_problem() -> str:
    """'' while the server can write into its library folder, else what is wrong and the fix, in plain words. Asked as
    the server starts (said once on its output), by api/project, by every listing and by a write that failed, so the
    page's folder line follows a fix without a restart."""
    try:
        LIBRARY.mkdir(parents=True, exist_ok=True)   # named but not made yet: a first run without Docker
        fd, probe = tempfile.mkstemp(dir=LIBRARY, prefix=".", suffix=".probe")
        os.close(fd)
        os.unlink(probe)
        return ""
    except OSError as e:
        uid = os.getuid() if hasattr(os, "getuid") else None   # 1000 in the Docker image (the Dockerfile's useradd)
        fix = ("It is mounted read-only: remove :ro from its volume line." if e.errno == errno.EROFS
               else f"On the host, give the folder to user {uid}: sudo chown -R {uid} /path/to/the/folder" if uid is not None
               else "Check that it exists and that the user who started Lamina may write to it.")
        return f"The server cannot write to its library folder {LIBRARY.name} ({os_reason(e)}). {fix}"


def sweep_library():
    """The side files of a write or of the probe whose process was killed half way, once they are an hour old: a write
    under way keeps its own side file's time fresh."""
    with contextlib.suppress(OSError):
        for f in [*LIBRARY.glob(".*.tmp"), *LIBRARY.glob(".*.probe")]:
            with contextlib.suppress(OSError):
                if f.stat().st_mtime < time.time() - 3600:
                    f.unlink()


if LIBRARY:
    sweep_library()
    if _problem := library_problem():
        print(f"Lamina: {_problem}", file=sys.stderr, flush=True)

# a Host header: an address in brackets (v6) or a name or v4 address, with or without a port
HOST = re.compile(r"\[([0-9a-f:.]+)\](?::\d+)?|([^:\[\]]+)(?::\d+)?")


def own_host(host: str) -> bool:
    """A name the library answers on: an address (v4 or v6), a name with no dot (localhost, a computer on the LAN), one
    that ends in .local, .lan or .home.arpa, or one in LAMINA_HOSTS. A web page elsewhere can point its own name at
    this server (DNS rebinding) and read the library from its visitor's browser: the Host it sends is then its own name."""
    m = HOST.fullmatch(host.lower())
    if not m:
        return False
    name = m[1] or m[2]
    with contextlib.suppress(ValueError):
        return bool(ipaddress.ip_address(name))
    return name in HOSTS or bool(re.fullmatch(r"[a-z0-9_-]+", name)) or name.endswith((".local", ".lan", ".home.arpa"))


def library_host(request: Request):
    """Every /api/library call: 404 while this server keeps no library, 403 on a name that is not its own (own_host)."""
    if LIBRARY is None:
        raise HTTPException(404)
    host = request.headers.get("host", "")
    if not own_host(host):
        raise HTTPException(403, f"The library does not answer on the name {host!r}. If that is your own name for this server "
                                 "(a reverse proxy, for example), add it to the setting LAMINA_HOSTS and start the server again.")


ON_OWN_HOST = [Depends(library_host)]


def lib_path(file: str) -> pathlib.Path:
    """The library's file for a name the page sent: the library's own kind of name (no separator, no dot first, no
    `..`, the project ending), no link (the listing does not show one), then where it leads, resolved: straight inside
    the folder."""
    ok = file.endswith(".lamina.json") and LIB_FILE.fullmatch(file) and not file.startswith(".") and ".." not in file and not (LIBRARY / file).is_symlink()
    p = (LIBRARY / file).resolve() if ok else None
    if p is None or p.parent != LIBRARY:
        raise HTTPException(400, f"{file!r} is not the name of a project file in the library")
    return p


@contextlib.contextmanager
def library_lock():
    """One change at a time in the folder, across every worker process (WEB_CONCURRENCY > 1): a write's swap and the
    size and time it answers, and a conditional remove's compare and delete, never interleave.
    ponytail: an OS lock on a file in the folder holds for the processes of one machine (the kernel lets go when one
    dies); servers on two machines sharing one network folder would need the file server's own locking."""
    with open(LIBRARY / ".lamina.lock", "a+b") as f:
        if os.name == "nt":
            import msvcrt                                    # imported here: the browser build has neither module
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)    # tries for 10 s, then OSError
            try:
                yield
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)                    # let go when the file closes
            yield


def mtime_ms(st) -> int:
    return st.st_mtime_ns // 1_000_000                       # the page's own unit (File.lastModified)


def now_at(p: pathlib.Path):
    """(size, mtime) of the project file at p, as the listing shows it; None when the listing shows none (no file, or a
    folder with the name)."""
    try:
        st = os.stat(p)
    except FileNotFoundError:
        return None
    return (st.st_size, mtime_ms(st)) if stat.S_ISREG(st.st_mode) else None


@app.get("/api/library", dependencies=ON_OWN_HOST)
def library_list():
    """Every project file straight in the folder, by name, size and time (links and sub-folders left out, so nothing
    outside shows even its size), with what is wrong with the folder for the page's folder line."""
    files = []
    try:
        with os.scandir(LIBRARY) as it:
            for e in it:
                with contextlib.suppress(OSError):           # gone between its name and its size: not there
                    if e.name.endswith(".lamina.json") and e.is_file(follow_symlinks=False):
                        st = e.stat(follow_symlinks=False)
                        files.append({"file": e.name, "size": st.st_size, "mtime": mtime_ms(st)})
    except OSError as err:
        raise HTTPException(503, library_problem() or f"The server cannot read its library folder {LIBRARY.name} ({os_reason(err)}).") from None
    return {"name": LIBRARY.name, "problem": library_problem(), "files": sorted(files, key=lambda f: f["file"])}


@app.get("/api/library/{file:path}", dependencies=ON_OWN_HOST)
def library_read(file: str):
    """A project file as it is, streamed from the file opened here: a big project is never held whole in memory, and a
    write swapped in meanwhile does not change what this read sends."""
    p = lib_path(file)
    try:
        f = open(p, "rb")                                    # noqa: SIM115 — closed by chunks() as the answer ends
    except FileNotFoundError:
        raise HTTPException(404, f"{file} is not in the library") from None
    except OSError as e:
        raise HTTPException(503, f"{file} could not be read in {LIBRARY.name} ({os_reason(e)}).") from None

    def chunks():
        with f:
            yield from iter(lambda: f.read(1 << 20), b"")
    return StreamingResponse(chunks(), media_type="application/json")


def _settle(f, tmp: str):
    f.flush()
    os.fsync(f.fileno())
    os.chmod(tmp, 0o644)                                     # mkstemp's 0600 would keep the file from the host's own user


def _swap_in(tmp: str, p: pathlib.Path, file: str, check: bool, want) -> dict:
    with library_lock():
        if check and now_at(p) != want:
            raise HTTPException(412, f"{file} changed in {LIBRARY.name} since the page listed it.")
        for wait in (0.05, 0.1, 0.2, 0.4, 0.8, None):
            try:
                os.replace(tmp, p)
                break
            except PermissionError:                          # Windows refuses while a read still has the old file open
                if os.name != "nt" or wait is None:
                    raise
                time.sleep(wait)
        st = os.stat(p)
    return {"size": st.st_size, "mtime": mtime_ms(st)}


@app.put("/api/library/{file:path}", dependencies=ON_OWN_HOST)
async def library_write(file: str, request: Request, expect: Literal["absent"] | None = None, size: int | None = None,
                        mtime: int | None = None):
    """The file swapped in whole: the body goes to a dot-file beside it first (no listing shows it), flushed to the
    disk, then swapped in, so a write that fails or stops half way leaves the old file as it was. Answers the size and
    time the listing will show. Counted as it comes: a body that announces no length is capped too. With expect=absent
    the file must not be there, with size and mtime it must still have them: what the page compared before it wrote,
    checked under the lock as the file is swapped in (other browsers write too), else 412 and nothing changes. The file
    work runs in the threadpool: a big project's write and fsync would hold every other request."""
    p, cap = lib_path(file), library_cap()
    check, want = expect == "absent" or size is not None or mtime is not None, None if expect == "absent" else (size, mtime)
    big = f"This project is bigger than the {cap // 1_000_000} MB this server's library takes. Use export to keep it as a file."
    if int(request.headers.get("content-length") or 0) > cap:
        raise HTTPException(413, big)
    try:
        fd, tmp = await run_in_threadpool(tempfile.mkstemp, dir=LIBRARY, prefix=".", suffix=".tmp")
    except OSError as e:
        raise HTTPException(503, library_problem() or f"{file} could not be written in {LIBRARY.name} ({os_reason(e)}).") from None
    try:
        with os.fdopen(fd, "wb") as f:
            n = 0
            async for chunk in request.stream():
                n += len(chunk)
                if n > cap:
                    raise HTTPException(413, big)
                await run_in_threadpool(f.write, chunk)
            await run_in_threadpool(_settle, f, tmp)
        return await run_in_threadpool(_swap_in, tmp, p, file, check, want)
    except OSError as e:
        raise HTTPException(503, library_problem() or f"{file} could not be written in {LIBRARY.name} ({os_reason(e)}).") from None
    finally:
        with contextlib.suppress(OSError):                   # swapped in, it is gone already
            os.unlink(tmp)


@app.delete("/api/library/{file:path}", dependencies=ON_OWN_HOST)
def library_remove(file: str, size: int | None = None, mtime: int | None = None):
    """The file deleted. With `size` and `mtime`, only while it still has them (the page's removeIf), checked and
    deleted under the lock, so a write that lands meanwhile stays. `removed` is true when it is gone, also when it was."""
    p = lib_path(file)
    try:
        with library_lock():
            if size is not None or mtime is not None:
                try:
                    st = os.stat(p)
                except FileNotFoundError:
                    return {"removed": True}
                if (st.st_size, mtime_ms(st)) != (size, mtime):
                    return {"removed": False}
            p.unlink(missing_ok=True)
    except OSError as e:
        raise HTTPException(503, library_problem() or f"{file} could not be deleted in {LIBRARY.name} ({os_reason(e)}).") from None
    return {"removed": True}


@app.get("/api/examples")
def examples():
    return sorted(p.stem for p in EXAMPLES.glob("*.stl"))


@app.get("/api/presets")
def presets():
    """The technique and parameters each bundled example opens with (examples/presets.json): every one slices clean.
    No file (a build that did not ship it) = no presets, not a failed page."""
    f = EXAMPLES / "presets.json"
    return {k: v for k, v in json.loads(f.read_text(encoding="utf-8")).items() if not k.startswith("_")} if f.exists() else {}


def _source(client: str, model: UploadFile | None, job: str, example: str) -> tuple[str, pathlib.Path, pathlib.Path]:
    """Which model this slice is of — an upload (capped, then kept in a job named by its hash), a job the client already
    has, or a bundled example — as (job id, the job's directory, the model's path)."""
    if model is not None and model.filename:
        data = model.file.read(MAX_UPLOAD + 1 if MAX_UPLOAD else -1)
        if MAX_UPLOAD and len(data) > MAX_UPLOAD:
            raise HTTPException(413, f"this server takes models up to {MAX_UPLOAD // 1_000_000} MB and yours is bigger. "
                                     f"Run Lamina on your own computer (no limit) or decimate the mesh first")
        job = hashlib.sha256(data).hexdigest()[:12]
        jd = job_dir(client, job)
        jd.mkdir(exist_ok=True)
        mpath = jd / ("upload" + pathlib.Path(model.filename).suffix.lower())
        if mpath.suffix not in MESH_SUFFIXES:
            raise HTTPException(400, f"unsupported file type {mpath.suffix}")
        mpath.write_bytes(data)
        (jd / "source.txt").write_text(str(mpath))
        (jd / "name.txt").write_text(model.filename)
    elif job and (job_dir(client, job) / "source.txt").exists():
        jd = job_dir(client, job)
        mpath = pathlib.Path((jd / "source.txt").read_text())
    elif example:
        job = "ex_" + example
        jd = job_dir(client, job)  # validates the name before it reaches the filesystem
        mpath = inside(EXAMPLES, f"{example}.stl")
        if not mpath.exists():
            raise HTTPException(400, "unknown example")
        jd.mkdir(exist_ok=True)
        (jd / "source.txt").write_text(str(mpath))
    else:
        raise HTTPException(400, "upload a model or pick an example")
    return job, jd, mpath


def _mueble_source(client: str, params: str) -> tuple[str, pathlib.Path, pathlib.Path]:
    """Metromaderas: el mueble paramétrico no parte de un modelo. El 3D muestra una caja de sus medidas, que se escribe
    en un trabajo propio por cada juego de medidas."""
    import trimesh
    prm = json.loads(params or "{}")
    dims = [float(prm.get(k) or d) for k, d in (("ancho", 600), ("profundidad", 560), ("alto", 720))]
    job = "mueble_" + hashlib.sha256(json.dumps(dims).encode()).hexdigest()[:8]
    jd = job_dir(client, job)
    jd.mkdir(parents=True, exist_ok=True)
    mpath = jd / "mueble.stl"
    if not mpath.exists():
        trimesh.creation.box(extents=dims).export(mpath)
        (jd / "source.txt").write_text(str(mpath))
        (jd / "name.txt").write_text("mueble.stl")
    return job, jd, mpath


def _log_timing(mode: str, mpath: pathlib.Path, plan: dict, took: float, prm: dict):
    """One line per slice in the server-side log, outside the served jobs tree; the parameters too when it was slow."""
    with open(JOBS.parent / "timing.log", "a") as f:
        stages = " ".join(f"{k.split(' ')[0]}={v:.1f}" for k, v in plan["timing"].items() if v >= 0.05)
        f.write(f"{time.strftime('%H:%M:%S')} {mode:12s} {mpath.name:16s} {plan['counts']['parts']:4d} parts {took:6.2f} s  {stages}{'  params=' + json.dumps(prm)[:300] if took > 5 else ''}\n")


@app.post("/api/slice")
def slice_model(client: str = Form(...), mode: str = Form(...), params: str = Form("{}"), example: str = Form(""), job: str = Form(""), memo: str = Form("{}"), model: UploadFile | None = File(None)):
    """A job = one source model (working-files/jobs/<client>/<id>/source.txt points at it); re-slicing reuses it.
    Plain `def`: slicing is CPU-bound and can take 15 s, so it runs in the threadpool and nobody else waits on it."""
    if mode not in MODES:
        raise HTTPException(400, f"unknown mode {mode}")
    n = _latest[client] = next(_numbers)           # from here on, this client's older slices stop
    cd = client_dir(client)
    sweep()  # sweep first: it may drop this client's own stale
    cd.mkdir(parents=True, exist_ok=True)
    os.utime(cd)  # directory, and a slice starts it afresh
    if mode == "mueble":                           # Metromaderas: el mueble no usa el modelo cargado, pero lo recuerda…
        antes = job
        job, jd, mpath = _mueble_source(client, params)
        if antes and antes.startswith("mueble_"):          # otro mueble (cambió una medida): el modelo de antes sigue siendo aquel
            viejo = job_dir(client, antes) / "prev.txt"
            antes = viejo.read_text().strip() if viejo.exists() else ""
        if antes and antes != job:
            (jd / "prev.txt").write_text(antes)
    else:                                          # …para volver a él al pasar a otra técnica
        if job.startswith("mueble_"):
            prev = job_dir(client, job) / "prev.txt"
            job = prev.read_text().strip() if prev.exists() else ""
        job, jd, mpath = _source(client, model, job, example)
    t0 = time.time()
    _building.file = cd / "progress.json"          # this thread's build reports its stages here, for /api/progress
    _building.model = None                         # …and the preview mesh, once this build has written it
    _building.job, _building.parts = jd, None      # …and its parts, before they are nested: beside the job
    _building.client, _building.n = client, n      # …and which slice it is, so a newer one can stop it
    try:
        prm = json.loads(params or "{}")
        if mode == "mueble":                       # Metromaderas: placas enteras, sin retocar la caja que hace de modelo
            prm.update(split=False, shrinkwrap=0, hollow=0, thicken=0, round=0, smooth=0, rotate=[0, 0, 0], size=[0, 0, 0], scale=1)
            # …y, si el diseñador no los tocó, los valores de Lamina (láser, 600×400) pasan a los de carpintería
            for k, lamina, taller in (("sheet", [600, 400], [2600, 1830]), ("thickness", 1.5, 18), ("sheet_margin", 5, 10), ("gap", 3, 12)):
                if prm.get(k, lamina) == lamina:
                    prm[k] = taller
        # the name as it was uploaded (the copy on disk is renamed), engraved before every label; not kept in the session
        plan = build(mpath, mode, {**prm, "model_name": pathlib.Path(model_name(jd)).stem}, jd / "plan", mesh_out=jd / "model.stl")
    except Superseded:
        raise HTTPException(409, "a newer slice of this page replaced this one") from None
    except Exception as e:
        raise HTTPException(500, f"{type(e).__name__}: {e}") from e
    finally:
        _building.file = _building.client = _building.job = None   # the thread goes back to the pool: the next request on it is not this one
        with contextlib.suppress(OSError):        # another slice of this client's may still hold it open
            (cd / "progress.json").unlink(missing_ok=True)
    W, H = plan["sheet"]
    p = plan["params"]
    t1 = time.time()
    items = [items_for_sheet(plan, si) for si in range(plan["sheets"])]   # drawn and measured from the same items
    sheets = [svg_doc(its, W, H, p["labels"], True, p["font"], p["units"], sheet_title(plan, si)) for si, its in enumerate(items)]
    estimate = measure_sheets(plan, items, p["labels"])
    plan["timing"]["drawing the sheets"] = round(time.time() - t1, 3)
    took = round(time.time() - t0, 2)
    # the session belongs to the client, not to the server: what this tab sliced last, so its refresh resumes it
    session = {"mode": mode, "params": prm, "job": job, "example": example or (job[3:] if job.startswith("ex_") else ""), "memo": json.loads(memo or "{}")}
    # written beside and swapped in, tried again while Windows holds the old file (042). The session is a convenience:
    # one that cannot be written is not a failed slice
    text = json.dumps(session)
    swap_in(lambda tmp: tmp.write_text(text), cd / "session.json")
    _log_timing(mode, mpath, plan, took, prm)
    ghost = f"/jobs/{client}/{job}/model.stl?v={int((jd / 'model.stl').stat().st_mtime_ns // 1_000_000)}"  # new URL whenever the processed model changed
    return {"job": job, "plan": plan, "sheets": sheets, "model": ghost, "took": took, "estimate": estimate}


@app.get("/api/session")
def session(client: str):
    """The last thing this client sliced — mode, parameters, model job, per-technique memory — so its refresh resumes
    it. `alive` says whether the job's model is still on disk."""
    f = client_dir(client) / "session.json"
    if not f.exists():
        return {}
    s = json.loads(f.read_text())
    s["alive"] = bool(s.get("job")) and (job_dir(client, s["job"]) / "source.txt").exists()
    return s


@app.delete("/api/session")
def clear(client: str):
    """The UI's "clear my data": everything this tab sliced — models, cut files, session — goes at once, whatever the TTL."""
    shutil.rmtree(client_dir(client), ignore_errors=True)
    return {}


def with_units(plan: dict, units: str) -> dict:
    """The cut files in the unit the page is showing. The unit is a label on the drawing, not a re-plan, so a download
    carries the unit picked since the last slice instead of the one that plan was made with."""
    if units in ("mm", "cm", "in"):
        plan["params"]["units"] = units
    return plan


def project_file(client: str, jd: pathlib.Path, plan: dict) -> tuple[str, str]:
    """The job as the project file the library's import reads back (technique, every parameter, per-technique
    memory, and an uploaded model itself), for the zips: a cut file or a printed part found later has to lead back
    to the model that made it. The session has the parameters as the form holds them; the plan's are the fallback."""
    sess = {}
    f = client_dir(client) / "session.json"
    if f.exists():
        sess = json.loads(f.read_text())
        if sess.get("job") != jd.name:
            sess = {}
    state = sess.get("params") or plan["params"]
    example = jd.name.startswith("ex_")  # a bundled example is named; an upload travels along
    proj = {
        "version": PROJECT_VERSION,
        "name": state.get("project", ""),
        "rev": state.get("rev", "1.0"),
        "mode": plan["mode"],
        "unit": state.get("units", "mm"),
        "state": state,
        "memo": sess.get("memo", {}),
        "example": jd.name[3:] if example else "",
    }
    if not example and (jd / "source.txt").exists():
        proj["model"] = model_b64(jd)
    return f"{design_name(plan)}.lamina.json", json.dumps(proj)


def _plan(client: str, job: str) -> tuple[pathlib.Path, dict]:
    """The job's directory and its plan: what every download is made from. No plan.json = no such job."""
    jd = job_dir(client, job)
    if not (jd / "plan.json").exists():
        raise HTTPException(404)
    return jd, json.loads((jd / "plan.json").read_text())


def _zip(client: str, jd: pathlib.Path, plan: dict, make_files, name: str) -> Response:
    """A download called `name`: the project file, then the files make_files(tmp) writes under tmp — a folder of its
    own inside the job, gone once zipped — each under its path there."""
    tmp = pathlib.Path(tempfile.mkdtemp(dir=jd))
    try:
        files = make_files(tmp)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(*project_file(client, jd, plan))
            for f in files:
                z.write(f, f.relative_to(tmp).as_posix())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return _zip_response(buf.getvalue(), name)


RUN = time.time_ns()     # a print set kept by an earlier run of the server never matches: the code may have changed


def _zip_response(data: bytes, name: str) -> Response:
    return Response(data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _fmts(fmt: str) -> list[str]:
    """The cut-file formats asked for, in the order asked, unknown ones dropped."""
    return [f for f in fmt.split(",") if f in ("svg", "dxf", "pdf", "eps")]


def _engrave(labels: str) -> str:
    """How a printed part carries its label; anything but the three ways is a groove."""
    return labels if labels in ("none", "groove", "hole") else "groove"


def _scale(plan: dict, scale: float, size: float) -> float:
    """`size` > 0 is the printed model's longest side in mm, and overrides `scale`."""
    return size / max(plan["bbox"]) if size > 0 else scale


@app.get("/api/job/{client}/{job}/export")
def job_export(client: str, job: str, fmt: str = "svg,dxf", labels: int = 1, per_piece: int = 0, key: int = 1, units: str = "",
               grouped: int = 1):
    jd, plan = _plan(client, job)
    plan, fmts = with_units(plan, units), _fmts(fmt)
    name = f"{design_name(plan)}_{plan['mode']}_{'pieces' if per_piece else 'sheets'}_{'-'.join(fmts)}{'' if labels else '_plain'}.zip"
    return _zip(client, jd, plan, lambda tmp: export(plan, tmp, fmts, bool(labels), bool(per_piece), key=bool(key),
                                                    grouped=bool(grouped)), name)


@app.get("/api/job/{client}/{job}/source")
def job_source(client: str, job: str):
    """The uploaded model as base64 (for project files that embed it)."""
    jd = job_dir(client, job)
    if not (jd / "source.txt").exists():
        raise HTTPException(404)
    return model_b64(jd)


@app.get("/api/job/{client}/{job}/proto")
def job_proto(client: str, job: str, scale: float = 1.0, size: float = 0.0, labels: str = "groove", font: float = 5.0, min_thick: float = 1.2, offset: float = 0.2):
    """Prototyping set: every part flat as STL at `scale` (or scaled so the model's longest side = `size` mm), slots
    `offset` printed mm wider than the material, label engraved as a groove or cut as a hole, `font` mm tall at
    least, plus plate.3mf holding every part as a separate named object (OrcaSlicer / PrusaSlicer can then arrange
    them individually) — zipped, with the project file and a README saying how the print differs from the job."""
    jd, plan = _plan(client, job)
    scale = _scale(plan, scale, size)
    name = f"{design_name(plan)}_{plan['mode']}_" + ("print-plates.zip" if plan["params"].get("printed") and abs(scale - 1) < 1e-9
                                                   else f"prototype_x{scale:.3g}.zip")
    # A print set takes seconds: the one made last is kept beside the plan and served again while the plan, the session
    # (the project file in the zip) and these settings are the same. /contents reads its names from it, so the Export
    # tab's label and the download after it cost one build
    stamps = [f.stat().st_mtime_ns for f in (jd / "plan.json", client_dir(client) / "session.json") if f.exists()]
    key = hashlib.sha256(json.dumps([RUN, name, stamps, scale, labels, font, min_thick, offset]).encode()).hexdigest()[:16]
    kept = jd / f"proto-{key}.zip"
    if kept.exists():
        return _zip_response(kept.read_bytes(), name)
    plan, note = proto_plan(plan, scale, min_thick, offset)  # thicker material and the print's own clearance, so the slots fit
    try:
        made = _zip(client, jd, plan, lambda tmp: proto_set(plan, tmp, scale, _engrave(labels), font, min_thick, note=note), name)
    except RuntimeError as e:          # what the set cannot do on this computer, said in its own words (027: no scikit-image on 3.15)
        raise HTTPException(400, str(e)) from None
    for old in jd.glob("proto-*.zip"):                       # one kept set per job: the last one asked for
        old.unlink(missing_ok=True)
    part = kept.with_suffix(".part")
    part.write_bytes(made.body)
    os.replace(part, kept)                                   # whole or not at all: a download never reads half a set
    return made


@app.get("/api/job/{client}/{job}/fit")
def job_fit(client: str, job: str, scale: float = 1.0, size: float = 0.0, labels: str = "groove", font: float = 5.0, min_thick: float = 1.2, offset: float = 0.2, step: float = 0.1):
    """Print fit test: five small assemblies with the job's joints at print slot offsets around `offset` (printed
    mm), each part engraved with its value (see core.solid.fit_set) — plate.3mf, one STL per variant, README, zipped."""
    jd, plan = _plan(client, job)
    scale = _scale(plan, scale, size)
    return _zip(client, jd, plan, lambda tmp: fit_set(plan, tmp, scale, _engrave(labels), font, min_thick, offset, step),
                f"{design_name(plan)}_{plan['mode']}_print-fit-test_x{scale:.3g}.zip")


@app.get("/api/job/{client}/{job}/fitcut")
def job_fitcut(client: str, job: str, fmt: str = "svg,dxf", labels: int = 1, step: float = 0.1, units: str = ""):
    """Fit test as cut files at 1:1 for the real machine and material: five small assemblies with the job's joints
    at slot offsets around its own, a folder of sheets each (see core.solid.fit_sheets) — zipped with a README."""
    jd, plan = _plan(client, job)
    plan, fmts = with_units(plan, units), _fmts(fmt)
    return _zip(client, jd, plan, lambda tmp: fit_sheets(plan, tmp, fmts, bool(labels), step), f"{design_name(plan)}_{plan['mode']}_cut-fit-test_{'-'.join(fmts)}.zip")


@app.get("/api/job/{client}/{job}/kerftest")
def job_kerftest(client: str, job: str, fmt: str = "svg,dxf", labels: int = 1, units: str = ""):
    """The kerf test (core.calibrate): seven squares and their holes, each pair drawn for one kerf around the job's, to cut
    from a scrap first. The square that fits its hole snug gives the kerf to type in. Zipped with a README."""
    jd, plan = _plan(client, job)
    plan, fmts = with_units(plan, units), _fmts(fmt)
    return _zip(client, jd, plan, lambda tmp: kerf_test(plan, tmp, fmts, bool(labels)), f"{design_name(plan)}_kerf-test_{'-'.join(fmts)}.zip")


@app.get("/api/job/{client}/{job}/key")
def job_key(client: str, job: str, units: str = ""):
    """The assembly key on its own (the same text as in the sheets zip): the Export tab's Build it step."""
    _, plan = _plan(client, job)
    plan = with_units(plan, units)
    return Response(key_text(plan), media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{design_name(plan)} assembly-key.txt"'})


@app.get("/api/job/{client}/{job}/standoffs")
def job_standoffs(client: str, job: str, fit: int = 0):
    """The standoffs' print file on its own (the 3MF of the sheets zip), for the printer's button on the Export tab.
    fit=1: the standoffs of the fit test, at the job's own slot offset (their pins do not change with it)."""
    jd, plan = _plan(client, job)
    if not plan.get("standoffs"):
        raise HTTPException(404, "this job has no standoffs")
    design = design_name(plan)
    if fit:
        plan, design = fit_plan(plan, plan["params"]["slot_offset"], plan["params"]["sheet"]), f"{design} fit test"
    tmp = pathlib.Path(tempfile.mkdtemp(dir=jd))
    try:
        f = standoff_files(plan, tmp, design)[0]
        data = f.read_bytes()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return Response(data, media_type="model/3mf", headers={"Content-Disposition": f'attachment; filename="{f.name}"'})


@app.get("/api/job/{client}/{job}/contents")
def job_contents(client: str, job: str, scale: float = 1.0, size: float = 0.0, labels: str = "groove", font: float = 5.0,
                 min_thick: float = 1.2, offset: float = 0.2):
    """What the print files hold, for the Export tab's buttons, read from the files themselves: the names in a printed
    job's print set zip, asked for with the print set button's own settings (job_proto keeps it, so the download that
    follows is the same zip, not a second build), and how many standoffs the fit test prints."""
    _, plan = _plan(client, job)
    out = {}
    if plan["params"].get("printed"):
        made = job_proto(client, job, scale, size, labels, font, min_thick, offset)
        out["print_set"] = zipfile.ZipFile(io.BytesIO(made.body)).namelist()
    if plan.get("standoffs") and not plan["params"].get("printed"):
        fit = fit_plan(plan, plan["params"]["slot_offset"], plan["params"]["sheet"])    # as /standoffs?fit=1 makes it
        out["fit_standoffs"] = len((fit.get("standoffs") or {}).get("items", []))
    return out


@app.get("/api/job/{client}/{job}/stl")
def job_stl(client: str, job: str, part: str = ""):
    return _solid_file(client, job, part, "stl")


@app.get("/api/job/{client}/{job}/step")
def job_step(client: str, job: str, part: str = "", body: int = 0):
    """The same model as true solids for CAD: flat faces, no triangles (see core.step). `body` 1: the whole model
    fused into one solid (core.solid.one_body) instead of a solid per part."""
    return _solid_file(client, job, part, "step", bool(body))


def _solid_file(client, job, part, fmt, body=False):
    _, plan = _plan(client, job)
    try:
        data = solid_bytes(plan, part or None, fmt, body)
    except LookupError:                                       # a label of the plan, or nothing: it names the file too
        raise HTTPException(404, "no such part") from None
    name = f"{design_name(plan)}_{plan['mode']}_{part or ('onebody' if body else 'assembled')}.{fmt}"
    return Response(data, media_type=f"model/{fmt}", headers={"Content-Disposition": f'attachment; filename="{name}"'})


# The downloads by the name the page asks for (/api/job/{client}/{job}/<name>): the browser build binds a query to these
# signatures (web/browser.py), so a download's parameters are written once, here, and nowhere else.
JOB_ROUTES = {"export": job_export, "stl": job_stl, "step": job_step, "source": job_source, "proto": job_proto, "fit": job_fit, "fitcut": job_fitcut, "kerftest": job_kerftest,
              "key": job_key, "standoffs": job_standoffs, "contents": job_contents}


def main():
    """`lamina3d` — what the starters and `uvx lamina3d` run: this app on this computer, with the browser opened on it.
    If the port is taken it is most likely Lamina started earlier, so the browser still lands on something useful."""
    import argparse, uvicorn, webbrowser
    ap = argparse.ArgumentParser(prog="lamina3d", description="Lamina on this computer, at http://localhost:PORT")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--red", action="store_true", help="Metromaderas: atender también a las otras PCs de la red del taller")
    ap.add_argument("--sin-navegador", action="store_true", help="no abrir el navegador (al volver de una actualización)")
    a = ap.parse_args()
    port = a.port
    if not a.sin_navegador:
        threading.Timer(1, webbrowser.open, [f"http://localhost:{port}/inicio"]).start()
    _mm_vigia_arrancar()
    uvicorn.run(app, host="0.0.0.0" if a.red else "127.0.0.1", port=port)  # noqa: S104 — sólo con --red, para las PCs del taller
