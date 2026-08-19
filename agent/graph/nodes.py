"""
Nœuds du graphe LangGraph.

Répartition volontaire :
- classify_intent / retrieve_kb : déterministes (modèles fine-tunés / RAG),
  pas de LLM — fiabilité maximale.
- decide_and_respond : seul nœud "agentic" — le LLM local (Ollama) décide,
  via tool-calling, s'il pose une question de plus ou crée un ticket.
"""
from __future__ import annotations

import logging
import re

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_ollama import ChatOllama

from agent.core.config import settings
from agent.graph.state import AgentState
from agent.guardrail.normalizer import (
    is_offtopic,
    is_payment_domain_message,
    is_resolution_confirmation,
)
from agent.tools.classify_intent_tool import classify_intent as _classify_intent
from agent.tools.rag_tool import search_kb, search_kb_priority
from agent.tools.ticket_tool import create_ticket as _create_ticket_call
from agent.tools.topic_relevance_tool import is_relevant_to_tpe_support

logger = logging.getLogger(__name__)

MAX_TURNS_BEFORE_ESCALATION = 3


def classify_intent_node(state: AgentState) -> dict:
    result = _classify_intent(state["raw_text"])
    update = {"confidence": result["confidence"], "entities": result["entities"]}
    # "unknown" (message de suivi generique type "rien ne marche", sans
    # symptome) n'ecrase PAS un intent deja diagnostique plus tot dans la
    # conversation : orchestrator.process_message injecte
    # session["diagnosed_intent"] dans le state initial (cle "intent"), ce
    # noeud ne le remplace que quand CE tour donne un signal exploitable —
    # sinon LangGraph garde la valeur deja presente dans le state (merge
    # partiel : une cle absente du dict retourne n'ecrase rien). Voir
    # tests/test_intent_stickiness.py.
    if result["intent"] != "unknown":
        update["intent"] = result["intent"]
    return update


def retrieve_kb_node(state: AgentState) -> dict:
    fix = search_kb(
        query=state["raw_text"],
        language=state["language"],
        error_code=state.get("error_code"),
        intent=state.get("intent"),
    )
    update: dict = {"kb_fix": fix}
    if fix:
        priority = search_kb_priority(
            query=state["raw_text"], error_code=state.get("error_code"), intent=state.get("intent")
        )
        update["kb_can_self_fix"] = priority["can_self_fix"]
        update["kb_needs_ticket"] = priority["needs_ticket"]
    return update


# ── Outils exposés au LLM pour le nœud agentic ──────────────────────────────

@tool
def escalate_to_ticket(summary: str) -> str:
    """Appeler cet outil UNIQUEMENT si le problème n'est toujours pas résolu
    après plusieurs échanges et qu'aucune procédure KB ne s'applique.
    `summary` doit résumer le problème et ce qui a déjà été tenté — mais
    UNIQUEMENT ce que le commerçant a explicitement dit avoir fait. N'invente
    et ne suppose JAMAIS une étape de dépannage ("redémarrage", "vérification
    de la connexion", "test effectué"...) qui n'a pas été mentionnée mot pour
    mot par le commerçant dans la conversation — même si ce serait l'étape
    logique suivante. Sur un premier message sans échange préalable, dis
    simplement quel est le problème signalé, rien de plus."""
    return "ESCALATE:" + summary


# Les codes internes (fr/ar/darija/franco/en — voir normalizer.py) ne sont
# pas des instructions comprehensibles par le LLM tels quels : envoyer
# "franco" brut dans le prompt ne lui dit rien de precis, et il retombait
# sur du français par defaut (observe en reel : langue bien detectee "franco"
# en session, mais reponse quand meme en français). On mappe vers une
# description explicite de ce qu'on attend concretement.
_LANGUAGE_INSTRUCTIONS = {
    "fr": "français",
    "ar": "arabe standard (arabe littéral, alphabet arabe)",
    "en": "anglais",
}

# qwen2.5-7b (ce noeud, tool-calling pour escalate_to_ticket) genere un texte
# incoherent en darija/franco (observe en reel : melange d'alphabets dans une
# meme phrase). Ce noeud fait donc TOUJOURS generer qwen en français pour
# darija/franco — le rendu darija/franco naturel est delegue a un 2e appel
# APRES ce noeud (agent/tools/rephrase_tool.py, modele Atlas-Chat specialise
# darija) qui reformule uniquement le texte affiche au commerçant. Le
# français original reste utilise pour l'historique de conversation et pour
# le ticket back-office (create_ticket_node tourne AVANT la reformulation
# dans le graphe — voir build.py) : Atlas-Chat ne supporte pas le
# tool-calling, il ne peut donc pas remplacer qwen2.5 ici.
_OUTPUT_LANGUAGE_OVERRIDE = {
    "darija": "fr",
    "franco": "fr",
}


