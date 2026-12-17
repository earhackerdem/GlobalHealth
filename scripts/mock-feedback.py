#!/usr/bin/env python3
"""The mock's review layer (mock-primero): feedback per section, data capture order, data origin, and approval.

Injects into any mock HTML (made by the agent, v0, Lovable…) a layer that reads these marks from the page:
  data-seccion="<id>" data-titulo="<text>"           every reviewable screen or block (required)
  data-tipo="catalogo|convergencia|proceso"          default catalogo; catalogs are captured first
  data-requiere="<id>,<id>"                          sections whose data must exist before this one
  data-origen="simulado|real:<source>"               default simulado
The layer adds, per section, its origin tag, "Requires: …" and a feedback box kept in localStorage; and a bar with the
mock's name, version, what changed, the origin summary, the capture order, "Copy feedback" and "Approve mock".
The fingerprint is sha256 of the HTML without the layer, so re-injecting never invalidates an approval; changing a
screen does. Texts follow <html lang> (es, otherwise en).

Usage:
  python3 scripts/mock-feedback.py MOCK.html [--version N] [--cambios TEXT]   inject or refresh the layer
  python3 scripts/mock-feedback.py MOCK.html --check                         validate and print the capture order
  python3 scripts/mock-feedback.py --aprobar MOCK.html --por NAME            write <slug>.aprobado.md next to the mock
  python3 scripts/mock-feedback.py --capa-app REVISION.json                  print the layer for a screen of the real app
  python3 scripts/mock-feedback.py --aprobar-app REVISION.json --por NAME    approve that screen: commit + screenshots
A screen of the app is described by a JSON file (slug, version, cambios, ruta, codigo, secciones); its fingerprint is
sha256 of the files under `codigo`, so changing the screen expires the approval and unrelated commits don't.
Exit 0 ok · 1 the marks are wrong (nothing written) · 2 usage
"""
import argparse
import datetime
import hashlib
import heapq
import html as htmlmod
import json
import os
import re
import subprocess
import sys
from html.parser import HTMLParser

START = "<!-- harness:mock-feedback:start -->"
END = "<!-- harness:mock-feedback:end -->"
LAYER = re.compile(re.escape(START) + r".*?" + re.escape(END) + r"\n?", re.S)
TIPOS = {"catalogo": 0, "convergencia": 1, "proceso": 2}

TEXTOS = {
    "es": {
        "mock": "Mock", "version": "versión", "cambios": "Cambios en esta versión", "sin_cambios": "Primera versión",
        "copiar": "Copiar feedback", "aprobar": "Aprobar mock", "orden": "Orden de captura", "origen": "Origen de datos",
        "simulado": "simulado", "real": "real", "requiere": "Requiere", "feedback": "Feedback de esta sección",
        "placeholder": "¿Qué cambiarías aquí? Puedes referirte a otra sección por su nombre.",
        "copiado": "Copiado: pégalo en el chat", "vacio": "Aún no hay feedback escrito",
        "nombre": "¿Quién aprueba? (tu nombre)", "aprobado_copiado": "Aprobación copiada: pégala en el chat",
        "sin_memoria": "Este navegador no guarda el feedback al recargar: cópialo antes de cerrar",
        "todo_simulado": "Todo simulado", "simuladas": "simuladas", "reales": "reales",
        "catalogo": "catálogo", "convergencia": "convergencia", "proceso": "proceso",
        "feedback_de": "Feedback del mock", "apruebo": "Apruebo el mock", "huella": "huella", "por": "Aprobado por",
        "corre": "Registro", "ocultar": "Ocultar capa", "mostrar": "Revisión", "detalles": "Orden y origen",
    },
    "en": {
        "mock": "Mock", "version": "version", "cambios": "Changes in this version", "sin_cambios": "First version",
        "copiar": "Copy feedback", "aprobar": "Approve mock", "orden": "Capture order", "origen": "Data origin",
        "simulado": "mock data", "real": "real", "requiere": "Requires", "feedback": "Feedback on this section",
        "placeholder": "What would you change here? You can refer to another section by name.",
        "copiado": "Copied: paste it in the chat", "vacio": "No feedback written yet",
        "nombre": "Who approves? (your name)", "aprobado_copiado": "Approval copied: paste it in the chat",
        "sin_memoria": "This browser does not keep feedback on reload: copy it before closing",
        "todo_simulado": "All mock data", "simuladas": "mock", "reales": "real",
        "catalogo": "catalog", "convergencia": "convergence", "proceso": "process",
        "feedback_de": "Feedback on mock", "apruebo": "I approve mock", "huella": "fingerprint", "por": "Approved by",
        "corre": "Record", "ocultar": "Hide layer", "mostrar": "Review", "detalles": "Order and origin",
    },
}


