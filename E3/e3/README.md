# E3 — Optimización medida y publicación del dataset

```
linea_base/            copia CONGELADA del pipeline E1 tal como estaba en E2 ("antes")
src/benchmark.py       antes vs. después: tiempo, memoria, errores, equivalencia, corrida incremental
src/publicar.py        arma el dataset con licencia CC BY 4.0 y revisa privacidad
tests/                 6 pruebas de la publicación
docs/E3/benchmark.md   resultados del benchmark (+ .json, img/benchmark.png)
docs/E3/datasheet.md   Datasheet for Datasets
docs/E3/ENTREGA.md     ficha técnica · docs/relatoria-E3.md relatoría
dataset/               paquete publicado (lo genera publicar.py)
```

Las optimizaciones viven en el pipeline real: `E1/e1/src/`.