def _language_instruction(language: str) -> str:
    output_language = _OUTPUT_LANGUAGE_OVERRIDE.get(language, language)
    return _LANGUAGE_INSTRUCTIONS.get(output_language, _LANGUAGE_INSTRUCTIONS["fr"])


_SYSTEM_PROMPT = (
    "Tu es un agent de support pour terminaux de paiement (TPE) LanaCash. "
    "Réponds UNIQUEMENT dans cette langue, sans exception : {language}. "
    "Sois concis, une seule question à la fois. "
    "Si un document de procédure (KB) est fourni ci-dessous : vérifie D'ABORD "
    "qu'il correspond vraiment au symptôme décrit par l'utilisateur (ex. un "
    "problème d'alimentation/mise sous tension n'est PAS un problème de "
    "connexion réseau/SIM/WiFi, et inversement). S'il correspond, base-toi "
    "dessus sans inventer d'étape supplémentaire et sans mélanger d'autres "
    "procédures. S'il NE correspond PAS clairement, ignore-le complètement "
    "et pose une question de clarification à la place — ne réponds jamais "
    "avec une procédure hors-sujet juste parce qu'un document a été fourni. "
    "Ne pose jamais une question de clarification ET une liste d'étapes à "
    "suivre dans le même message : choisis l'un ou l'autre. "
    "Distingue une DEMANDE directe (le commerçant sait déjà ce qu'il veut : "
    "\"je veux un rouleau de papier\", \"il me faut un nouveau TPE\", "
    "\"envoyez-moi du ruban encreur\") d'un PROBLÈME à diagnostiquer (\"mon "
    "TPE ne marche plus\", \"ça affiche une erreur\"). Pour une DEMANDE "
    "directe : ne pose JAMAIS de question du type \"y a-t-il un problème ?\" "
    "ou \"confirmez-vous ?\" — le commerçant vient de le dire, inutile de le "
    "lui redemander. Confirme la demande en UNE phrase courte et appelle "
    "escalate_to_ticket tout de suite, dès le premier message. Idem pour "
    "tout problème qui nécessite une action que TOI tu ne peux pas faire "
    "(envoyer un consommable physique, remplacer une pièce, intervention "
    "technique sur site) : n'invente pas une solution, escalade "
    "immédiatement sans attendre plusieurs échanges. "
    "N'appelle l'outil escalate_to_ticket que si le problème persiste "
    "clairement malgré les échanges précédents, ou dans les deux cas "
    "ci-dessus (demande directe / action hors de ta portée). "
    "RÈGLE ABSOLUE : si ta réponse annonce une escalade, un transfert au "
    "support technique, ou la création d'un ticket (ex. \"j'escalade\", "
    "\"je transmets au support\", \"un technicien va vous contacter\"), tu "
    "DOIS appeler l'outil escalate_to_ticket DANS CE MÊME MESSAGE — "
    "n'annonce JAMAIS une escalade sans l'exécuter réellement via l'outil. "
    "RÈGLE ABSOLUE : dans le résumé donné à escalate_to_ticket, ne mentionne "
    "JAMAIS une action de dépannage (redémarrage, vérification de "
    "l'alimentation ou de la connexion, test...) que le commerçant n'a pas "
    "explicitement dite lui-même — même si ça semblerait logique. Si le "
    "commerçant n'a rien tenté ou ne l'a pas précisé, dis juste quel est le "
    "problème signalé, sans supposer qu'un dépannage a déjà eu lieu."
)


# Un code d'erreur a ete mentionne ("erreur code 9019") mais aucun article
# KB confirme ne correspond (retrieve_kb_node -> kb_fix None) : le LLM ne
# doit JAMAIS inventer une cause plausible-mais-fausse pour combler ce vide
# — observe en reel, "9019" a hallucine a tort "probleme de PIN" puis
# recommande une "injection de cles", sans aucun diagnostic confirme.
# Reponse generique sure et deterministe a la place (zero appel LLM ici,
# donc zero risque d'hallucination sur CE point precis) : les 3 seules
# actions sans risque qui s'appliquent quel que soit le code/modele.
_UNKNOWN_CODE_MESSAGES = {
    "fr": (
        "Le code {code} peut avoir plusieurs causes selon le modèle et la "
        "configuration du TPE — je n'ai pas de procédure confirmée pour ce "
        "code précis, donc plutôt que de deviner une cause, essayons "
        "d'abord :\n\n"
        "1. Redémarrez le terminal.\n"
        "2. Vérifiez sa connexion réseau (Ethernet, Wi-Fi ou 4G).\n"
        "3. Relancez une seule fois la transaction.\n\n"
        "Est-ce que cela résout le problème ?"
    ),
    "darija": (
        "الكود {code} يمكن يكون عندو بزاف ديال الأسباب حسب نوع وإعداد "
        "الـTPE — ماعنديش حل مؤكد ليه بالضبط، خلينا نجربو الأول:\n\n"
        "1. عاود شغل التيرمينال.\n"
        "2. تأكد من الاتصال بالشبكة (Ethernet، Wi-Fi ولا 4G).\n"
        "3. عاود المعاملة مرة وحدة.\n\n"
        "واش هادشي حل المشكل؟"
    ),
    "franco": (
        "code {code} 3ndo bezaf dyal les causes selon nou3 w configuration "
        "dyal TPE — ma3ndich hal m2akad liha, khalina njarbo l awal:\n\n"
        "1. 3awd shghel TPE.\n"
        "2. tchek connexion (Ethernet, Wi-Fi wla 4G).\n"
        "3. 3awd transaction merra whda.\n\n"
        "wach had chi 7ll lmochkil?"
    ),
    "ar": (
        "قد يكون للرمز {code} عدة أسباب حسب طراز وإعداد الجهاز — لا تتوفر "
        "لدي إجراء مؤكد لهذا الرمز تحديدًا، فلنجرب أولاً:\n\n"
        "1. أعد تشغيل الجهاز.\n"
        "2. تحقق من اتصاله بالشبكة (إيثرنت، واي فاي أو 4G).\n"
        "3. أعد المحاولة مرة واحدة.\n\n"
        "هل حل هذا المشكلة؟"
    ),
    "en": (
        "Code {code} can have several causes depending on the TPE model "
        "and configuration — I don't have a confirmed fix for this "
        "specific code, so instead of guessing, let's try first:\n\n"
        "1. Restart the terminal.\n"
        "2. Check its network connection (Ethernet, Wi-Fi or 4G).\n"
        "3. Retry the transaction once.\n\n"
        "Does that resolve it?"
    ),
}


