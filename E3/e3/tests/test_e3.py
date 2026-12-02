"""Pruebas de la publicación del dataset (E3). Desde la raíz del repo:
    python -m unittest discover -s E3/e3/tests -v
"""
import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import publicar  # noqa: E402


class TestPublicacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.raiz = publicar._demo(cls.tmp / "raiz")
        cls.r = publicar.publicar("9.9.9", cls.raiz, cls.tmp / "dataset", cls.tmp / "dist")
        cls.ds = cls.tmp / "dataset"

    def test_archivos_obligatorios(self):
        for f in ["LICENSE.md", "README.md", "datapackage.json", "diccionario_datos.csv", "SHA256SUMS.txt",
                  "CITATION.cff", "ESTADISTICAS.md", "datos/panel_colima_mensual.csv"]:
            self.assertTrue((self.ds / f).exists(), f)

    def test_licencia_abierta_en_metadatos(self):
        meta = json.loads((self.ds / "datapackage.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["licenses"][0]["name"], "CC-BY-4.0")
        self.assertEqual(meta["version"], "9.9.9")
        self.assertTrue(all("schema" in r or r["format"] == "json" for r in meta["resources"]))

    def test_huellas_verificables(self):
        for linea in (self.ds / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
            huella, ruta = linea.split("  ", 1)
            self.assertEqual(hashlib.sha256((self.ds / ruta).read_bytes()).hexdigest(), huella)

    def test_diccionario_completo(self):
        d = pd.read_csv(self.ds / "diccionario_datos.csv")
        self.assertTrue(d["descripcion"].notna().all(), d[d["descripcion"].isna()])

    def test_zip_descargable(self):
        with zipfile.ZipFile(self.r["zip"]) as z:
            self.assertTrue(any(n.endswith("LICENSE.md") for n in z.namelist()))

    def test_privacidad_detiene_publicacion(self):
        malo = self.tmp / "raiz_mala"
        import shutil
        shutil.copytree(self.raiz, malo)
        f = malo / "E2/e2/data/oro/comercio_municipios.csv"
        pd.read_csv(f).assign(telefono="3121234567").to_csv(f, index=False)
        with self.assertRaises(RuntimeError):
            publicar.publicar("0.0.1", malo, self.tmp / "ds_malo", self.tmp / "dist_malo")
        self.assertFalse((self.tmp / "ds_malo").exists())


if __name__ == "__main__":
    unittest.main()