class Marcas(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.secciones, self.lang = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html" and self.lang is None:
            self.lang = (a.get("lang") or "").lower()
        if "data-seccion" in a:
            self.secciones.append(a)


def sin_capa(texto):
    return LAYER.sub("", texto)


def huella(texto):
    return hashlib.sha256(sin_capa(texto).encode("utf-8")).hexdigest()


def capa_anterior(texto):
    m = re.search(r'<script type="application/json" id="mf-datos">(.*?)</script>', texto, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1).replace("<\\/", "</"))
    except ValueError:
        return None


def leer_secciones(texto):
    """→ (secciones, idioma, errores). Cada sección: id, titulo, tipo, requiere, origen, fuente, posición."""
    p = Marcas()
    p.feed(sin_capa(texto))
    errores, secciones, vistos = [], [], set()
    for i, a in enumerate(p.secciones):
        sid = (a.get("data-seccion") or "").strip()
        if not sid:
            errores.append("a data-seccion is empty")
            continue
        if sid in vistos:
            errores.append("data-seccion «%s» appears twice" % sid)
            continue
        vistos.add(sid)
        tipo = (a.get("data-tipo") or "catalogo").strip().lower()
        if tipo not in TIPOS:
            errores.append("section «%s»: data-tipo «%s» is not one of %s" % (sid, tipo, ", ".join(TIPOS)))
            tipo = "catalogo"
        origen = (a.get("data-origen") or "simulado").strip()
        fuente = ""
        if origen.lower().startswith("real"):
            fuente = origen.split(":", 1)[1].strip() if ":" in origen else ""
            origen = "real"
        else:
            origen = "simulado"
        requiere = [r.strip() for r in (a.get("data-requiere") or "").split(",") if r.strip()]
        secciones.append({"id": sid, "titulo": (a.get("data-titulo") or sid).strip(), "tipo": tipo,
                          "requiere": requiere, "origen": origen, "fuente": fuente, "pos": i})
    if not secciones and not errores:
        errores.append("no section marked: add data-seccion=\"<id>\" data-titulo=\"<title>\" to every screen or block")
    ids = {s["id"]: s for s in secciones}
    for s in secciones:
        for r in s["requiere"]:
            if r not in ids:
                errores.append("section «%s» requires «%s», which is not a data-seccion in this mock" % (s["id"], r))
        s["requiere_titulos"] = [ids[r]["titulo"] for r in s["requiere"] if r in ids]
    lang = "es" if (p.lang or "").startswith("es") else "en"
    return secciones, lang, errores


def ordenar(secciones):
    """Capture order: a section after everything it requires; among the ready ones, catalogs first, then page order.
    → (order, cycle) where cycle lists the ids left when there is one."""
    ids = {s["id"]: s for s in secciones}
    pendientes = {s["id"]: {r for r in s["requiere"] if r in ids} for s in secciones}
    listos = [(TIPOS[s["tipo"]], s["pos"], s["id"]) for s in secciones if not pendientes[s["id"]]]
    heapq.heapify(listos)
    orden = []
    while listos:
        _, _, sid = heapq.heappop(listos)
        orden.append(ids[sid])
        for otro, faltan in pendientes.items():
            if sid in faltan:
                faltan.discard(sid)
                if not faltan:
                    s = ids[otro]
                    heapq.heappush(listos, (TIPOS[s["tipo"]], s["pos"], otro))
    ciclo = [sid for sid, faltan in pendientes.items() if faltan]
    return orden, ciclo


def validar(texto):
    secciones, lang, errores = leer_secciones(texto)
    orden, ciclo = ordenar(secciones) if not errores else ([], [])
    if ciclo:
        errores.append("cycle in data-requiere between: %s" % ", ".join(sorted(ciclo)))
    return secciones, orden, lang, errores