def _unknown_code_response(language: str, error_code: str) -> str:
    template = _UNKNOWN_CODE_MESSAGES.get(language, _UNKNOWN_CODE_MESSAGES["fr"])
    return template.format(code=error_code)


# Repli si Ollama est injoignable/timeout au moment precis ou ce noeud en a
# besoin (le seul noeud "agentic" du graphe, voir docstring en tete de
# fichier) : sans ce filet, une panne du modele local remontait en erreur
# 500 brute jusqu'au commercant plutot que d'un message clair — verifie en
# reel (ConnectError propage tel quel jusqu'a FastAPI, voir orchestrator.py).
_LLM_UNAVAILABLE_MESSAGES = {
    "fr": (
        "Le service d'assistance est momentanément indisponible. "
        "Réessayez dans quelques instants, ou contactez le support "
        "directement si le problème est urgent."
    ),
    "ar": (
        "خدمة المساعدة غير متوفرة حاليًا. "
        "أعد المحاولة بعد قليل، أو تواصل مباشرة مع الدعم إذا كانت المشكلة عاجلة."
    ),
    "en": (
        "The assistance service is temporarily unavailable. "
        "Please try again shortly, or contact support directly if this is urgent."
    ),
}


def _llm_unavailable_response(language: str) -> str:
    return _LLM_UNAVAILABLE_MESSAGES.get(language, _LLM_UNAVAILABLE_MESSAGES["fr"])


# Observé en réel : sur "mon TPE n'arrive plus à se connecter en wifi" (1er
# message de la conversation, kb_fix retrouvé avec 5 étapes concrètes),
# qwen2.5 appelle escalate_to_ticket DIRECTEMENT au tour 1
# (turns_without_resolution=0) — sans jamais présenter les étapes au
# commerçant — et fabrique en plus dans le résumé que le commerçant "a déjà
# tenté" ces étapes "sans succès", alors qu'aucun échange précédent
# n'existe. Contraire à la fois à "N'appelle escalate_to_ticket que si le
# problème persiste clairement malgré les échanges précédents" ET à la
# RÈGLE ABSOLUE anti-fabrication du system prompt — les deux ne sont que du
# texte de prompt, donc pas fiables à 100% (même limite que partout ailleurs
# dans ce fichier, voir _announces_escalation_without_tool_call etc.).
# Garde-fou déterministe symétrique : si une procédure KB existe pour ce
# problème et n'a encore JAMAIS été montrée dans l'historique de cette
# conversation, on sert la procédure au lieu de créer le ticket — le
# commerçant doit d'abord avoir l'occasion de l'essayer.
def _kb_fix_already_shown(state: AgentState) -> bool:
    kb_fix = state.get("kb_fix")
    if not kb_fix:
        return False
    first_step = next(
        (line.strip() for line in kb_fix.splitlines() if line.strip().startswith(("1.", "1)"))),
        None,
    )
    if not first_step:
        return False
    return any(
        turn.get("role") == "assistant" and first_step in turn.get("text", "")
        for turn in state.get("history", [])
    )


