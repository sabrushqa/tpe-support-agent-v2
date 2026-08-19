"""
Normalisation et détection des codes — étape déterministe (Python pur,
aucun LLM) exécutée avant le guardrail et avant le graphe LangGraph.

Repris et simplifié depuis app/agents/conversational_agent.py (v1).
"""
from __future__ import annotations

import re

# Un code TPE est un nombre a 2-4 chiffres, mentionne seul (2 chiffres
# uniquement, pour eviter de capter un numero de serie ou une duree par
# erreur) ou precede d'un indicateur explicite ("code", "erreur", "error",
# etc. — dans ce cas 2 A 4 chiffres, ex: "erreur code 9019"). AVANT : ne
# capturait que 2 chiffres meme apres "code"/"erreur", donc un vrai code TPE
# a 4 chiffres comme 9019 n'etait JAMAIS reconnu -> jamais transmis au RAG en
# tant que error_code -> aucune chance de trouver l'article KB correspondant
# -> le LLM inventait une cause plausible mais fausse faute de contexte reel
# (observe en reel : "9019" hallucine "probleme de PIN" + "injection de
# cles"). Voir aussi nodes.py::decide_and_respond_node qui refuse maintenant
# de repondre sans kb_fix quand un code est mentionne, meme avec ce fix.
_CODE_RE = re.compile(
    r"(?:code|erreur|error|رمز|خطأ)\D{0,5}(\d{2,4})\b|\b(\d{2})\b(?=\s*(?:code|erreur|error)?)",
    re.IGNORECASE,
)

_FRANCO_WORDS = re.compile(
    r"\b(wash|wla|bach|dyal|dyali|dyalek|dyalk|mochkil|lmochkil|muchkil|"
    r"mouchkil|makhdamch|mkhedmch|khdamch|bghit|bghi|baghi|bghina|ghadi|"
    r"kayn|kayban|rah|bda|men|3yyet|h7el|matdirch|daba|3ndi|3andi|3endi|"
    r"ma3reftch|mafhemtch|mafhamtch|wakha|safi|3lach|3lash|chno|chnou|"
    r"fin|feen|kifach|bezaf|bzaf|walo|hadi|hada|ych3l)\b",
    re.IGNORECASE,
)

# Salutations "vides" (aucun signal de langue exploitable — "salam"/"hi" ne
# permettent pas de distinguer francais/darija/anglais) : detect_language
# retombe sur "fr" par defaut faute de mieux. Utilise par orchestrator.py
# pour ne PAS figer la langue de toute la session sur ce genre de message —
# sinon un premier "salam" fige "fr" et le bot continue de repondre en
# francais meme quand le commerçant enchaine clairement en darija/franco.
_BARE_GREETING_RE = re.compile(
    r"^(salam+|s[ae]lut|slt|bjr|bonjour+|bonsoir|hi|hello+|hey+|coucou|cc|"
    r"ahlan|marhaba|wa[3a]likoum(\s*salam)?)[\s!.,]*$",
    re.IGNORECASE,
)

_ARABIC_CHARS_RE = re.compile(r"[؀-ۿ]")

# Marqueurs darija en alphabet ARABE (pas latin — voir _FRANCO_WORDS
# ci-dessus pour l'equivalent latin), pour distinguer darija de l'arabe
# standard (MSA) quand le texte est deja en ecriture arabe : ces mots
# n'existent quasiment pas en arabe litteral (ex. "ديال" = "de/appartenant
# a", jamais utilise ainsi en MSA, qui dirait "الخاص بـ"). Sans cette liste,
# tout texte arabe etait classe "ar" (standard) meme quand c'etait
# clairement de la darija ecrite en alphabet arabe — le LLM repondait alors
# en arabe litteral formel au lieu de darija.
_DARIJA_ARABIC_WORDS_RE = re.compile(
    r"(ديال|واش|بزاف|دابا|شنو|كيفاش|علاش|خاصني|خاصك|واخا|ماشي|بغيت|"
    r"كاين|كاينة|زعما|هاد|ديك|داك|غادي|تقدر|نقدر|خدام|خدامة|"
    r"خدامش|خدمتش|معرفتش|صافي|بصح|والو)"
)


# Le nombre nu (groupe 2, sans "code"/"erreur" devant) n'est un vrai code
# QUE dans un message court OU qui mentionne clairement un TPE — observe en
# reel : "c'est quoi le prix d'un iPhone 15" / "prix iphone 15 pro max en
# maroc" (hors-sujet total, aucun rapport avec un TPE) faisaient extraire
# "15" comme code d'erreur, avec pour consequence une reponse "code inconnu"
# en boucle sur un message qui ne parle meme pas de TPE. Un simple seuil de
# longueur ne suffit pas (un vrai cas legitime comme "mon TPE affiche 41
# depuis ce matin" fait aussi 7 mots) : on accepte donc soit un message court
# (le commercant donne juste le code, ex. "97", "c'est le 97 qui s'affiche"),
# soit un message plus long qui mentionne explicitement le TPE/terminal.
_BARE_CODE_MAX_WORDS = 6
_TPE_CONTEXT_RE = re.compile(
    r"\btpe\b|terminal|machine|jihaz|chacha|[ée]cran|carte|transaction|"
    r"appareil|soft\s?pos|qr\s?(?:code|payment|paiement)?|e[\s-]?commerce|"
    r"paiement en ligne|webhook|callback|api de paiement|affiliation|"
    r"تيبي|جهاز|شاشة|الدفع|التجارة الإلكترونية",
    re.IGNORECASE,
)