def construir_capa(slug, version, cambios, secciones, orden, lang, hue, app=None):
    t = TEXTOS[lang]
    datos = {
        "slug": slug, "version": version, "cambios": cambios, "huella": hue, "lang": lang,
        "secciones": [{k: s[k] for k in ("id", "titulo", "tipo", "requiere", "requiere_titulos", "origen", "fuente")}
                      for s in secciones],
        "orden": [{"id": s["id"], "titulo": s["titulo"], "tipo": s["tipo"]} for s in orden],
        "textos": t,
    }
    if app:
        datos["app"] = app
    js_datos = json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")
    return START + "\n" + ESTILO + '\n<script type="application/json" id="mf-datos">' + js_datos + "</script>\n" + \
        "<script>" + SCRIPT_JS + "</script>\n" + END + "\n"


def inyectar(ruta, version=None, cambios=None):
    texto = open(ruta, encoding="utf-8").read()
    secciones, orden, lang, errores = validar(texto)
    if errores:
        return None, errores
    previa = capa_anterior(texto) or {}
    if version is None:
        version = int(previa.get("version") or 0) + 1
    if cambios is None:
        cambios = "" if previa.get("version") != version else previa.get("cambios", "")
    slug = os.path.splitext(os.path.basename(ruta))[0]
    capa = construir_capa(slug, version, cambios, secciones, orden, lang, huella(texto))
    base = sin_capa(texto)
    i = base.lower().rfind("</body>")
    nuevo = base[:i] + capa + base[i:] if i >= 0 else base + capa
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(nuevo)
    return {"version": version, "orden": orden, "secciones": secciones}, []


def aprobar(ruta, por, hoy=None):
    texto = open(ruta, encoding="utf-8").read()
    previa = capa_anterior(texto) or {}
    slug = os.path.splitext(os.path.basename(ruta))[0]
    destino = os.path.join(os.path.dirname(ruta), slug + ".aprobado.md")
    fecha = hoy or datetime.date.today().isoformat()
    with open(destino, "w", encoding="utf-8") as f:
        f.write("---\nmock: %s\nversion: %s\naprobado_por: %s\nfecha: %s\nhuella: %s\n---\n"
                "%s aprobó el mock `%s` (versión %s). Si el mock cambia, la aprobación deja de valer: "
                "`make track-check` lo dice y se renueva con `make mock-aprobar`.\n"
                % (os.path.basename(ruta), previa.get("version", 0), por, fecha, huella(texto),
                   por, os.path.basename(ruta), previa.get("version", 0)))
    return destino


def huella_codigo(raiz, rutas):
    h = hashlib.sha256()
    archivos = []
    for ruta in rutas:
        completa = os.path.join(raiz, ruta)
        if os.path.isdir(completa):
            for base, _, nombres in os.walk(completa):
                archivos += [os.path.relpath(os.path.join(base, n), raiz) for n in nombres if not n.startswith(".")]
        elif os.path.isfile(completa):
            archivos.append(ruta)
    for rel in sorted(archivos):
        with open(os.path.join(raiz, rel), "rb") as f:
            h.update(rel.replace(os.sep, "/").encode() + b"\0" + hashlib.sha256(f.read()).digest())
    return h.hexdigest()


def capa_app(ruta_json):
    r = json.load(open(ruta_json, encoding="utf-8"))
    secciones = [{"id": s["id"], "titulo": s["titulo"], "tipo": s.get("tipo", "proceso"), "requiere": [],
                  "requiere_titulos": [], "origen": "simulado", "fuente": "", "pos": i}
                 for i, s in enumerate(r["secciones"])]
    orden, _ = ordenar(secciones)
    raiz = raiz_repo(ruta_json)
    return construir_capa(r["slug"], r["version"], r.get("cambios", ""), secciones, orden, "es",
                          huella_codigo(raiz, r["codigo"]), app={"ruta": r["ruta"]})


def raiz_repo(ruta):
    return subprocess.check_output(["git", "-C", os.path.dirname(os.path.abspath(ruta)), "rev-parse", "--show-toplevel"],
                                   text=True).strip()


