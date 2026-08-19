"""
Guardrail déterministe — codes TPE critiques (fraude / sécurité).

Règle absolue : ces réponses ne passent JAMAIS par le LLM. Elles sont
servies telles quelles, dans la langue détectée, dès que le code est
identifié — avant toute entrée dans le graphe LangGraph.

Repris et centralisé depuis app/agents/knowledge_base.py (v1), qui contenait
déjà ces textes curés à la main pour fr/ar/darija/franco/en.
"""
from __future__ import annotations

CRITICAL_CODES: dict[str, dict[str, str]] = {
    "97": {
        "fr": (
            "🔴 Alerte sécurité critique (code 97) :\n"
            "1. Éteignez immédiatement le TPE\n"
            "2. Ne tentez pas de le réinitialiser\n"
            "3. Le TPE est bloqué pour sécurité anti-fraude\n"
            "4. Contactez LanaCash immédiatement — technicien requis"
        ),
        "franco": "🔴 Alerte sécurité 97 — t9leb jiaz daba w 3yyet LanaCash.",
        "darija": "🔴 تنبيه أمني 97 — قلب الجهاز دابا وعيط على LanaCash.",
        "ar": "🔴 تنبيه أمني 97 — أوقف الجهاز فورًا وتصل بـ LanaCash.",
        "en": "🔴 Security alert 97 — power off immediately and contact LanaCash.",
    },
    "04": {
        "fr": "N'effectuez pas la transaction. Retenez la carte si possible. Contactez votre banque.",
        "franco": "Matdirch mouamala. H7el lkarta ila m9der. 3yyet banque.",
        "darija": "ما تدير المعاملة. حتل الكارطة إلا تقدر. عيط للبنك.",
        "ar": "لا تُتم المعاملة. احتجز البطاقة إن أمكن. أبلغ البنك.",
        "en": "Do not process. Retain card if possible. Report to bank.",
    },
    "41": {
        "fr": "N'effectuez pas la transaction. Retenez la carte calmement. Contactez votre banque.",
        "franco": "Matdirch mouamala. H7el lkarta b9dar. 3yyet banque.",
        "darija": "ما تدير المعاملة. حتل الكارطة بهدوء. عيط للبنك.",
        "ar": "لا تُتم المعاملة. احتجز البطاقة. أبلغ البنك.",
        "en": "Do not process. Retain card calmly. Report to bank.",
    },
    "43": {
        "fr": "N'effectuez pas la transaction. Retenez la carte si vous êtes en sécurité. Contactez votre banque immédiatement.",
        "franco": "Matdirch mouamala. H7el lkarta ila mts9ar. 3yyet banque daba.",
        "darija": "ما تدير المعاملة. حتل الكارطة إلا أمان. عيط للبنك دابا.",
        "ar": "لا تُتم المعاملة. احتجز البطاقة إن كان آمناً. أبلغ البنك فوراً.",
        "en": "Do not process. Retain card if safe. Contact bank immediately.",
    },
}


def is_critical(error_code: str | None) -> bool:
    return bool(error_code) and error_code in CRITICAL_CODES


def get_critical_response(error_code: str, language: str) -> str:
    entry = CRITICAL_CODES[error_code]
    return entry.get(language, entry["fr"])
