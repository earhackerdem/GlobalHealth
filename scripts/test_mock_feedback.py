#!/usr/bin/env python3
"""Pruebas de la capa de revisión del mock (openspec/changes/mock-primero). Sin dependencias; la parte de navegador usa el
Playwright de node_modules (bun install) y se salta con aviso si no está.
Uso: python3 scripts/test_mock_feedback.py
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
SCRIPT = os.path.join(AQUI, "mock-feedback.py")
TRACK = os.path.join(AQUI, "track.py")
NAVEGADOR = os.path.join(AQUI, "mock-feedback-browser.mjs")


def seccion(id_, titulo, tipo=None, requiere=None, origen=None, cuerpo="<p>contenido</p>"):
    attrs = 'data-seccion="%s" data-titulo="%s"' % (id_, titulo)
    if tipo:
        attrs += ' data-tipo="%s"' % tipo
    if requiere:
        attrs += ' data-requiere="%s"' % requiere
    if origen:
        attrs += ' data-origen="%s"' % origen
    return "<section %s>%s</section>" % (attrs, cuerpo)


def pagina(*secciones, lang="es"):
    return ('<!DOCTYPE html><html lang="%s"><head><meta charset="utf-8"><title>Mock</title></head><body>%s</body></html>'
            % (lang, "".join(secciones)))


UNIVERSIDAD = pagina(
    seccion("asignar-materias", "Asignar materias", tipo="convergencia", requiere="mentores,materias"),
    seccion("materias", "Materias"),
    seccion("mentores", "Mentores", origen="real:API /api/v1/mentores"),
    seccion("carreras", "Carreras"),
)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, "product", "prototipos"))
        self.mock = os.path.join(self.dir, "product", "prototipos", "universidad.html")
        self.escribir(UNIVERSIDAD)

    def tearDown(self):
        shutil.rmtree(self.dir)

    def escribir(self, html):
        with open(self.mock, "w", encoding="utf-8") as f:
            f.write(html)

    def leer(self):
        with open(self.mock, encoding="utf-8") as f:
            return f.read()

    def correr(self, *args):
        return subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True)

    def capa(self):
        """El JSON de datos que la capa inyectada lleva (id mf-datos)."""
        html = self.leer()
        ini = html.index('<script type="application/json" id="mf-datos">') + len('<script type="application/json" id="mf-datos">')
        return json.loads(html[ini:html.index("</script>", ini)])


class Capa(Base):
    def test_inyectar_dos_veces_una_capa(self):
        self.assertEqual(self.correr(self.mock).returncode, 0)
        self.assertEqual(self.correr(self.mock).returncode, 0)
        html = self.leer()
        self.assertEqual(html.count("<!-- harness:mock-feedback:start -->"), 1)
        self.assertEqual(html.count("<!-- harness:mock-feedback:end -->"), 1)
        self.assertEqual(self.capa()["version"], 2)

    def test_orden_catalogos_primero(self):
        self.assertEqual(self.correr(self.mock).returncode, 0)
        orden = [s["id"] for s in self.capa()["orden"]]
        self.assertLess(orden.index("mentores"), orden.index("asignar-materias"))
        self.assertLess(orden.index("materias"), orden.index("asignar-materias"))
        self.assertEqual(orden[-1], "asignar-materias")
        datos = {s["id"]: s for s in self.capa()["secciones"]}
        self.assertEqual(datos["asignar-materias"]["requiere_titulos"], ["Mentores", "Materias"])

    def test_requisito_inexistente(self):
        self.escribir(pagina(seccion("horarios", "Horarios", tipo="convergencia", requiere="aulas")))
        antes = self.leer()
        r = self.correr(self.mock)
        self.assertEqual(r.returncode, 1)
        self.assertIn("aulas", r.stdout + r.stderr)
        self.assertEqual(self.leer(), antes)

    def test_ciclo(self):
        self.escribir(pagina(seccion("a", "A", requiere="b"), seccion("b", "B", requiere="a")))
        antes = self.leer()
        r = self.correr(self.mock)
        self.assertEqual(r.returncode, 1)
        self.assertIn("cycle", (r.stdout + r.stderr).lower())  # los mensajes del harness van en inglés (D9)
        self.assertEqual(self.leer(), antes)

    def test_sin_secciones(self):
        self.escribir(pagina())
        r = self.correr(self.mock)
        self.assertEqual(r.returncode, 1)
        self.assertIn("data-seccion", r.stdout + r.stderr)

    def test_origen_por_defecto(self):
        self.assertEqual(self.correr(self.mock).returncode, 0)
        datos = {s["id"]: s for s in self.capa()["secciones"]}
        self.assertEqual(datos["carreras"]["origen"], "simulado")
        self.assertIn("carreras", [s["id"] for s in self.capa()["secciones"] if s["origen"] == "simulado"])

    def test_origen_real(self):
        self.assertEqual(self.correr(self.mock).returncode, 0)
        datos = {s["id"]: s for s in self.capa()["secciones"]}
        self.assertEqual(datos["mentores"]["origen"], "real")
        self.assertEqual(datos["mentores"]["fuente"], "API /api/v1/mentores")

    def test_check_no_escribe(self):
        antes = self.leer()
        r = self.correr(self.mock, "--check")
        self.assertEqual(r.returncode, 0)
        self.assertIn("asignar-materias", r.stdout)
        self.assertEqual(self.leer(), antes)


class Aprobacion(Base):
    def proyecto_mvp(self):
        with open(os.path.join(self.dir, "harness.json"), "w") as f:
            json.dump({"name": "t", "track": "mvp"}, f)

    def track_check(self):
        r = subprocess.run([sys.executable, TRACK, "--root", self.dir, "check"], capture_output=True, text=True)
        return r.stdout + r.stderr

    def test_huella_estable_al_reinyectar(self):
        self.assertEqual(self.correr(self.mock).returncode, 0)
        h1 = self.capa()["huella"]
        self.assertEqual(self.correr(self.mock, "--version", "7", "--cambios", "otra cosa").returncode, 0)
        self.assertEqual(self.capa()["huella"], h1)
        self.assertEqual(self.capa()["version"], 7)

    def test_track_check_aprobado_vigente(self):
        self.proyecto_mvp()
        self.assertEqual(self.correr(self.mock).returncode, 0)
        self.assertIn("no approved mock", self.track_check())
        self.assertEqual(self.correr("--aprobar", self.mock, "--por", "Persona de prueba").returncode, 0)
        reg = os.path.join(self.dir, "product", "prototipos", "universidad.aprobado.md")
        self.assertTrue(os.path.isfile(reg))
        texto = open(reg, encoding="utf-8").read()
        self.assertIn("aprobado_por: Persona de prueba", texto)
        salida = self.track_check()
        self.assertNotIn("no approved mock", salida)
        self.assertNotIn("changed since its approval", salida)

    def test_track_check_mock_cambiado(self):
        self.proyecto_mvp()
        self.assertEqual(self.correr(self.mock).returncode, 0)
        self.assertEqual(self.correr("--aprobar", self.mock, "--por", "Persona de prueba").returncode, 0)
        self.escribir(self.leer().replace("<p>contenido</p>", "<p>otra pantalla</p>", 1))
        salida = self.track_check()
        self.assertIn("universidad", salida)
        self.assertIn("changed since its approval", salida)

    def test_aprobar_sin_nombre(self):
        self.assertEqual(self.correr(self.mock).returncode, 0)
        self.assertNotEqual(self.correr("--aprobar", self.mock).returncode, 0)


class AprobacionApp(Base):
    """Una pantalla de la app se aprueba con la huella de su código (tipo: app)."""

    def setUp(self):
        super().setUp()
        with open(os.path.join(self.dir, "harness.json"), "w") as f:
            json.dump({"name": "t", "track": "mvp"}, f)
        os.makedirs(os.path.join(self.dir, "src", "pantalla"))
        self.pantalla = os.path.join(self.dir, "src", "pantalla", "resumen.tsx")
        self.escribir_pantalla("<p>resumen</p>")
        codigo = ["src/pantalla"]
        spec = importlib.util.spec_from_file_location("mock_feedback", SCRIPT)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        self.registro = os.path.join(self.dir, "product", "prototipos", "resumen.aprobado.md")
        with open(self.registro, "w", encoding="utf-8") as f:
            f.write("---\nmock: /resumen\ntipo: app\nversion: 1\naprobado_por: Persona de prueba\nfecha: 2026-12-17\n"
                    "commit: abc\ncodigo: %s\nhuella: %s\n---\n" % (json.dumps(codigo), modulo.huella_codigo(self.dir, codigo)))

    def escribir_pantalla(self, texto, ruta=None):
        with open(ruta or self.pantalla, "w", encoding="utf-8") as f:
            f.write(texto)

    def track_check(self):
        r = subprocess.run([sys.executable, TRACK, "--root", self.dir, "check"], capture_output=True, text=True)
        return r.stdout + r.stderr

    def test_vigente_sin_cambios(self):
        salida = self.track_check()
        self.assertNotIn("no approved mock", salida)
        self.assertNotIn("changed since its approval", salida)

    def test_vence_si_cambia_un_archivo_del_codigo(self):
        self.escribir_pantalla("<p>otra pantalla</p>")
        self.assertIn("changed since its approval", self.track_check())

    def test_vence_si_aparece_un_archivo_en_el_codigo(self):
        self.escribir_pantalla("export {}", os.path.join(os.path.dirname(self.pantalla), "nuevo.ts"))
        self.assertIn("changed since its approval", self.track_check())

    def test_no_vence_por_un_archivo_fuera_del_codigo(self):
        self.escribir_pantalla("otra cosa", os.path.join(self.dir, "src", "ajeno.ts"))
        self.assertNotIn("changed since its approval", self.track_check())


def playwright_disponible():
    if not shutil.which("node"):
        return False
    r = subprocess.run(["node", "-e", "require.resolve('playwright')"], cwd=RAIZ, capture_output=True)
    return r.returncode == 0


@unittest.skipUnless(playwright_disponible(), "sin Playwright en node_modules (bun install)")
class Navegador(Base):
    def escenario(self, nombre):
        self.assertEqual(self.correr(self.mock, "--version", "2").returncode, 0)
        r = subprocess.run(["node", NAVEGADOR, self.mock, nombre], cwd=RAIZ, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def test_navegador_copiar_dos_secciones(self):
        res = self.escenario("copiar")
        texto = res["portapapeles"]
        self.assertTrue(texto.startswith("Feedback del mock universidad · v2"), texto)
        self.assertIn("Carreras (carreras)", texto)
        self.assertIn("falta la clave de la carrera", texto)
        self.assertIn("Materias (materias)", texto)
        self.assertIn("ordenar por semestre", texto)
        self.assertNotIn("Mentores (mentores)", texto)

    def test_navegador_recargar_conserva(self):
        res = self.escenario("recargar")
        self.assertEqual(res["carreras"], "falta la clave de la carrera")


if __name__ == "__main__":
    unittest.main(verbosity=2)