# Domaine fonctionnel LanaCash au sens large. Une demande sur un produit non
# encore souscrit reste pertinente : elle doit être orientée vers
# l'affiliation, pas classée hors-sujet parce que la KB historique est centrée
# sur le TPE physique.
_PAYMENT_DOMAIN_RE = re.compile(
    r"\btpe\b|terminal(?: de paiement)?|soft\s?pos|qr\s?(?:code|payment|paiement)?|"
    r"e[\s-]?commerce|paiement en ligne|online payment|webhook|callback|"
    r"api de paiement|lien de paiement|page de paiement|affiliation|"
    r"encaissement|transaction|remboursement|annulation de paiement|"
    r"rouleau de papier|ruban encreur|تيبي|الدفع|التجارة الإلكترونية",
    re.IGNORECASE,
)

_SHORT_SUPPORT_REPLIES_RE = re.compile(
    r"^(?:oui|non|yes|no|ok|d'accord|toujours pas|encore|ça marche pas|"
    r"ca marche pas|walo|mazal|safi|\d{2,4}|wifi|4g|qr)$",
    re.IGNORECASE,
)


# Observé en réel : "c'est quoi le prix d'un iPhone 15" a été traité par le
# LLM comme une "demande directe" légitime (au même titre que "je veux un
# rouleau de papier") et a fini par créer un VRAI ticket back-office pour une
# question sur le prix d'un téléphone — deux fois : d'abord via une extraction
# de faux code d'erreur, puis via le tool-calling lui-même une fois ce premier
# bug corrigé. Un ajustement du prompt système s'est avéré trop fragile
# (qwen2.5 perd en fiabilité de tool-calling dès qu'on touche à cette zone du
# prompt — voir nodes.py, RÈGLE ABSOLUE anti-fabrication). Détection
# déterministe à la place, en amont du LLM, comme le guardrail codes
# critiques : aucune ambiguïté possible, ne dépend d'aucun comportement LLM.
# Volontairement une liste ciblée (marques grand public sans rapport avec un
# TPE/paiement) plutôt qu'un classifieur généraliste — mieux vaut laisser
# passer un cas hors-sujet rare au LLM (qui a ses propres garde-fous) que de
# bloquer à tort un vrai message TPE.
_OFFTOPIC_MARKERS_RE = re.compile(
    r"iphone|ipad|airpods|macbook|samsung|galaxy s\d|playstation|xbox|"
    r"nintendo|prix (?:d['’]un|de|du)\s|combien co[uû]te|m[ée]t[ée]o|"
    r"recette de cuisine|r[ée]sultat (?:du )?match|classement (?:de )?ligue|"
    # Observé en réel : conversation entière sur des "robes" (vêtements),
    # jamais un mot lié au TPE, a fini par créer un vrai ticket de support
    # ("annuler une commande chez Zara") — le modèle a même recommandé des
    # boutiques de vêtements en ligne. Vocabulaire habillement/shopping
    # grand public ajouté au même titre que l'électronique ci-dessus.
    r"\brobe\b|v[êe]tement|chaussures?|pantalon|chemise|jupe|"
    r"\bzara\b|\bh&?m\b|\basos\b|boohoo|missguided|boutique en ligne de v[êe]tement",
    re.IGNORECASE,
)


def is_offtopic(text: str) -> bool:
    """True si le message correspond clairement à un sujet grand public sans
    rapport avec un TPE/paiement (voir _OFFTOPIC_MARKERS_RE), ET ne mentionne
    aucun contexte TPE — un commerçant qui écrit "mon iPhone sert de TPE, il
    affiche une erreur" ne doit pas être bloqué à tort."""
    return bool(_OFFTOPIC_MARKERS_RE.search(text)) and not _TPE_CONTEXT_RE.search(text)


def is_payment_domain_message(text: str) -> bool:
    """Signal positif déterministe pour tout le périmètre d'encaissement."""
    return bool(_PAYMENT_DOMAIN_RE.search(text))


def is_short_support_reply(text: str) -> bool:
    """True pour un accusé de réception court déjà reconnu comme valide
    ailleurs (voir _SHORT_SUPPORT_REPLIES_RE / is_unusable_short_message :
    "oui", "non", "ok", "d'accord", un code nu...). Observé en réel : "ok"
    envoyé juste après une alerte code critique (97) était renvoyé vers le
    filtre hors-sujet (aucune autre exemption ne le couvrait — le guardrail
    critique court-circuite classify_intent, donc diagnosed_intent reste
    None) et fermait la session comme si le commerçant changeait de sujet,
    alors que c'est la réaction la plus naturelle à un message de sécurité.
    Exemption dédiée pour orchestrator.py, au même titre que
    is_bare_greeting/is_resolution_confirmation."""
    return bool(_SHORT_SUPPORT_REPLIES_RE.match(text.strip()))