def aprobar_app(ruta_json, por, hoy=None):
    r = json.load(open(ruta_json, encoding="utf-8"))
    raiz = raiz_repo(ruta_json)
    sucio = subprocess.check_output(["git", "-C", raiz, "status", "--porcelain", "--", "frontend"], text=True).strip()
    if sucio:
        raise SystemExit("✗ frontend/ has uncommitted changes: the approval points at a commit, commit them first\n" + sucio)
    commit = subprocess.check_output(["git", "-C", raiz, "rev-parse", "HEAD"], text=True).strip()
    prototipos = os.path.join(raiz, "product", "prototipos")
    carpeta = os.path.join(prototipos, r["slug"])
    os.makedirs(carpeta, exist_ok=True)
    subprocess.run(["node", "mock/screenshots.mjs", r.get("captura") or r["ruta"], carpeta], cwd=os.path.join(raiz, "frontend"), check=True)
    destino = os.path.join(prototipos, r["slug"] + ".aprobado.md")
    fecha = hoy or datetime.date.today().isoformat()
    with open(destino, "w", encoding="utf-8") as f:
        f.write("---\nmock: %s\ntipo: app\nversion: %s\naprobado_por: %s\nfecha: %s\ncommit: %s\ncodigo: %s\nhuella: %s\n---\n"
                "%s aprobó la pantalla `%s` de la app (versión %s) en el commit `%s`. Si cambia su código, la aprobación "
                "deja de valer: `make track-check` lo dice y se renueva con `make mock-aprobar-app`.\n\n"
                "![Escritorio](%s/escritorio.png)\n\n![Celular](%s/celular.png)\n"
                % (r["ruta"], r["version"], por, fecha, commit, json.dumps(r["codigo"]), huella_codigo(raiz, r["codigo"]),
                   por, r["ruta"], r["version"], commit[:7], r["slug"], r["slug"]))
    return destino


def aprobaciones(raiz):
    """→ (vigentes, vencidas): each (slug, path of the record). For scripts/track.py check."""
    carpeta = os.path.join(raiz, "product", "prototipos")
    vigentes, vencidas = [], []
    if not os.path.isdir(carpeta):
        return vigentes, vencidas
    for nombre in sorted(os.listdir(carpeta)):
        if not nombre.endswith(".aprobado.md"):
            continue
        reg = os.path.join(carpeta, nombre)
        campos = dict(re.findall(r"^(\w+):\s*(.*)$", open(reg, encoding="utf-8").read().split("\n---", 1)[0], re.M))
        mock = os.path.join(carpeta, campos.get("mock") or nombre.replace(".aprobado.md", ".html"))
        slug = nombre[: -len(".aprobado.md")]
        if campos.get("tipo") == "app":
            igual = huella_codigo(raiz, json.loads(campos.get("codigo") or "[]")) == campos.get("huella")
            (vigentes if igual else vencidas).append((slug, reg))
            continue
        if os.path.isfile(mock) and huella(open(mock, encoding="utf-8").read()) == campos.get("huella"):
            vigentes.append((slug, reg))
        else:
            vencidas.append((slug, reg))
    return vigentes, vencidas


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mock", nargs="?")
    ap.add_argument("--version", type=int)
    ap.add_argument("--cambios")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--aprobar", metavar="MOCK")
    ap.add_argument("--por")
    ap.add_argument("--capa-app", metavar="JSON")
    ap.add_argument("--aprobar-app", metavar="JSON")
    a = ap.parse_args(argv)
    if a.capa_app:
        sys.stdout.write(capa_app(a.capa_app))
        return 0
    if a.aprobar_app:
        if not (a.por or "").strip():
            print("✗ --por <name> is required: the person who approves, in their own words", file=sys.stderr)
            return 2
        print("✓ approval recorded: %s" % aprobar_app(a.aprobar_app, a.por.strip()))
        return 0
    if a.aprobar:
        if not (a.por or "").strip():
            print("✗ --por <name> is required: the person who approves, in their own words", file=sys.stderr)
            return 2
        if not os.path.isfile(a.aprobar):
            print("✗ no such mock: %s" % a.aprobar, file=sys.stderr)
            return 2
        print("✓ approval recorded: %s" % aprobar(a.aprobar, a.por.strip()))
        return 0
    if not a.mock or not os.path.isfile(a.mock):
        ap.print_usage(sys.stderr)
        return 2
    if a.check:
        secciones, orden, _, errores = validar(open(a.mock, encoding="utf-8").read())
    else:
        res, errores = inyectar(a.mock, a.version, a.cambios)
        orden = res["orden"] if res else []
    if errores:
        for e in errores:
            print("✗ " + e)
        print("mock-feedback: nothing written")
        return 1
    print("capture order:")
    for n, s in enumerate(orden, 1):
        print("  %d. %s (%s) [%s]" % (n, s["id"], s["titulo"], s["tipo"]))
    if not a.check:
        print("✓ layer v%s injected in %s" % (res["version"], a.mock))
    return 0