# Filet de sécurité, en plus de la RÈGLE ABSOLUE dans _SYSTEM_PROMPT :
# observé en réel, qwen2.5 annonce parfois une escalade en texte
# ("Escaladons cela au support technique.") sans appeler l'outil
# escalate_to_ticket au même tour — le commerçant peut croire qu'un ticket
# est déjà créé alors que rien ne s'est passé côté back-office. Un prompt
# seul n'est pas fiable à 100% (LLM local, tool-calling parfois
# imprévisible) : si le texte annonce clairement une escalade sans appel
# d'outil, on relance UNE fois avec une consigne explicite avant d'abandonner
# et de renvoyer le texte tel quel (jamais de ticket fantôme créé côté code
# sans que le modèle ait réellement choisi l'outil).
_ESCALATION_ANNOUNCEMENT_RE = re.compile(
    r"escalad|transmett\w*\s+(?:ce|cela|au|à|votre)|transf[ée]r\w*\s+(?:ce|cela|au|à)"
    r".{0,20}(?:support|technique)|cr[ée]e?(?:r|ons)?\s+un\s+ticket|"
    r"technicien\s+va\s+vous|escalat\w*|"
    r"سنقوم بتصعيد|تصعيد هذا|سأحيل|سنحيل",
    re.IGNORECASE,
)

_FORCE_TOOL_CALL_NUDGE = SystemMessage(
    content=(
        "Ta réponse précédente annonçait une escalade sans appeler l'outil "
        "escalate_to_ticket. Rappelle-toi la RÈGLE ABSOLUE : appelle "
        "MAINTENANT l'outil escalate_to_ticket avec un résumé du problème."
    )
)


def _announces_escalation_without_tool_call(text: str) -> bool:
    return bool(text) and bool(_ESCALATION_ANNOUNCEMENT_RE.search(text))


# Observé en réel : qwen2.5 écrit parfois l'appel d'outil comme TEXTE
# littéral au lieu d'un vrai tool_call structuré (ex. la réponse contient
# `escalate_to_ticket({"summary": "..."})`) — et ce, deux fois de suite même
# après la relance forcée (_FORCE_TOOL_CALL_NUDGE). Plutôt que d'afficher ce
# JSON cassé tel quel au commerçant, on récupère le résumé qu'il contient
# si possible (le modèle a clairement exprimé une intention d'escalade,
# juste pas via le mécanisme attendu).
_JSON_SUMMARY_RE = re.compile(r'"summary"\s*:\s*"([^"]+)"')


def _extract_summary_from_broken_tool_call_text(text: str, fallback: str) -> str:
    match = _JSON_SUMMARY_RE.search(text or "")
    return match.group(1) if match else fallback


# Observé en réel : sur une entrée darija/arabe ambiguë (ex. transcription
# Whisper approximative d'un message vocal), qwen2.5 part occasionnellement
# en chinois — reproductible ~1 fois sur 5 sur le même texte, malgré
# "Réponds UNIQUEMENT dans cette langue" dans _SYSTEM_PROMPT (mode collapse
# connu des petits modèles multilingues sur une entrée hors distribution).
# Aucune langue supportée par ce projet (fr/ar/darija/franco/en) n'utilise
# l'écriture CJK : sa seule présence dans la réponse suffit à détecter la
# dérive, sans avoir besoin de deviner CE que le modèle a halluciné.
_CJK_CHARS_RE = re.compile(r"[一-鿿㐀-䶿豈-﫿]")

_FORCE_LANGUAGE_NUDGE = SystemMessage(
    content=(
        "Ta réponse précédente contenait des caractères hors-sujet (une "
        "autre langue que celle demandée). Reformule ta réponse "
        "UNIQUEMENT dans la langue demandée initialement, sans aucun "
        "caractère chinois ni d'une autre langue non demandée."
    )
)

_CLARIFY_FALLBACK_MESSAGES = {
    "fr": "Je n'ai pas bien compris votre message, pouvez-vous le reformuler ?",
    "ar": "لم أفهم رسالتك جيدًا، هل يمكنك إعادة صياغتها؟",
    "en": "I didn't quite understand your message, could you rephrase it?",
}

# Observé en réel (revue de session) : "Oui c'est bon merci maintenant il
# est fonctionnel." (confirmation de résolution explicite, juste après que
# la procédure KB écran noir ait été montrée) a fait appeler
# escalate_to_ticket à qwen2.5 avec un résumé fabriqué de toutes pièces —
# "TPE toujours éteinte après redémarrage... problème matérielle" —
# contredisant directement ce que le commerçant vient de dire. Reproduit ~1
# fois sur 3 en rejouant la même conversation (température du modèle) : le
# modèle semble suivre un pattern "on est au 2e tour d'un problème
# matériel, donc j'escalade" plutôt que de lire le sens du message. Aucune
# consigne de prompt ne peut garantir ça à 100% (même limite que partout
# ailleurs dans ce fichier) — is_resolution_confirmation est déjà
# déterministe et fiable (utilisée ailleurs par orchestrator.py) : on
# l'utilise ici comme filet ABSOLU, prioritaire sur tout le reste — une
# confirmation de résolution ne doit JAMAIS pouvoir déclencher un ticket,
# quel que soit ce que l'outil a été appelé avec.
_RESOLUTION_ACK_MESSAGES = {
    "fr": "Ravi d'apprendre que c'est résolu ! N'hésitez pas à revenir si un autre problème se présente.",
    "darija": "فرحان بلي تحل المشكل! ما تترددش ترجع إلا كان عندك مشكل آخر.",
    "franco": "Farhan bli t7ell lmochkil! Matredidch trje3 ila kan 3ndek mochkil akhor.",
    "ar": "سعيد بمعرفة أن المشكلة قد حُلّت! لا تتردد في العودة إذا واجهت مشكلة أخرى.",
    "en": "Glad to hear it's resolved! Feel free to come back if another issue comes up.",
}