def is_unusable_short_message(text: str) -> bool:
    """True pour une entrée trop pauvre pour être envoyée à un LLM.

    Les codes, canaux et réponses courtes légitimes restent autorisés. Un
    caractère isolé comme ``p`` après un tour hors-sujet ne doit jamais faire
    réinterpréter l'ancienne demande par le modèle.
    """
    stripped = text.strip()
    if not stripped or _SHORT_SUPPORT_REPLIES_RE.match(stripped):
        return not bool(stripped)
    alnum = re.sub(r"[^\w؀-ۿ]", "", stripped, flags=re.UNICODE)
    return len(alnum) < 2


def extract_error_code(text: str) -> str | None:
    """Extrait un code d'erreur à 2 chiffres du message, si présent."""
    match = _CODE_RE.search(text)
    if not match:
        return None
    if match.group(1):
        return match.group(1)
    if match.group(2) and (
        len(text.split()) <= _BARE_CODE_MAX_WORDS or _TPE_CONTEXT_RE.search(text)
    ):
        return match.group(2)
    return None


def detect_language(text: str) -> str:
    """Retourne : 'fr' | 'ar' | 'darija' | 'franco' | 'en'"""
    if not text.strip():
        return "fr"

    if re.match(r"^(hi|hello|hey)\b", text.strip(), re.I):
        return "en"

    arabic_chars = len(_ARABIC_CHARS_RE.findall(text))
    total_chars = len(text.replace(" ", "")) or 1
    if arabic_chars / total_chars > 0.3:
        is_darija = bool(_FRANCO_WORDS.search(text) or _DARIJA_ARABIC_WORDS_RE.search(text))
        return "darija" if is_darija else "ar"

    if _FRANCO_WORDS.search(text):
        return "franco"

    if re.search(r"\b(not working|error|issue|help|problem)\b", text, re.I):
        return "en"

    return "fr"


def is_bare_greeting(text: str) -> bool:
    """True si le message n'est qu'une salutation vide de tout signal de
    langue exploitable (voir _BARE_GREETING_RE) — orchestrator.py s'en sert
    pour ne pas figer session["language"] dessus."""
    return bool(_BARE_GREETING_RE.match(text.strip()))


# Mots de confirmation ("merci", "c'est bon", "safi"...) — un message COURT
# qui en contient un, sans point d'interrogation ni negation, signale que le
# commerçant considere son probleme regle. orchestrator.py s'en sert pour
# fermer la session cote portail (retour a l'ecran de choix de TPE) au lieu
# de laisser la conversation ouverte indefiniment sur un probleme deja
# resolu.
_CONFIRMATION_WORDS_RE = re.compile(
    r"\b(merci|thanks|thank\s*you|chokrane|choukrane|safi|mzian|zwina|"
    r"c'?est\s*bon|ca\s*marche|ça\s*marche|r[ée]solu|r[ée]gl[ée]|nickel|"
    r"parfait|solved|it\s*works|good|impeccable)\b",
    re.IGNORECASE,
)
_NEGATION_RE = re.compile(
    r"\b(pas|non|jamais|toujours|encore|still|not|walo|maz[aâ]l|ma[\s]?zal)\b",
    re.IGNORECASE,
)
# Observé en réel : "Oui c'est bon merci maintenant il est fonctionnel."
# (8 mots avec l'apostrophe de "c'est") passe, mais "Oui c est bon merci
# maintenant il est fonctionnel." (même phrase, apostrophe omise — très
# courant en frappe mobile/décontractée) devient 9 mots ("c"/"est" comptés
# séparément) et ne passe plus — bascule silencieuse de comportement sur
# une variation orthographique triviale, découverte car is_resolution_
# confirmation sert désormais de dernier filet contre un ticket halluciné
# par le LLM sur une confirmation de résolution (voir nodes.py::
# decide_and_respond_node). Relevé à 12 pour absorber cette variance sans
# perdre l'intention du seuil (ne pas déclencher sur un "merci" noyé dans
# un message long et différent).
_MAX_CONFIRMATION_WORDS = 12


def is_resolution_confirmation(text: str) -> bool:
    """True si le message est une courte confirmation que le probleme est
    regle (ex: "oui merci", "nn c bon merci", "c'est bon ça marche",
    "safi chokrane") — pas une phrase plus longue qui contiendrait juste le
    mot "merci" en passant, ni une negation ("pas encore resolu")."""
    stripped = text.strip()
    if not stripped or "?" in stripped:
        return False
    if len(stripped.split()) > _MAX_CONFIRMATION_WORDS:
        return False
    if _NEGATION_RE.search(stripped):
        return False
    return bool(_CONFIRMATION_WORDS_RE.search(stripped))


def normalize(text: str) -> dict:
    """Étape unique appelée avant guardrail + graphe."""
    return {
        "raw_text": text,
        "language": detect_language(text),
        "error_code": extract_error_code(text),
    }
