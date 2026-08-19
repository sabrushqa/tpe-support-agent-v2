"""
Point d'entrée unique du pipeline : normalisation → guardrail → graphe.

C'est la fonction que le router FastAPI appelle. Elle matérialise l'ordre
non négociable :
  1. normalisation (déterministe)
  2. guardrail (déterministe, bypass total du LLM si code critique)
  3. graphe LangGraph (sinon)
"""
from __future__ import annotations

import re

from agent.graph.build import compiled_graph
from agent.guardrail.critical_codes import get_critical_response, is_critical
from agent.guardrail.normalizer import (
    is_bare_greeting,
    is_offtopic,
    is_payment_domain_message,
    is_resolution_confirmation,
    is_short_support_reply,
    is_unusable_short_message,
    normalize,
)
from agent.services import session_service
from agent.tools.audio_tool import transcribe_audio
from agent.tools.merchant_profile_tool import fetch_merchant_profile
from agent.tools.rephrase_tool import rephrase_for_display
from agent.tools.topic_relevance_tool import is_relevant_to_tpe_support
from agent.tools.vision_tool import analyze_photo


def _last_message_was_clarifying_question(history: list[dict]) -> bool:
    """True si le dernier tour de CETTE conversation est une question posée
    par le bot lui-même — le message courant est alors presque certainement
    une réponse à cette question, pas une nouvelle initiative du commerçant.
    Observé en réel : "problème d'alimentation", envoyé juste après que le
    bot ait demandé "avez-vous des problèmes d'alimentation ou de
    connexion ?", a été bloqué à tort par le filtre hors-sujet — score
    sémantique trop bas (message court, zone de chevauchement documentée
    dans topic_relevance_tool.py) et le LLM de classification dédié a
    répondu NO malgré l'historique fourni en contexte (même limite de
    fiabilité que partout ailleurs avec ce modèle local). Une réponse à une
    question que LE BOT A LUI-MÊME posée dans le cadre du support ne peut,
    par construction, pas être hors-sujet — inutile de risquer un appel LLM
    supplémentaire pour la reclassifier. Le filtre mots-clés (is_offtopic)
    reste actif malgré cette exemption : un vrai pivot hors-sujet mi-
    conversation (ex. "boulangerie pour des bon macaron") reste intercepté,
    d'abord ici s'il matche un marqueur connu, sinon par le filet final de
    nodes.py::decide_and_respond_node.

    Détection par "?" n'importe où dans le texte (pas seulement en fin de
    chaîne) : qwen2.5 formule souvent sa question puis l'étoffe d'exemples
    qui se terminent par un point, ex. "Pourriez-vous préciser... ? Par
    exemple, avez-vous des problèmes avec X, Y ou Z." — un simple
    .endswith("?") ratait ce cas très fréquent et laissait le bug se
    reproduire de façon non déterministe selon la formulation exacte
    générée à ce tour précis."""
    if not history:
        return False
    last = history[-1]
    return last.get("role") == "assistant" and "?" in last.get("text", "")


_IMAGE_REJECT_MESSAGES = {
    "fr": "📸 Cette image ne semble pas montrer un terminal de paiement (TPE). Merci d'envoyer une photo de l'écran de votre TPE uniquement.",
    "darija": "📸 هاد الصورة ما كتبانش شاشة TPE. بعت لي صورة ديال شاشة التيبي فقط.",
    "franco": "📸 had ssora mashi TPE. ba3t liya sora d chach'a d TPE ghir.",
    "ar": "📸 هذه الصورة لا تُظهر جهاز دفع. أرسل صورة لشاشة جهاز TPE فقط.",
    "en": "📸 This image doesn't appear to show a payment terminal. Please send a photo of your TPE screen only.",
}

_IMAGE_UNAVAILABLE_MESSAGES = {
    "fr": "📸 L'analyse d'image est momentanément indisponible. Réessayez dans quelques instants ou décrivez le message affiché sur votre appareil.",
    "darija": "📸 تحليل الصورة ما خدامش دابا. عاود جرب من بعد ولا كتب ليا الرسالة اللي باينة فالجهاز.",
    "franco": "📸 analyse dyal ssora ma khdamach daba. 3awd jareb mn b3d wla kteb message li bayn f jihaz.",
    "ar": "📸 تحليل الصورة غير متاح حاليًا. حاول لاحقًا أو اكتب الرسالة الظاهرة على الجهاز.",
    "en": "📸 Image analysis is temporarily unavailable. Try again shortly or type the message shown on your device.",
}