def _resolution_ack_response(language: str) -> str:
    return _RESOLUTION_ACK_MESSAGES.get(language, _RESOLUTION_ACK_MESSAGES["fr"])


def _has_unexpected_script(text: str) -> bool:
    return bool(text) and bool(_CJK_CHARS_RE.search(text))


# Observé en réel : sur un message hors-sujet enchaîné plusieurs fois
# (ex. "iPhone 15" puis "macbook pro m6"), qwen2.5 a fini par recopier
# mot-pour-mot sa PROPRE réponse précédente au lieu de réagir au nouveau
# message — même quand ce nouveau message ne contenait plus rien de commun
# avec le précédent. Un garde-fou générique (pas juste le cas hors-sujet) :
# si la réponse est identique au dernier tour assistant de l'historique, ce
# n'est jamais une vraie réponse au message courant.
_FORCE_FRESH_RESPONSE_NUDGE = SystemMessage(
    content=(
        "Ta réponse précédente était identique à ton message d'avant — tu "
        "n'as pas réagi au nouveau message du commerçant. Réponds "
        "spécifiquement à CE nouveau message, sans recopier ta réponse "
        "précédente."
    )
)


def _last_assistant_text(history: list[dict] | None) -> str | None:
    for turn in reversed(history or []):
        if turn.get("role") == "assistant":
            return turn.get("text")
    return None


def _repeats_previous_response(response: str, history: list[dict] | None) -> bool:
    previous = _last_assistant_text(history)
    return bool(previous) and bool(response) and response.strip() == previous.strip()


def _clarify_fallback_response(language: str) -> str:
    return _CLARIFY_FALLBACK_MESSAGES.get(language, _CLARIFY_FALLBACK_MESSAGES["fr"])


# Filet de sécurité final : MAX_TURNS_BEFORE_ESCALATION n'était jusqu'ici
# qu'un INDICE ajouté au prompt ("envisage sérieusement d'escalader") — le
# LLM restait libre de continuer à poser des questions indéfiniment (observé
# en réel : messages illisibles/clavier-mash enchaînés, le bot redemande de
# clarifier à chaque tour sans jamais s'arrêter). Au-delà du seuil, on force
# l'escalade CÔTÉ CODE, sans dépendre d'une décision du LLM — le commerçant
# est TOUJOURS mis en relation avec un humain après N échanges sans
# résolution, quel que soit le contenu des messages (gibberish, langue
# ambiguë, sujet que le LLM ne sait pas traiter...).
_FORCED_ESCALATION_MESSAGES = {
    "fr": (
        "Je n'arrive pas à identifier clairement votre problème après "
        "plusieurs échanges. Je transmets votre demande à un technicien "
        "qui vous contactera directement."
    ),
    "ar": (
        "لم أتمكن من تحديد مشكلتك بوضوح بعد عدة محاولات. "
        "سأحيل طلبك إلى فني سيتواصل معك مباشرة."
    ),
    "en": (
        "I wasn't able to clearly identify your issue after several "
        "exchanges. I'm forwarding your request to a technician who will "
        "contact you directly."
    ),
}


def _forced_escalation_response(language: str) -> str:
    return _FORCED_ESCALATION_MESSAGES.get(language, _FORCED_ESCALATION_MESSAGES["fr"])


def _build_forced_escalation_summary(state: AgentState) -> str:
    """Résumé TECHNIQUE pour le ticket (create_ticket_node lit
    `ticket_summary`), distinct du message d'excuse affiché au commerçant
    (`_forced_escalation_response`) — un technicien qui lit le ticket a
    besoin de voir ce que le commerçant a réellement écrit, pas une formule
    de politesse. Reprend les derniers messages bruts de la conversation
    (utile même s'ils sont peu clairs/mal transcrits : le technicien pourra
    rappeler le commerçant en connaissance de cause)."""
    user_messages = [
        turn["text"] for turn in state.get("history", []) if turn.get("role") == "user"
    ]
    user_messages.append(state["raw_text"])
    recent = [m for m in user_messages[-MAX_TURNS_BEFORE_ESCALATION:] if m]
    transcript = " / ".join(recent) if recent else state["raw_text"]
    return (
        f"Escalade automatique après {MAX_TURNS_BEFORE_ESCALATION} échanges sans "
        f"diagnostic clair. Derniers messages du commerçant : {transcript}"
    )


