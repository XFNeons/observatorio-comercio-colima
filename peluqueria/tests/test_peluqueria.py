"""Pruebas del Observatorio de la Peluquería (desde la raíz: python -m unittest discover -s peluqueria/tests -v)."""
import unittest

import numpy as np
import pandas as pd

import tempfile
from pathlib import Path

from peluqueria.src import analisis, calidad, competencia, config, generar_ejemplo, lectura, pipeline

SHA = "a" * 64


def bronce(filas):
    base = {"id_cita": "1", "fecha": "2026-11-03", "hora_inicio": "11:00", "servicio": "Corte caballero",
            "estilista": "Estilista A", "cliente_id": "C-0001", "canal": "WhatsApp", "estado": "atendida",
            "precio": "150", "propina": "0", "metodo_pago": "efectivo"}
    df = pd.DataFrame([{**base, **f} for f in filas])
    return df.assign(archivo_bronce="prueba.csv", fila_bronce=np.arange(2, len(df) + 2), sha256_bronce=SHA,
                     fecha_ingesta="2026-12-01T00:00:00+00:00")


def puerta(filas):
    norm, info = pipeline.normalizar(bronce(filas))
    v, c, r = calidad.aplicar_puerta(norm, escribir=False, hoy=pd.Timestamp("2026-12-06"))
    return v, c, info


class Normalizacion(unittest.TestCase):
    def test_limpia_formatos_sin_perder_la_cita(self):
        v, c, _ = puerta([{"id_cita": "1", "precio": "$1,200.00", "servicio": "  TRATAMIENTO o keratina ",
                           "fecha": "03/11/2026"}])
        self.assertEqual(len(c), 0)
        self.assertEqual(v.loc[0, "precio"], 1200)
        self.assertEqual(v.loc[0, "servicio"], "Tratamiento o keratina")
        self.assertEqual(v.loc[0, "fecha"], pd.Timestamp("2026-11-03"))

    def test_traslape_de_exportaciones_no_duplica(self):
        _, _, info = puerta([{"id_cita": "1"}, {"id_cita": "1", "fecha": "03/11/2026"}])
        self.assertEqual(info["duplicados_exactos_eliminados"], 1)


class PuertaDeCalidad(unittest.TestCase):
    def test_cada_regla_manda_a_cuarentena_con_motivo(self):
        v, c, _ = puerta([
            {"id_cita": "1"},                                             # válida
            {"id_cita": "2", "servicio": "Corte cabaero"},                # fuera de catálogo
            {"id_cita": "3", "hora_inicio": "21:30"},                     # fuera de horario
            {"id_cita": "4", "fecha": "2026-11-02"},                      # lunes: cerrado
            {"id_cita": "5", "precio": "-150"},                           # negativo
            {"id_cita": "6", "precio": "15000"},                          # implausible
            {"id_cita": "7", "fecha": "2025-02-31"},                      # fecha inválida
            {"id_cita": "8", "metodo_pago": ""},                          # atendida sin pago
            {"id_cita": "9", "estilista": "Estilista Z"},                 # personal desconocido
        ])
        self.assertEqual(list(v["id_cita"]), ["1"])
        self.assertEqual(sorted(c["id_cita"]), [str(i) for i in range(2, 10)])
        self.assertTrue(c["motivo"].str.len().gt(0).all())

    def test_id_repetido_con_datos_distintos_va_a_cuarentena(self):
        v, c, _ = puerta([{"id_cita": "1"}, {"id_cita": "1", "precio": "160"}])
        self.assertEqual(len(v), 0)
        self.assertEqual(len(c), 2)

    def test_no_show_sin_cobro_es_valido(self):
        v, c, _ = puerta([{"id_cita": "1", "estado": "no_show", "precio": "0", "metodo_pago": ""}])
        self.assertEqual((len(v), len(c)), (1, 0))