# Un commerçant affilié E_COMMERCE pur (jamais TPE/SoftPOS/QR — voir
# ChatbotMerchantProfileResponse côté Spring) n'a par définition aucun TPE :
# tout le pipeline (classify_intent, RAG, decide_and_respond) suppose au
# contraire TOUJOURS un problème de terminal physique (voir
# classify_intent_tool.py — intents connectivity/transaction/hardware/software,
# rien d'autre). Sans ce garde-fou, un message "j'ai un problème TPE" envoyé
# par ce profil serait traité comme un vrai cas TPE et pourrait même
# déclencher un ticket TPE pour un appareil que le commerçant ne possède pas.
_TPE_MISMATCH_MESSAGES = {
    "fr": "Votre compte est configuré uniquement pour l'e-commerce, sans terminal de paiement (TPE) physique. Si votre problème concerne votre intégration de paiement en ligne, décrivez-le à votre conseiller commercial. Si vous pensez avoir un TPE, contactez le support pour vérifier votre configuration.",
    "darija": "الحساب ديالك مفعّل غير للبيع أونلاين (e-commerce)، ما عندكش TPE فيزيك. إلا كان المشكل ديالك فالدفع أونلاين، تواصل مع المستشار التجاري ديالك. إلا كتظن عندك TPE، تواصل مع الدعم باش نتأكدو من الإعداد.",
    "franco": "compte dyalek m3amer ghir l e-commerce, ma3ndkch TPE physique. ila l mochkil dyalek f paiement online, kalem l conseiller dyalek. ila katdenn 3ndek TPE, kalem support bach ntchekiw configuration.",
    "ar": "حسابك مُفعّل للتجارة الإلكترونية فقط، دون جهاز دفع (TPE) فعلي. إذا كانت مشكلتك تتعلق بالدفع عبر الإنترنت، تواصل مع مستشارك التجاري. إذا كنت تعتقد أن لديك TPE، تواصل مع الدعم للتحقق من إعداداتك.",
    "en": "Your account is configured for e-commerce only, with no physical payment terminal (TPE). If your issue is about your online payment integration, please describe it to your account manager. If you believe you do have a TPE, contact support to check your configuration.",
}

# Symétrique du cas précédent : un commerçant affilié TPE / SoftPOS / QR_CODE
# pur (supportsEcommerce=false) n'a pas d'intégration e-commerce — mais
# contrairement au cas TPE, TOUT message n'est pas forcément hors-sujet ici
# (le pipeline reste utilisable pour un vrai problème de terminal). On ne
# bloque donc que si le message mentionne explicitement l'e-commerce/le
# paiement en ligne : un mot-clé grossier mais deterministe, cohérent avec le
# reste du guardrail (jamais de LLM pour cette décision).
_ECOMMERCE_KEYWORDS_RE = re.compile(
    r"e[\s-]?commerce|ecommerce|site marchand|site web|boutique en ligne|"
    r"paiement en ligne|vente en ligne|magasin en ligne|online store|"
    r"online payment|online shop|website payment|virement en ligne|"
    r"تجارة إلكترونية|بيع أونلاين|دفع أونلاين|site online",
    re.IGNORECASE,
)

# Observé en réel : "je veux une affiliation TPE et e-commerce" — une
# demande LÉGITIME d'AJOUTER le canal manquant, exactement le cas que
# documentent affiliation_tpe/affiliation_ecommerce/affiliation_combined
# dans le KB (needs_ticket=True — le chatbot doit transmettre la demande) —
# était intercepté par les gardes-fous mismatch TPE/e-commerce ci-dessus et
# renvoyé vers "contactez votre conseiller commercial" AVANT même d'atteindre
# le graphe, alors que ces deux gardes-fous existent pour bloquer la
# CONFUSION (un commerçant e-commerce pur qui parle d'un TPE qu'il n'a pas),
# pas une demande explicite d'affiliation — le mismatch EST la raison même
# de la demande, pas une erreur à corriger. is_payment_domain_message liste
# déjà "affiliation" comme signal de pertinence pour le garde-fou hors-sujet
# plus haut ; ce filtre lui est symétrique pour les deux gardes-fous mismatch.
_AFFILIATION_RE = re.compile(r"affiliat", re.IGNORECASE)

