# Calidad

| Archivo | Qué es | Quién lo llena |
|---|---|---|
| `defectos-<nombre>.csv` | Registro de defectos PSP (10 tipos: documentación, sintaxis, construcción, asignación, interfaz, verificación, datos, función, sistema, entorno) | Cada integrante, el mismo día que encuentra el defecto |
| `tiempo-<nombre>.csv` | Registro de tiempo PSP (fase: planeación, diseño, código, revisión, pruebas, documentación) | Cada integrante, al terminar cada bloque de trabajo |
| `bitacora_captura.csv` | Una fila por ejecución de cada extractor: inicio, fin, estado (éxito/falla), registros, error | Automático (GitHub Actions) |

Renombra `*-companero.csv` con el nombre de tu compañero(a). Los registros del observatorio anterior
(comercio al por menor, E0–E3) siguen en la rama `comercio` y sirven para la retrospectiva PSP.