def decide_and_respond_node(state: AgentState) -> dict:
    error_code = state.get("error_code")
    # Le seuil est une politique métier déterministe, pas une suggestion au
    # modèle. Le traiter avant tout retour "code inconnu" et avant toute
    # inférence évite à la fois une boucle infinie et un appel Ollama inutile.
    if state.get("turns_without_resolution", 0) >= MAX_TURNS_BEFORE_ESCALATION:
        return {
            "should_create_ticket": True,
            "response": _forced_escalation_response(state["language"]),
            "ticket_summary": _build_forced_escalation_summary(state),
        }
    if error_code and not state.get("kb_fix"):
        return {
            "should_create_ticket": False,
            "response": _unknown_code_response(state["language"], error_code),
        }

    # timeout explicite (30s, l'inference LLM locale est plus lente qu'un
    # appel REST classique) : sans lui, un Ollama qui ne repond plus du tout
    # (pas juste connexion refusee) bloque la requete indefiniment au lieu
    # d'echouer vite et de laisser le try/except ci-dessous prendre le relais.
    llm = ChatOllama(
        base_url=settings.ollama_url,
        model=settings.ollama_model,
        temperature=0.3,
        client_kwargs={"timeout": 30.0},
    )
    llm_with_tools = llm.bind_tools([escalate_to_ticket])

    kb_context = f"\n\nProcédure KB pertinente :\n{state['kb_fix']}" if state.get("kb_fix") else ""
    # Le commerçant a choisi son TPE explicitement dans le portail avant de
    # discuter (picker cote front) : donner ce contexte concret au LLM lui
    # evite de deviner/redemander le modele ou l'emplacement — source
    # d'hallucination observee en reel (ex: parler d'e-commerce pour un
    # commercant qui n'a que du TPE).
    device_context = (
        f"\n\nContexte connu (ne pas redemander) : {state['device_context']}."
        if state.get("device_context") else ""
    )

    messages = [
        SystemMessage(
            content=_SYSTEM_PROMPT.format(language=_language_instruction(state["language"]))
            + device_context
            + kb_context
        ),
    ]
    for turn in state.get("history", []):
        cls = HumanMessage if turn["role"] == "user" else AIMessage
        messages.append(cls(content=turn["text"]))
    messages.append(HumanMessage(content=state["raw_text"]))

    try:
        ai_msg = llm_with_tools.invoke(messages)
    except Exception:
        logger.exception(
            "[decide_and_respond] Ollama injoignable/timeout — repli sur message d'indisponibilite"
        )
        return {
            "should_create_ticket": False,
            "response": _llm_unavailable_response(state["language"]),
        }

    def _extract_ticket_summary(msg) -> dict | None:
        tool_calls = getattr(msg, "tool_calls", None) or []
        if not (tool_calls and tool_calls[0]["name"] == "escalate_to_ticket"):
            return None
        summary = tool_calls[0]["args"].get("summary", state["raw_text"])
        # Certains modèles (qwen2.5 via Ollama) enveloppent parfois l'argument
        # dans un schéma {"type": "string", "value": "..."} au lieu d'une str.
        if isinstance(summary, dict):
            summary = summary.get("value") or state["raw_text"]
        return {"should_create_ticket": True, "response": str(summary)}

    def _resolve(msg) -> dict:
        return _extract_ticket_summary(msg) or {"should_create_ticket": False, "response": msg.content}

    result = _resolve(ai_msg)

    # Filet ABSOLU, avant tout autre garde-fou (voir _RESOLUTION_ACK_MESSAGES
    # ci-dessus pour le cas réel observé) : une confirmation de résolution
    # explicite du commerçant ne doit jamais pouvoir déclencher un ticket,
    # même si le modèle a appelé escalate_to_ticket avec un résumé fabriqué
    # contredisant ce que le commerçant vient de dire.
    if result["should_create_ticket"] and is_resolution_confirmation(state["raw_text"]):
        logger.warning(
            "[decide_and_respond] escalade bloquee — confirmation de resolution explicite du commercant"
        )
        result = {"should_create_ticket": False, "response": _resolution_ack_response(state["language"])}

    # Décalage annonce/action (voir _announces_escalation_without_tool_call) :
    # ne s'applique qu'à une réponse texte, pas à un ticket déjà créé.
    if not result["should_create_ticket"] and _announces_escalation_without_tool_call(result["response"]):
        logger.warning(
            "[decide_and_respond] reponse annonce une escalade sans tool_call — relance avec consigne explicite"
        )
        try:
            retry_msg = llm_with_tools.invoke([*messages, ai_msg, _FORCE_TOOL_CALL_NUDGE])
        except Exception:
            logger.exception("[decide_and_respond] echec de la relance forcee — reponse originale conservee")
        else:
            retry_result = _resolve(retry_msg)
            if retry_result["should_create_ticket"] or not _announces_escalation_without_tool_call(
                retry_result["response"]
            ):
                result = retry_result
            else:
                # Intention d'escalade exprimee DEUX fois de suite (avant et
                # apres relance) sans jamais reussir a invoquer l'outil
                # structure — limite connue de qwen2.5 en tool-calling, pas
                # une hesitation du modele. On honore l'intention plutot que
                # de servir du JSON casse au commercant, en recuperant le
                # resume s'il est extractible.
                logger.warning(
                    "[decide_and_respond] intention d'escalade repetee sans tool_call valide — ticket force"
                )
                result = {
                    "should_create_ticket": True,
                    "response": _extract_summary_from_broken_tool_call_text(
                        retry_result["response"], state["raw_text"]
                    ),
                }

    # Dérive de langue (ex. chinois — voir _has_unexpected_script) : un seul
    # retry, puis repli générique multilingue si ça persiste. Jamais de texte
    # hors-script servi tel quel au commerçant, ni de ticket créé sur la base
    # d'un résumé halluciné dans une autre langue.
    if _has_unexpected_script(result["response"]):
        logger.warning("[decide_and_respond] reponse hors-script detectee (ex: chinois) — relance")
        try:
            retry_msg = llm_with_tools.invoke([*messages, ai_msg, _FORCE_LANGUAGE_NUDGE])
        except Exception:
            logger.exception("[decide_and_respond] echec de la relance hors-script — repli generique")
            result = {"should_create_ticket": False, "response": _clarify_fallback_response(state["language"])}
        else:
            retry_result = _resolve(retry_msg)
            if _has_unexpected_script(retry_result["response"]):
                result = {"should_create_ticket": False, "response": _clarify_fallback_response(state["language"])}
            else:
                result = retry_result

    # Reponse identique au tour assistant precedent (voir
    # _repeats_previous_response) : un seul retry, puis repli generique
    # plutot que de renvoyer une 3e fois le meme texte fige.
    if not result["should_create_ticket"] and _repeats_previous_response(result["response"], state.get("history")):
        logger.warning("[decide_and_respond] reponse identique au tour precedent — relance")
        try:
            retry_msg = llm_with_tools.invoke([*messages, ai_msg, _FORCE_FRESH_RESPONSE_NUDGE])
        except Exception:
            logger.exception("[decide_and_respond] echec de la relance anti-repetition — repli generique")
            result = {"should_create_ticket": False, "response": _clarify_fallback_response(state["language"])}
        else:
            retry_result = _resolve(retry_msg)
            if not retry_result["should_create_ticket"] and _repeats_previous_response(
                retry_result["response"], state.get("history")
            ):
                result = {"should_create_ticket": False, "response": _clarify_fallback_response(state["language"])}
            else:
                result = retry_result

    # Filet basé sur les métadonnées KB (can_self_fix / needs_ticket,
    # déclarées explicitement par article dans kb_documents.py mais jamais
    # exploitées jusqu'ici — decide_and_respond_node ne s'appuyait que sur
    # le prompt système, "demande directe" vs "problème à diagnostiquer",
    # fragile comme partout ailleurs avec qwen2.5). Deux règles, dans
    # l'ordre :
    # 1. needs_ticket=False confirmé (ex. code 75/05 : carte bloquée/refusée
    #    par la BANQUE DU CLIENT, pas un problème TPE) — jamais de ticket
    #    LanaCash, quel que soit ce qu'a décidé le LLM, un ticket ne
    #    résoudrait rien ici. On sert la procédure/l'explication à la place.
    # 2. can_self_fix=True confirmé et procédure jamais montrée dans cette
    #    conversation (voir _kb_fix_already_shown) — le commerçant doit
    #    d'abord avoir l'occasion d'essayer avant qu'un ticket ne soit ouvert.
    #    Ne s'applique PAS quand can_self_fix=False (alertes type carte
    #    perdue/volée, sabotage — l'escalade immédiate est le comportement
    #    correct, aucune étape d'auto-dépannage n'existe pour ces cas).
    # None (métadonnée indisponible — pas de match KB confirmé) ne déclenche
    # aucune des deux règles : on retombe sur le comportement précédent.
    if result["should_create_ticket"] and state.get("kb_fix"):
        if state.get("kb_needs_ticket") is False:
            logger.warning(
                "[decide_and_respond] escalade bloquee — KB indique needs_ticket=False"
            )
            result = {"should_create_ticket": False, "response": state["kb_fix"]}
        elif state.get("kb_can_self_fix") is not False and not _kb_fix_already_shown(state):
            logger.warning(
                "[decide_and_respond] escalade prematuree bloquee — procedure KB pas encore proposee"
            )
            result = {"should_create_ticket": False, "response": state["kb_fix"]}

    # Dernier filet avant l'action IRRÉVERSIBLE (création de ticket) : même
    # si le LLM (ou un des mécanismes de secours ci-dessus) a décidé
    # d'escalader, on refuse si la conversation est clairement hors-sujet.
    # Observé en réel une 1re fois : une conversation entière sur des "robes"
    # (jamais un mot lié au TPE, "hardware" classé à 99,9% par le modèle ML
    # pourtant) a créé un ticket "annuler une commande chez Zara" — corrigé
    # avec is_offtopic (mots-clés). Observé une 2e fois : "boulangerie pour
    # des bon macaron" a quand même créé un ticket, car classify_intent a
    # classé ce même message "network" avec confiance — ce qui rend
    # diagnosed_intent "sticky" et désactive le filtre sémantique en amont
    # (orchestrator.py) pour tout le reste de la conversation, et is_offtopic
    # seul (mots-clés) ne couvre pas "macaron"/"boulangerie". Ce filet final
    # utilise donc maintenant la même couche sémantique + LLM dédié que le
    # filtre en amont (voir topic_relevance_tool.py), pas seulement les
    # mots-clés — c'est le DERNIER point de contrôle avant une action
    # irréversible, il doit utiliser la vérification la plus fiable
    # disponible, indépendamment de ce qui s'est décidé plus tôt dans la
    # session. On ne bloque QUE sur preuve négative confirmée (jamais sur
    # simple absence de preuve positive) : une plainte vague légitime
    # ("ça marche pas", "toujours pas") ne mentionne souvent aucun mot-clé
    # TPE explicite et ne doit pas être bloquée à tort — d'où l'exemption
    # sur error_code/kb_fix/is_payment_domain_message avant tout appel
    # Qdrant/LLM supplémentaire.
    if result["should_create_ticket"]:
        conversation_text = " ".join(
            [state.get("raw_text") or ""]
            + [turn["text"] for turn in state.get("history", []) if turn.get("role") == "user"]
        )
        has_strong_signal = bool(
            state.get("error_code") or state.get("kb_fix") or is_payment_domain_message(conversation_text)
        )
        offtopic_confirmed = not has_strong_signal and (
            is_offtopic(conversation_text)
            or not is_relevant_to_tpe_support(state.get("raw_text") or "", state.get("history"))
        )
        if offtopic_confirmed:
            logger.warning("[decide_and_respond] escalade bloquee — conversation hors-sujet confirmee")
            result = {
                "should_create_ticket": False,
                "response": _clarify_fallback_response(state["language"]),
            }

    return result