_ECOMMERCE_MISMATCH_MESSAGES = {
    "fr": "Votre compte est configuré pour un terminal de paiement (TPE) physique, sans intégration e-commerce. Si votre problème concerne un TPE, décrivez-le-moi directement. Pour une intégration e-commerce, contactez votre conseiller commercial.",
    "darija": "الحساب ديالك مفعّل لTPE فيزيك، ماعندكش e-commerce. إلا كان المشكل ديالك فTPE، وصف ليا مباشرة. إلا بغيتي e-commerce، تواصل مع المستشار التجاري ديالك.",
    "franco": "compte dyalek m3amer l TPE physique, ma3ndkch e-commerce. ila l mochkil dyalek f TPE, wsef liya direct. ila bghiti e-commerce, kalem l conseiller dyalek.",
    "ar": "حسابك مُفعّل لجهاز دفع (TPE) فعلي، دون تكامل تجارة إلكترونية. إذا كانت مشكلتك تتعلق بـ TPE، صفها لي مباشرة. للتكامل مع التجارة الإلكترونية، تواصل مع مستشارك التجاري.",
    "en": "Your account is configured for a physical payment terminal (TPE), with no e-commerce integration. If your issue is about a TPE, describe it to me directly. For an e-commerce integration, contact your account manager.",
}

# Observé en réel : "c'est quoi le prix d'un iPhone 15" a fini par créer un
# VRAI ticket back-office (le LLM l'a traité comme une "demande directe"
# légitime). Détection déterministe en amont — voir
# normalizer.py::is_offtopic pour le pourquoi (un ajustement du prompt
# système s'est avéré trop fragile pour qwen2.5).
_OFFTOPIC_MESSAGES = {
    "fr": "Je peux uniquement vous aider sur les solutions d'encaissement LanaCash : TPE, SoftPOS, QR Code, e-commerce et affiliation. Reformulez votre demande dans ce périmètre.",
    "darija": "نقدر نعاونك غير فحلول الأداء ديال LanaCash: TPE، SoftPOS، QR، e-commerce و affiliation. عاود صيغ الطلب ديالك فهاد المجال.",
    "franco": "n9der n3awnek ghir f solutions paiement LanaCash: TPE, SoftPOS, QR, e-commerce w affiliation. 3awd siyeg talab dyalek f had domaine.",
    "ar": "يمكنني مساعدتك فقط في حلول دفع LanaCash: أجهزة TPE وSoftPOS وQR والتجارة الإلكترونية والانضمام إلى هذه الخدمات. أعد صياغة طلبك ضمن هذا النطاق.",
    "en": "I can only help with LanaCash payment solutions: TPE, SoftPOS, QR Code, e-commerce and affiliation. Please rephrase your request within this scope.",
}

_CLARIFY_INPUT_MESSAGES = {
    "fr": "Je n'ai pas compris votre message. Décrivez votre demande d'encaissement LanaCash : TPE, SoftPOS, QR Code, e-commerce ou affiliation.",
    "darija": "ما فهمتش الرسالة ديالك. وصف ليا الطلب ديالك على الأداء LanaCash: TPE، SoftPOS، QR، e-commerce ولا affiliation.",
    "franco": "ma fhemtch message dyalek. wsef talab dyalek 3la paiement LanaCash: TPE, SoftPOS, QR, e-commerce wla affiliation.",
    "ar": "لم أفهم رسالتك. صف طلبك المتعلق بخدمات دفع LanaCash: جهاز TPE أو SoftPOS أو QR أو التجارة الإلكترونية أو الانضمام للخدمة.",
    "en": "I couldn't understand your message. Describe your LanaCash payment request: TPE, SoftPOS, QR, e-commerce or affiliation.",
}