ESTILO = """<style id="mf-estilo">
.mf-barra{position:fixed;left:12px;right:12px;bottom:12px;z-index:2147483000;background:#111827;color:#f9fafb;
 font:14px/1.4 system-ui,-apple-system,sans-serif;border-radius:12px;box-shadow:0 8px 30px rgba(0,0,0,.35);padding:10px 14px}
.mf-barra[hidden]{display:none}
.mf-barra *{box-sizing:border-box}.mf-fila{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}
.mf-barra b{font-weight:600}.mf-barra button{font:inherit;border:0;border-radius:8px;padding:6px 12px;cursor:pointer}
.mf-copiar{background:#fbbf24;color:#111827}.mf-aprobar{background:#10b981;color:#052e16}.mf-plegar{background:#374151;color:#f9fafb}
.mf-det{margin-top:8px;display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:8px 18px;max-height:40vh;overflow:auto}
.mf-det ol{margin:4px 0 0 18px;padding:0}.mf-aviso{color:#fbbf24}.mf-estado{color:#a7f3d0}
.mf-barra.mf-plegada .mf-det,.mf-barra:not(.mf-abierta) .mf-det{display:none}.mf-det-btn{background:#374151;color:#f9fafb}
.mf-caja{margin:12px 0 4px;border:2px dashed #fbbf24;border-radius:10px;padding:10px;background:#fffbeb;color:#111827;
 font:13px/1.4 system-ui,-apple-system,sans-serif}
.mf-caja textarea{width:100%;min-height:64px;margin-top:6px;font:inherit;border:1px solid #d1d5db;border-radius:6px;padding:6px}
.mf-etq{display:inline-block;border-radius:999px;padding:1px 8px;font-size:12px;font-weight:600;margin-right:6px}
.mf-sim{background:#e5e7eb;color:#374151}.mf-real{background:#d1fae5;color:#065f46}.mf-tipo{background:#e0e7ff;color:#3730a3}
body{padding-bottom:140px}
</style>"""