class Oro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        df = generar_ejemplo.generar("2025-01-01", "2025-06-30", 3)
        b = df.assign(archivo_bronce="x.csv", fila_bronce=np.arange(len(df)) + 2, sha256_bronce=SHA,
                      fecha_ingesta="2026-12-01")
        norm, _ = pipeline.normalizar(b.astype({c: str for c in config.COLUMNAS_PLANTILLA}))
        v, _, _ = calidad.aplicar_puerta(norm, escribir=False, hoy=pd.Timestamp("2026-12-06"))
        cls.p = pipeline.a_plata(v)
        cls.d = pipeline.oro_diario(cls.p)

    def test_ingresos_diarios_cuadran_con_plata(self):
        at = self.p[self.p["estado"] == "atendida"]
        self.assertAlmostEqual(self.d["ingresos"].sum(), at["precio"].sum())

    def test_ocupacion_nunca_pasa_de_100(self):
        dh = pipeline.oro_dia_hora(self.p, self.d)
        self.assertLessEqual(dh["ocupacion_pct"].max(), 100 + 1e-6)
        self.assertTrue((self.d.loc[self.d["minutos_disponibles"] > 0, "ocupacion_pct"] <= 100).all())

    def test_mensual_cierra_lunes_y_marca_meses_completos(self):
        m = pipeline.oro_mensual(self.p, self.d, pd.Series(dtype=float))
        self.assertTrue(m["mes_completo"].all())
        self.assertEqual(int(m["citas_atendidas"].sum()), int((self.p["estado"] == "atendida").sum()))


class Lectura(unittest.TestCase):
    def test_reconoce_columnas_del_negocio_y_llena_las_opcionales(self):
        d = pd.DataFrame({"Folio": ["7"], "Fecha": ["2026-11-03 00:00:00"], "Hora": ["11:00:00"],
                          "Concepto": ["corte caballero"], "Total": ["150"], "Barbero": ["Estilista A"],
                          "Teléfono": ["3121234567"]})
        out, mapeo = lectura.mapear_columnas(d)
        self.assertEqual(list(out.columns), config.COLUMNAS_PLANTILLA)
        self.assertEqual(mapeo["Total"], "precio")
        self.assertEqual(out.loc[0, "estado"], "atendida")
        self.assertEqual(out.loc[0, "canal"], config.NO_REGISTRADO)
        self.assertNotIn("3121234567", out.to_string())        # columnas no reconocidas (teléfono) se descartan

    def test_falta_columna_obligatoria_explica_cual(self):
        with self.assertRaisesRegex(ValueError, "precio"):
            lectura.mapear_columnas(pd.DataFrame({"Fecha": ["2026-11-03"], "Hora": ["11:00"], "Servicio": ["Barba"]}))

    def test_nombres_de_clientes_se_vuelven_codigo(self):
        s, n = lectura.seudonimizar(pd.Series(["C-0001", "María López", "", "María López"]))
        self.assertEqual(n, 2)
        self.assertEqual(s[0], "C-0001")
        self.assertTrue(s[1].startswith("C-") and "María" not in s[1])
        self.assertEqual(s[1], s[3])

    def test_excel_con_formato_propio_pasa_la_puerta(self):
        d = pd.DataFrame({"Fecha": [pd.Timestamp("2026-11-03")], "Hora": ["11:00"], "Servicio": ["Tinte"],
                          "Importe": [650], "Forma de pago": ["Tarjeta"]})
        with tempfile.TemporaryDirectory() as t:
            ruta = Path(t) / "ventas.xlsx"
            d.to_excel(ruta, index=False)
            crudo = lectura._leer_crudo(ruta)[0].drop(columns="_hoja")
        out, _ = lectura.mapear_columnas(crudo)
        b = out.assign(id_cita="x#2", archivo_bronce="ventas.xlsx", fila_bronce=2, sha256_bronce=SHA,
                       fecha_ingesta="2026-12-01")
        norm, _ = pipeline.normalizar(b)
        v, c, _ = calidad.aplicar_puerta(norm, escribir=False, hoy=pd.Timestamp("2026-12-06"))
        self.assertEqual((len(v), len(c)), (1, 0), c.get("motivo"))
        self.assertEqual(v.loc[0, "fecha"], pd.Timestamp("2026-11-03"))