def _effective_channel_support(merchant_profile: dict | None, active_profile: str | None) -> tuple[bool | None, bool | None]:
    """(supportsTpe, supportsEcommerce) à utiliser pour les gardes-fous
    mismatch, en tenant compte de l'espace actif du portail pour un
    commerçant à affiliation combinée.

    ChatbotMerchantProfileResponse (côté Spring) dérive supportsTpe/
    supportsEcommerce du SEUL typeAffiliation du dossier : pour
    ENCAISSEMENT_ET_ECOMMERCE, les deux valent toujours True — Spring ne
    connaît pas l'espace (ENCAISSEMENT / E_COMMERCE) actuellement affiché
    dans le portail (CommercantDashboard.tsx::profileSwitcher), c'est un
    état purement front. Résultat sans ce correctif : le chatbot répond
    /diagnostique du TPE même quand le commerçant consulte son espace
    e-commerce, et inversement — exactement le bug remonté en réel.

    Pour tout profil à type unique (E_COMMERCE pur, TPE pur, etc.),
    active_profile n'a aucun effet : on renvoie les valeurs de Spring
    telles quelles."""
    if merchant_profile is None:
        return None, None
    supports_tpe = merchant_profile.get("supportsTpe")
    supports_ecommerce = merchant_profile.get("supportsEcommerce")
    if merchant_profile.get("typeAffiliation") != "ENCAISSEMENT_ET_ECOMMERCE":
        return supports_tpe, supports_ecommerce
    if active_profile == "E_COMMERCE":
        return False, True
    if active_profile == "ENCAISSEMENT":
        return True, False
    return supports_tpe, supports_ecommerce


def _build_device_context(collected_info: dict) -> str | None:
    """Résume en une phrase le TPE que le commerçant a explicitement choisi
    dans le portail (picker côté front) avant de discuter — voir
    CommercantReclamationsPage.tsx. Injecté dans le prompt système
    (decide_and_respond_node) pour que le LLM n'ait plus besoin de deviner
    ou de redemander le modèle/l'emplacement du TPE (source d'hallucination
    observée en réel), et dans le commentaire du ticket créé (nodes.py::
    create_ticket_node) pour que le back-office sache immédiatement de quel
    TPE, PDV et commerçant il s'agit sans devoir recouper l'information."""
    tpe_ref = collected_info.get("tpe_reference")
    if not tpe_ref:
        return None

    parts = [f"TPE {tpe_ref}"]
    if collected_info.get("tpe_model"):
        parts.append(f"({collected_info['tpe_model']})")
    if collected_info.get("pdv_nom"):
        pdv_part = f"situé au point de vente {collected_info['pdv_nom']}"
        if collected_info.get("pdv_ville"):
            pdv_part += f", {collected_info['pdv_ville']}"
        parts.append(pdv_part)
    if collected_info.get("merchant_name"):
        merchant_part = f"— commerçant : {collected_info['merchant_name']}"
        if collected_info.get("commercant_ville"):
            merchant_part += f" ({collected_info['commercant_ville']})"
        parts.append(merchant_part)

    return " ".join(parts)


