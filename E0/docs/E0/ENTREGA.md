# Ficha de entrega técnica — E0

| Campo | Valor |
|---|---|
| Proyecto | Observatorio del Comercio al por Menor en Colima (OCMC) |
| Repositorio | https://github.com/XFNeons/observatorio-comercio-colima (carpeta `E0/`) |
| Tag | `e0` |
| Fecha de entrega | `[AAAA-MM-DD]` |
| Integrantes | Andrik Huemanc García Morales `[agregar resto del equipo]` |
| Colaboradores agregados | `[usuarios GitHub de los 3 profesores]` |

## 1. Checklist de entregables

| Entregable | Ubicación | Estado |
|---|---|---|
| Propuesta del observatorio (3–5 págs.) | `docs/E0/propuesta.md` | ☑ (falta la entrevista) |
| — Ficha del observatorio | `propuesta.md` §1 | ☑ |
| — Entrevista de campo (≥ 15 min, 5 preguntas) | `propuesta.md` §2 | ☐ pendiente de realizar |
| — Preguntas analíticas E1, E2, E3 | `propuesta.md` §3 | ☑ |
| — Plan de datos con ≥ 2 fuentes y análisis ético/legal | `propuesta.md` §4 | ☑ (robots.txt verificado en la corrida, ver §4.2) |
| Extractor ético automático | `src/extractor_bronce.py` | ☑ |
| Workflow de GitHub Actions | `.github/workflows/captura-bronce.yml` (raíz del repo) | ☑ |
| Serie histórica cruda ≥ 36 periodos | `data/bronze/` + `_manifiesto.csv` | ☑ 225 meses por serie de la EMEC y 142–144 de Banxico |
| Registros PSP por integrante | `calidad/tiempo-<nombre>.csv`, `calidad/defectos-<nombre>.csv` | ☑ (Andrik) |
| 3 objetivos de calidad medibles | `calidad/README.md` | ☑ |

## 2. Cómo ejecutar

```bash
pip install -r requirements.txt
export INEGI_TOKEN=...      # registro en https://www.inegi.org.mx/servicios/api_indicadores.html
export BANXICO_TOKEN=...   # https://www.banxico.org.mx/SieAPIRest/service/v1/token
python -m unittest discover -s tests -v
python src/extractor_bronce.py --dry-run   # valida configuración
python src/extractor_bronce.py             # captura real
```

En GitHub: *Settings → Secrets and variables → Actions* → crear `INEGI_TOKEN`, `BANXICO_TOKEN` y `DENUE_TOKEN`. Después, *Actions → Captura Bronce, pipeline Plata-Oro y capa geoespacial → Run workflow*.

## 3. Evidencia de la captura

| Serie | Fuente | Periodos mensuales | Primer periodo | Último periodo | Resultado |
|---|---|---|---|---|---|
| EMEC ingresos, Colima (`718506`, área 06) | INEGI BIE | 225 | 2008-01 | 2026-09 | nuevo |
| EMEC personal ocupado, Colima (`718482`, área 06) | INEGI BIE | 225 | 2008-01 | 2026-09 | nuevo |
| EMEC remuneración media, Colima (`718498`, área 06) | INEGI BIE | 225 | 2008-01 | 2026-09 | nuevo |
| EMEC ingresos, Jalisco (`718506`, área 14) | INEGI BIE | 225 | 2008-01 | 2026-09 | nuevo |
| EMEC ingresos, Michoacán (`718506`, área 16) | INEGI BIE | 225 | 2008-01 | 2026-09 | nuevo |
| EMEC ingresos, Nayarit (`718506`, área 18) | INEGI BIE | 225 | 2008-01 | 2026-09 | nuevo |
| TIIE 28 días (`SF43783`) | Banxico SIE | 144 | 2015-01 | 2026-12 | nuevo |
| Tipo de cambio FIX (`SF43718`) | Banxico SIE | 144 | 2015-01 | 2026-12 | nuevo |
| INPC general (`SP1`) | Banxico SIE | 142 | 2015-01 | 2026-10 | nuevo |

Todas las series superan los 36 periodos requeridos. Fuente: `E0/data/bronze/_manifiesto.csv`, corrida del 2 de diciembre de 2026.

Enlace a la corrida exitosa de Actions: https://github.com/XFNeons/observatorio-comercio-colima/actions/runs/46936911051

## 4. Decisiones técnicas

- **Solo APIs oficiales**: menor carga al servidor y cumplimiento de términos de uso; no se usa scraping de HTML.
- **Bronce inmutable**: se guarda el JSON exacto recibido, con marca de tiempo; nunca se sobrescribe.
- **Idempotencia** por hash SHA-256: si INEGI o Banxico no publicaron nada nuevo, no se crea archivo.
- **Configuración separada del código** (`config/fuentes.json`) para agregar series sin tocar Python.
- **Tokens como GitHub Secrets**, enmascarados en el manifiesto.

## 5. Ajustes hechos al poner en marcha la captura real

| Problema | Solución |
|---|---|
| La API de INEGI respondía "No se encontraron resultados" con la fuente `BIE` | La API v2 pide la fuente `BIE-BISE`; se cambió en `config/fuentes.json` |
| Las series estatales de la EMEC no tienen clave propia | En el BIE se usa la misma clave que la nacional y la entidad se elige con el área (06 Colima, 14 Jalisco, 16 Michoacán, 18 Nayarit) |
| La clave 628194 del INPC dejó de actualizarse en 2024-07 | El INPC se toma de Banxico SIE (`SP1`), que difunde el dato de INEGI |
| Token de Banxico inválido | Se generó uno nuevo; el extractor ahora limpia espacios y comillas y registra el mensaje de la API en cada error |

## 6. Pendientes

1. Realizar y documentar la entrevista de campo (`propuesta.md` §2).
2. Agregar integrantes del equipo y usuarios de los profesores.
