"""python -m pipeline  →  bronce → puerta de calidad → plata → oro."""
import json
import logging

from .flujo import correr

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
print(json.dumps(correr(), ensure_ascii=False, indent=2, default=str))