def process_message(
    session_id: str,
    merchant_id: str | None,
    text: str,
    active_profile: str | None = None,
) -> dict:
    session = session_service.get_or_create_session(session_id, merchant_id)
    if active_profile:
        session["active_profile"] = active_profile
    if session.get("closed"):
        return {
            "response": "Cette session est terminée. Démarrez une nouvelle demande pour continuer.",
            "critical": False,
            "ticket": None,
            "session_closed": True,
        }
    pending_ocr_codes = session.get("pending_ocr_codes") or []
    if pending_ocr_codes:
        typed_code = text.strip().rstrip(".!").strip()
        lowered_code = typed_code.casefold()
        for label in ("code", "erreur", "error"):
            if lowered_code.startswith(label):
                typed_code = typed_code[len(label):].lstrip(" \t:#-")
                break
        if not (2 <= len(typed_code) <= 4 and typed_code.isascii() and typed_code.isdigit()):
            expected = ", ".join(pending_ocr_codes)
            response = (
                f"Pour éviter une mauvaise lecture, saisissez exactement le code affiché "
                f"sur le TPE (l'OCR propose : {expected}). Une réponse comme « oui » ne suffit pas."
            )
            session = session_service.append_turn(
                session, text, response, resolved=False, context_eligible=False
            )
            session_service.save_session(session_id, session)
            return {
                "response": response,
                "critical": False,
                "ticket": None,
                "requires_confirmation": True,
                "screen_code_candidates": pending_ocr_codes,
                "session_closed": False,
            }
        confirmed_code = typed_code
        session["pending_ocr_codes"] = []
        session_service.save_session(session_id, session)
        text = f"code {confirmed_code} confirmé par le commerçant"

    norm = normalize(text)

    # La langue se fixe au 1er message EXPLOITABLE et reste "sticky" ensuite —
    # évite qu'un mot ambigu au tour 3 fasse changer de langue en cours de
    # diagnostic. MAIS une salutation vide ("salam", "hi"...) ne doit PAS
    # figer la langue : detect_language n'a aucun signal a s'y mettre sous la
    # dent et retombe sur "fr" par defaut — sans ce garde-fou, un commerçant
    # qui dit juste "salam" puis enchaine clairement en darija reste coince
    # en francais pour toute la conversation (observe en reel).
    if session.get("language"):
        language = session["language"]
    elif is_bare_greeting(text):
        language = norm["language"]  # utilise pour CE tour, sans le figer
    else:
        language = norm["language"]
        session["language"] = language

    if is_critical(norm["error_code"]):
        response = get_critical_response(norm["error_code"], language)
        session = session_service.append_turn(session, text, response, resolved=True)
        session_service.save_session(session_id, session)
        return {"response": response, "critical": True, "ticket": None}

    safe_history = session_service.diagnostic_history(session)

    if is_unusable_short_message(text):
        response = _CLARIFY_INPUT_MESSAGES.get(language, _CLARIFY_INPUT_MESSAGES["fr"])
        session = session_service.append_turn(
            session, text, response, resolved=True, context_eligible=False
        )
        session_service.save_session(session_id, session)
        return {"response": response, "critical": False, "ticket": None}

    # Charger le profil avant le filtre sémantique : cette donnée est mise en
    # cache une seule fois et rend le comportement déterministe même lorsque
    # Qdrant est momentanément indisponible.
    effective_merchant_id = session.get("merchant_id") or merchant_id
    if effective_merchant_id and session.get("merchant_profile") is None:
        profile = fetch_merchant_profile(effective_merchant_id)
        if profile is not None:
            session["merchant_profile"] = profile

    # Deux couches : mots-clés connus (instantané, is_offtopic) en premier —
    # court-circuite l'appel Qdrant/LLM ci-dessous pour les cas déjà vus.
    # Pour tout le reste, détection générale par similarité sémantique +
    # confirmation LLM dédiée (voir topic_relevance_tool.py) — couvre les
    # sujets hors-sujet non encore listés (ex. "robe", trouvé en réel), sans
    # dépendre d'une liste de mots-clés qui ne peut jamais être exhaustive.
    # Exemption : une salutation vide ("bonjour", "salam") ou une confirmation
    # de résolution ("oui merci") score bas en similarité sémantique (trop
    # court/générique pour matcher un document KB) et n'a AUCUNE raison
    # d'être bloquée — ce sont deux catégories déjà détectées ailleurs de
    # façon déterministe et fiable, pas la peine de risquer un appel LLM
    # (lent, non déterministe) pour les reclassifier.
    if (
        not is_bare_greeting(text)
        and not is_resolution_confirmation(text)
        and not is_payment_domain_message(text)
        and not is_short_support_reply(text)
        and (
            is_offtopic(text)
            or (
                not session.get("diagnosed_intent")
                and not _last_message_was_clarifying_question(safe_history)
                and not is_relevant_to_tpe_support(text, safe_history)
            )
        )
    ):
        response = _OFFTOPIC_MESSAGES.get(language, _OFFTOPIC_MESSAGES["fr"])
        session = session_service.append_turn(
            session, text, response, resolved=True, context_eligible=False
        )
        session["closed"] = True
        session["closed_reason"] = "offtopic"
        session_service.save_session(session_id, session)
        return {
            "response": response,
            "critical": False,
            "ticket": None,
            "session_closed": True,
        }

    # Savoir AVEC QUI on parle avant de traiter le message : recupere une
    # seule fois par session (mis en cache), retente tant que non obtenu
    # (Spring down au 1er tour, merchant_id pas encore connu, etc.) sans
    # jamais bloquer le flux si l'appel echoue.
    merchant_profile = session.get("merchant_profile")
    supports_tpe, supports_ecommerce = _effective_channel_support(
        merchant_profile, session.get("active_profile")
    )
    if (
        supports_tpe is False
        and not _AFFILIATION_RE.search(text)
    ):
        response = _TPE_MISMATCH_MESSAGES.get(language, _TPE_MISMATCH_MESSAGES["fr"])
        session = session_service.append_turn(session, text, response, resolved=True)
        session_service.save_session(session_id, session)
        return {"response": response, "critical": False, "ticket": None}

    if (
        supports_ecommerce is False
        and _ECOMMERCE_KEYWORDS_RE.search(text)
        and not _AFFILIATION_RE.search(text)
    ):
        response = _ECOMMERCE_MISMATCH_MESSAGES.get(language, _ECOMMERCE_MISMATCH_MESSAGES["fr"])
        session = session_service.append_turn(session, text, response, resolved=True)
        session_service.save_session(session_id, session)
        return {"response": response, "critical": False, "ticket": None}

    state = {
        "session_id": session_id,
        "merchant_id": session.get("merchant_id") or merchant_id,
        "raw_text": text,
        "language": language,
        "error_code": norm["error_code"],
        "turns_without_resolution": session.get("turns_without_resolution", 0),
        "history": safe_history,
        "device_context": _build_device_context(session.get("collected_info", {})),
        "tpe_reference": session.get("collected_info", {}).get("tpe_reference"),
        # "Sticky" comme la langue : le tour qui declenche l'escalade est
        # souvent une phrase de suivi generique ("rien ne marche") que
        # classify_intent_node classe a raison "unknown" — sans ce seed, le
        # ticket herite de cet "unknown" au lieu du vrai symptome diagnostique
        # plus tot dans la conversation. classify_intent_node ne l'ecrase que
        # si CE tour redonne un intent exploitable (voir nodes.py).
        "intent": session.get("diagnosed_intent"),
    }

    result = compiled_graph.invoke(state)

    # Un ticket créé = l'escalade a eu lieu, la boucle de diagnostic se
    # conclut (compteur remis à zéro). Tant qu'aucun ticket n'est créé, le
    # problème reste ouvert : le compteur doit progresser, sinon le seuil
    # MAX_TURNS_BEFORE_ESCALATION (nodes.py) n'est jamais atteint et l'agent
    # boucle indéfiniment sans jamais escalader.
    escalated = bool(result.get("ticket"))
    session = session_service.append_turn(session, text, result["response"], resolved=escalated)
    if result.get("intent"):
        session["diagnosed_intent"] = result["intent"]
    if result.get("ticket"):
        session["ticket_id"] = result["ticket"].get("ticket_id")
    session_service.save_session(session_id, session)

    # Signale au front qu'il peut fermer la session et revenir à l'écran de
    # choix de TPE (CommercantReclamationsPage.tsx) : soit le commerçant a
    # explicitement confirmé que c'est réglé ("oui merci", "safi"...), soit
    # un ticket vient d'être créé (l'agent a fait tout ce qu'il pouvait,
    # place au back-office) — dans les deux cas la conversation est close,
    # pas la peine de la laisser ouverte indéfiniment sur un sujet clos.
    session_closed = escalated or is_resolution_confirmation(text)

    # Reformulation darija/franco : APRES create_ticket_node (deja execute
    # dans compiled_graph.invoke ci-dessus) et APRES l'ajout a l'historique
    # — le ticket et le contexte donne au LLM au tour suivant restent en
    # français (fiable, deja teste), seul le texte AFFICHE au commerçant
    # change. Voir rephrase_tool.py pour le detail du compromis.
    display_response = rephrase_for_display(result["response"], language)

    return {
        "response": display_response,
        "critical": False,
        "ticket": result.get("ticket"),
        "intent": result.get("intent"),
        "turns_without_resolution": session["turns_without_resolution"],
        "session_closed": session_closed,
    }


