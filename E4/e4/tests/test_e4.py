import unittest

import numpy as np
import pandas as pd

from src import analisis as a


def _serie(n=96):
    f = pd.date_range("2015-01-01", periods=n, freq="MS")
    est = 1 + 0.2 * (f.month == 12)
    return pd.Series(100 * 1.003 ** np.arange(n) * est, index=f)


class PruebasE4(unittest.TestCase):
    def test_ingenuo_estacional_repite_el_anio_anterior(self):
        y = np.arange(1, 25, dtype=float)
        assert list(a.ingenuo_estacional(y, 6)) == [13, 14, 15, 16, 17, 18]


    def test_backtest_no_usa_datos_futuros(self):
        s = _serie()
        bt = a.backtest(s, desde="2020-01-01")
        assert (pd.to_datetime(bt["fecha"]) > pd.to_datetime(bt["origen"])).all()
        assert set(bt["horizonte"]) == set(range(1, a.HORIZONTE + 1))


    def test_modelos_capturan_estacionalidad_sin_ruido(self):
        s = _serie()
        r = a.resumen_backtest(a.backtest(s, desde="2020-01-01"))
        assert r.loc["Ingenuo estacional con deriva", "MAPE"] < 0.5
        assert r.loc["Holt-Winters multiplicativo", "MAPE"] < 2


    def test_pronostico_final_ordenado_y_con_intervalo(self):
        s = _serie()
        bt = a.backtest(s, desde="2020-01-01")
        p = a.pronostico_final(s, bt, "Ingenuo estacional con deriva")
        assert len(p) == a.HORIZONTE
        assert (p["limite_inferior_80"] <= p["pronostico"] + 1e-9).all()
        assert (p["pronostico"] <= p["limite_superior_80"] + 1e-9).all()


    def test_factores_estacionales_promedian_100(self):
        f = a.factores_estacionales(_serie(120))
        assert abs(f.mean() - 100) < 1e-6
        assert f.idxmax() == 12


if __name__ == '__main__':
    unittest.main()
