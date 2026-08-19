"""
Audit logging (Item 3) — repris de
../tpe-support-agent/app/core/security.py::audit (V-13), absent en v2
jusqu'ici (seuls les logs uvicorn bruts existaient). Utile pour
investiguer un incident après coup : qui a fait quoi, quand, depuis où.

Volontairement un simple logger structuré (pas de dépendance externe) :
en prod, le format "[AUDIT] ..." est facile à filtrer/router vers un
puits de logs centralisé (ELK, CloudWatch, etc.) sans changer ce module.
"""
from __future__ import annotations

import logging

from fastapi import Request

audit_logger = logging.getLogger("audit")
_handler = logging.StreamHandler()
_handler.setFormatter(logging.Formatter("[AUDIT] %(asctime)s %(message)s", datefmt="%Y-%m-%dT%H:%M:%S"))
audit_logger.addHandler(_handler)
audit_logger.setLevel(logging.INFO)
audit_logger.propagate = False  # évite un double log via le root logger (uvicorn)


def audit(request: Request, event: str, **kwargs) -> None:
    ip = request.client.host if request.client else "unknown"
    fields = " ".join(f"{k}={v}" for k, v in kwargs.items())
    audit_logger.info(f"{event} | ip={ip} | {fields}")