def process_audio_message(session_id: str, merchant_id: str | None, audio_path: str) -> dict:
    """Transcrit puis réutilise EXACTEMENT le même pipeline que le texte —
    le guardrail et le graphe ne savent pas d'où vient le texte."""
    transcription = transcribe_audio(audio_path)
    text = transcription["text"]
    if not text:
        session = session_service.get_or_create_session(session_id, merchant_id)
        language = session.get("language") or "fr"
        return {
            "response": {
                "fr": "Je n'ai pas pu comprendre l'audio, pouvez-vous réessayer ou écrire votre message ?",
                "ar": "لم أتمكن من فهم الرسالة الصوتية، يرجى المحاولة مرة أخرى أو الكتابة.",
                "darija": "ma fhmtch l message sawti, 3awd jareb wla kteb message.",
                "en": "I couldn't understand the audio, please try again or type your message.",
            }.get(language, "Je n'ai pas pu comprendre l'audio, pouvez-vous réessayer ?"),
            "critical": False,
            "ticket": None,
            "transcription": None,
        }
    result = process_message(session_id, merchant_id, text)
    result["transcription"] = text
    return result


def process_image_message(
    session_id: str,
    merchant_id: str | None,
    image_bytes: bytes,
    user_message: str | None = None,
) -> dict:
    """Analyse la photo ; si c'est bien un TPE, la description devient le
    texte injecté dans le pipeline standard (guardrail + graphe)."""
    session = session_service.get_or_create_session(session_id, merchant_id)
    language = session.get("language") or "fr"

    analysis = analyze_photo(image_bytes)
    if not analysis["is_tpe"]:
        unavailable = analysis.get("rejected_reason") == "analysis_unavailable"
        messages = _IMAGE_UNAVAILABLE_MESSAGES if unavailable else _IMAGE_REJECT_MESSAGES
        message = messages.get(language, messages["fr"])
        # Hors-sujet total (image qui ne montre pas un TPE, ex. une photo
        # d'animal envoyée par erreur ou en test) : même traitement que les
        # autres court-circuits du pipeline (mismatch profil commercant,
        # code critique) — on ferme la session côté front plutôt que de la
        # laisser ouverte sur un échange qui n'a rien à voir avec le support
        # TPE. Le commerçant relance une nouvelle session s'il a une vraie
        # photo à envoyer, au lieu d'enchaîner plusieurs tentatives dans la
        # même conversation. `resolved=True` réinitialise le compteur
        # d'escalade — ce rejet n'est pas un échec de diagnostic.
        session = session_service.append_turn(session, "[Photo envoyée]", message, resolved=True)
        if not unavailable:
            session["closed"] = True
            session["closed_reason"] = "non_tpe_image"
        session_service.save_session(session_id, session)
        return {
            "response": message,
            "critical": False,
            "ticket": None,
            "image_description": None,
            "session_closed": not unavailable,
        }

    description = analysis["description"] or "Photo du TPE reçue, mais analyse indisponible."
    state_labels = {
        "SCREEN_BLACK": "écran probablement noir ou éteint",
        "SCREEN_LIT": "écran probablement allumé",
        "PHYSICALLY_DAMAGED": "dommage physique probablement visible",
        "STATE_UNKNOWN": "état de l'écran indéterminé",
    }
    state_label = state_labels.get(analysis.get("screen_state"), "état de l'écran indéterminé")
    candidates = analysis.get("screen_code_candidates") or []
    if candidates:
        candidate_text = ", ".join(candidates)
        confirmation = (
            f"La photo semble montrer un TPE avec {state_label}. L'OCR lit peut-être le code "
            f"{candidate_text}. Pouvez-vous confirmer ce code en le saisissant ? Aucune procédure "
            "critique ne sera lancée avant votre confirmation."
        )
        session["pending_ocr_codes"] = candidates
        session = session_service.append_turn(session, "[Photo TPE]", confirmation, resolved=False)
        session_service.save_session(session_id, session)
        return {
            "response": confirmation,
            "critical": False,
            "ticket": None,
            "image_description": description,
            "screen_state": analysis.get("screen_state"),
            "screen_code_candidates": candidates,
            "requires_confirmation": True,
            "session_closed": False,
        }

    description = f"{description} Résultat indicatif : {state_label}. Aucun code lisible confirmé."
    attached_text = (user_message or "").strip()
    combined_text = f"[Photo TPE] {description}"
    if attached_text and attached_text.casefold() not in {"photo", "image", "tpe"}:
        combined_text += f" Message du commerçant : {attached_text}"
    result = process_message(session_id, merchant_id, combined_text)
    result["image_description"] = description
    result["screen_state"] = analysis.get("screen_state")
    result["screen_code_candidates"] = []
    result["requires_confirmation"] = False
    return result