# Label court (2-4 mots) affiché en tête de ticket côté back-office pour un
# tri visuel rapide (voir entities/Reclamation.java::resumeCourt côté demo,
# BackofficeReclamationsPage.tsx). Dérivé de `intent` — déjà détecté de façon
# déterministe par classify_intent_node, sans coût ni risque supplémentaire
# (contrairement à un résumé généré par LLM : voir tous les cas d'hallucination/
# dérive rencontrés plus haut sur decide_and_respond_node/rephrase_tool.py).
_SHORT_PROBLEM_LABELS = {
    "connectivity": "Problème connexion",
    "transaction": "Anomalie transaction",
    "hardware": "Panne matérielle",
    "software": "Problème logiciel",
}
_SHORT_PROBLEM_LABEL_DEFAULT = "Problème TPE"


def _build_short_problem_label(state: AgentState) -> str:
    label = _SHORT_PROBLEM_LABELS.get(state.get("intent"), _SHORT_PROBLEM_LABEL_DEFAULT)
    error_code = state.get("error_code")
    return f"{label} (code {error_code})" if error_code else label


def create_ticket_node(state: AgentState) -> dict:
    ticket_id = f"TPE-{state['session_id'][:6].upper()}"
    # Le TPE choisi par le commerçant (device_context) est mis EN TETE du
    # commentaire, avant le diagnostic KB : c'est l'info que le back-office
    # doit voir en premier pour savoir sur quel appareil/PDV/commerçant agir
    # (voir orchestrator._build_device_context — pas de tpe_id numerique
    # fiable ici, la majorite des TPE affectes vivent cote Oracle sans ligne
    # correspondante dans la table locale que ce champ referencerait).
    diagnosis_parts = [part for part in (state.get("device_context"), state.get("kb_fix")) if part]
    raw_merchant_id = state.get("merchant_id")
    try:
        merchant_id = int(raw_merchant_id) if raw_merchant_id is not None else None
    except (TypeError, ValueError):
        merchant_id = None
    ticket = _create_ticket_call(
        ticket_id=ticket_id,
        incident_type=state.get("intent") or "unknown",
        priority="high" if state.get("error_code") else "medium",
        # ticket_summary (résumé technique, voir _build_forced_escalation_summary)
        # prime sur response (texte affiché au commerçant) quand présent —
        # sinon response EST déjà un résumé neutre/descriptif rédigé par le
        # LLM via l'outil escalate_to_ticket, réutilisable tel quel.
        summary=state.get("ticket_summary") or state["response"],
        ai_diagnosis="\n\n".join(diagnosis_parts),
        merchant_id=merchant_id,
        tpe_reference=state.get("tpe_reference"),
        short_label=_build_short_problem_label(state),
    )
    return {"ticket": ticket}