SCRIPT_JS = r"""
(function(){
  var D = JSON.parse(document.getElementById('mf-datos').textContent), T = D.textos;
  var clave = function(id){ return 'mock:' + D.slug + ':' + id; };
  var memoria = true;
  try { localStorage.setItem('mf:prueba', '1'); localStorage.removeItem('mf:prueba'); } catch (e) { memoria = false; }
  var el = function(tag, cls, txt){ var n = document.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; };
  var porId = {}; D.secciones.forEach(function(s){ porId[s.id] = s; });
  var borrador = {}, plegada = false;
  var decorar = function(nodo){
    var s = porId[nodo.getAttribute('data-seccion')]; if (!s || nodo.querySelector('[data-mf-caja]')) return;
    var caja = el('div', 'mf-caja'); caja.setAttribute('data-mf-caja', s.id);
    if (plegada) caja.style.display = 'none';
    var cab = el('div');
    cab.appendChild(el('span', 'mf-etq ' + (s.origen === 'real' ? 'mf-real' : 'mf-sim'),
      s.origen === 'real' ? T.real + (s.fuente ? ': ' + s.fuente : '') : T.simulado));
    cab.appendChild(el('span', 'mf-etq mf-tipo', T[s.tipo] || s.tipo));
    cab.appendChild(el('b', null, s.titulo));
    caja.appendChild(cab);
    if (s.requiere_titulos.length) caja.appendChild(el('div', null, T.requiere + ': ' + s.requiere_titulos.join(', ')));
    var area = el('textarea'); area.setAttribute('data-mf-feedback', s.id); area.placeholder = T.placeholder;
    area.setAttribute('aria-label', T.feedback + ': ' + s.titulo);
    area.value = (memoria ? localStorage.getItem(clave(s.id)) : borrador[s.id]) || '';
    area.addEventListener('input', function(){ borrador[s.id] = area.value; if (memoria) { try { localStorage.setItem(clave(s.id), area.value); } catch (e) {} } });
    caja.appendChild(area);
    nodo.appendChild(caja);
  };
  var decorarTodo = function(){ document.querySelectorAll('[data-seccion]').forEach(decorar); };
  decorarTodo();
  var barra = el('div', 'mf-barra'); barra.setAttribute('data-mf-barra', '');
  var fila = el('div', 'mf-fila');
  fila.appendChild(el('b', null, T.mock + ' ' + D.slug + ' · ' + T.version + ' ' + D.version));
  var reales = D.secciones.filter(function(s){ return s.origen === 'real'; });
  fila.appendChild(el('span', null, reales.length ? (reales.length + ' ' + T.reales + ' · ' + (D.secciones.length - reales.length) + ' ' + T.simuladas) : T.todo_simulado));
  var estado = el('span', 'mf-estado'); estado.setAttribute('aria-live', 'polite');
  var bCopiar = el('button', 'mf-copiar', T.copiar); bCopiar.setAttribute('data-mf-accion', 'copiar');
  var bAprobar = el('button', 'mf-aprobar', T.aprobar); bAprobar.setAttribute('data-mf-accion', 'aprobar');
  var bPlegar = el('button', 'mf-plegar', T.ocultar);
  var bDet = el('button', 'mf-det-btn', T.detalles); bDet.setAttribute('aria-expanded', 'false');
  bDet.addEventListener('click', function(){ var a = barra.classList.toggle('mf-abierta'); bDet.setAttribute('aria-expanded', a ? 'true' : 'false'); });
  fila.appendChild(bCopiar); fila.appendChild(bAprobar); fila.appendChild(bDet); fila.appendChild(bPlegar); fila.appendChild(estado);
  if (!memoria) fila.appendChild(el('span', 'mf-aviso', T.sin_memoria));
  barra.appendChild(fila);
  var det = el('div', 'mf-det');
  var c1 = el('div'); c1.appendChild(el('b', null, T.cambios)); c1.appendChild(el('div', null, D.cambios || T.sin_cambios)); det.appendChild(c1);
  var c2 = el('div'); c2.appendChild(el('b', null, T.orden)); var ol = el('ol');
  D.orden.forEach(function(s){ ol.appendChild(el('li', null, s.titulo + ' (' + (T[s.tipo] || s.tipo) + ')')); });
  c2.appendChild(ol); det.appendChild(c2);
  var c3 = el('div'); c3.appendChild(el('b', null, T.origen)); var ul = el('ul');
  if (!reales.length) ul.appendChild(el('li', null, T.todo_simulado));
  reales.forEach(function(s){ ul.appendChild(el('li', null, s.titulo + ': ' + (s.fuente || T.real))); });
  c3.appendChild(ul); det.appendChild(c3);
  barra.appendChild(det);
  document.body.appendChild(barra);
  if (D.app) {
    var alCambiar = function(){ decorarTodo(); var fuera = location.pathname !== D.app.ruta; if (barra.hidden !== fuera) barra.hidden = fuera; };
    new MutationObserver(alCambiar).observe(document.body, {childList: true, subtree: true});
    alCambiar();
  }
  var avisar = function(t){ estado.textContent = t; };
  var copiar = function(texto, ok){
    var hecho = function(){ avisar(ok); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(texto).then(hecho, function(){ respaldo(texto); hecho(); });
    } else { respaldo(texto); hecho(); }
  };
  var respaldo = function(texto){
    var a = el('textarea'); a.value = texto; document.body.appendChild(a); a.select();
    try { document.execCommand('copy'); } catch (e) {} a.remove();
  };
  bCopiar.addEventListener('click', function(){
    var partes = [];
    D.secciones.forEach(function(s){
      var a = document.querySelector('[data-mf-feedback="' + s.id + '"]');
      var v = a ? a.value.trim() : '';
      if (v) partes.push('## ' + s.titulo + ' (' + s.id + ')\n' + v);
    });
    if (!partes.length) { avisar(T.vacio); return; }
    copiar(T.feedback_de + ' ' + D.slug + ' · v' + D.version + '\n\n' + partes.join('\n\n') + '\n', T.copiado);
  });
  bAprobar.addEventListener('click', function(){
    var nombre = (window.prompt(T.nombre) || '').trim(); if (!nombre) return;
    var orden = D.app ? 'make mock-aprobar-app SLUG=' + D.slug : 'make mock-aprobar FILE=product/prototipos/' + D.slug + '.html';
    copiar(T.apruebo + ' ' + D.slug + ' · v' + D.version + ' (' + T.huella + ' ' + D.huella.slice(0, 12) + '). ' + T.por + ': ' + nombre +
      '.\n' + T.corre + ': ' + orden + ' APROBADO_POR="' + nombre + '"\n', T.aprobado_copiado);
  });
  bPlegar.addEventListener('click', function(){
    plegada = barra.classList.toggle('mf-plegada');
    bPlegar.textContent = plegada ? T.mostrar : T.ocultar;
    document.querySelectorAll('[data-mf-caja]').forEach(function(c){ c.style.display = plegada ? 'none' : ''; });
  });
})();
"""

if __name__ == "__main__":
    sys.exit(main())