class TextosParaLaDuena(unittest.TestCase):
    """El tablero explica cada resultado sin términos técnicos."""

    @classmethod
    def setUpClass(cls):
        import sys
        sys.path.insert(0, str(config.PAQUETE / "tablero"))
        import textos
        cls.tx = textos

    def test_frases_sencillas(self):
        tx = self.tx
        self.assertEqual(tx.de_cada(6.4), "6 de cada 100")
        self.assertEqual(tx.de_cada(70, 10), "7 de cada 10")
        self.assertIn("no es casualidad", tx.confiable(0.001))
        self.assertIn("podría ser casualidad", tx.confiable(0.3))
        self.assertEqual(tx.mes_largo("2026-12-01"), "diciembre de 2026")

    def test_pronostico_sin_jerga(self):
        pr = [{"mes": "2026-12-01", "pronostico": 184930.0, "minimo_80": 165750.0, "maximo_80": 204489.0,
               "cambio_anual_pct": 7.2},
              {"mes": "2027-01-01", "pronostico": 139845.0, "minimo_80": 125201.0, "maximo_80": 149725.0,
               "cambio_anual_pct": 10.3}]
        v = {"modelo_elegido": "Holt-Winters", "mape_por_modelo": {"Holt-Winters": 6.66}}
        t = self.tx.pronostico(pr, v, "ingresos")
        todo = " ".join(t.values())
        for jerga in ("MAPE", "Holt", "80 %", "intervalo", "valor p"):
            self.assertNotIn(jerga, todo)
        self.assertIn("diciembre de 2026", t["lectura"])
        self.assertIn("enero de 2027", t["accion"])

    def test_recomendaciones_dicen_por_que_y_que_hacer(self):
        import json
        ruta = config.REPORTES / "analisis.json"
        if not ruta.exists():
            self.skipTest("sin análisis generado")
        recs = json.loads(ruta.read_text(encoding="utf-8"))["recomendaciones"]
        if recs and isinstance(recs[0], str):
            self.skipTest("análisis generado con la versión anterior")
        for r in recs:
            self.assertTrue(r["titulo"] and r["por_que"] and r["que_hacer"])


class Analisis(unittest.TestCase):
    def test_ingenuo_estacional(self):
        y = np.arange(1, 25, dtype=float)
        self.assertEqual(list(analisis.ingenuo_estacional(y, 3)), [13, 14, 15])

    def test_personal_recomendado_respeta_sillas(self):
        dh = pd.DataFrame({"dia_semana": [5], "dia": ["Sábado"], "hora": [12], "sillas_ocupadas_prom": [3.0],
                           "ocupacion_pct": [100.0]})
        r = analisis.personal_recomendado(dh, 1.5)
        self.assertEqual(int(r["personal_recomendado"].iloc[0]), config.NEGOCIO["sillas"])


class Competencia(unittest.TestCase):
    def test_distancia_haversine(self):
        d = competencia.distancia_m(19.0, -103.7, 19.009, -103.7)
        self.assertAlmostEqual(float(d), 1000, delta=10)

    def test_validacion_denue(self):
        e = pd.DataFrame({"CLEE": ["a", "b", "a", "c"], "CLASE_ACTIVIDAD_ID": ["812110", "461110", "812110", "812110"],
                          "lat": [19.25, 19.25, 19.25, 25.0], "lon": [-103.7] * 4})
        ok, fuera = competencia.validar(e)
        self.assertEqual(list(ok["CLEE"]), ["a"])
        self.assertEqual(len(fuera), 3)


if __name__ == "__main__":
    unittest.main()
