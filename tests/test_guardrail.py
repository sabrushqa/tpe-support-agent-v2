from agent.guardrail.critical_codes import get_critical_response, is_critical
from agent.guardrail.normalizer import (
    detect_language,
    extract_error_code,
    is_bare_greeting,
    is_offtopic,
    is_resolution_confirmation,
    normalize,
)


def test_critical_codes_detected():
    for code in ["97", "04", "41", "43"]:
        assert is_critical(code)


def test_non_critical_code_not_flagged():
    assert not is_critical("91")
    assert not is_critical(None)


def test_extract_error_code_from_various_phrasings():
    assert extract_error_code("mon TPE affiche erreur 91") == "91"
    assert extract_error_code("code 97 sur l'écran") == "97"
    assert extract_error_code("bonjour, ça ne marche pas") is None


def test_extract_error_code_captures_codes_longer_than_two_digits():
    """AVANT : ne capturait que 2 chiffres meme apres "code"/"erreur" — un
    vrai code TPE a 4 chiffres comme 9019 n'etait donc jamais reconnu, jamais
    transmis au RAG, et le LLM inventait une cause plausible mais fausse
    faute de contexte reel (observe en reel : "erreur code 9019" -> "probleme
    de PIN" + "injection de cles" hallucines)."""
    assert extract_error_code("il affiche l'erreur code 9019") == "9019"
    assert extract_error_code("erreur 123") == "123"


def test_extract_error_code_bare_number_still_requires_exactly_two_digits():
    """Un nombre seul (sans "code"/"erreur" devant) reste volontairement
    restreint a 2 chiffres pour eviter de capter un numero de serie ou une
    duree par erreur."""
    assert extract_error_code("ça fait 9019 minutes que j'attends") is None


def test_extract_critical_code_in_darija_style_sentence():
    assert extract_error_code("TPE dyali 3atini erreur 43 w khayeb") == "43"


def test_extract_error_code_ignores_bare_number_in_offtopic_sentence():
    """Observe en reel : "c'est quoi le prix d'un iPhone 15" faisait extraire
    "15" comme code d'erreur TPE (regex code-nu trop permissive), avec pour
    consequence une reponse "code inconnu" en boucle sur un message hors
    sujet total. Un nombre nu dans une phrase longue SANS contexte TPE
    explicite n'est plus traite comme un code."""
    assert extract_error_code("c'est quoi le prix d'un iPhone 15") is None
    assert extract_error_code("prix iphone 15 pro max en maroc") is None


def test_extract_error_code_bare_number_still_works_with_tpe_context():
    """Le fix ci-dessus ne doit pas casser un vrai cas legitime : un nombre
    nu dans une phrase plus longue qui mentionne explicitement le TPE/
    terminal reste reconnu comme code."""
    assert extract_error_code("mon TPE affiche 41 depuis ce matin") == "41"
    assert extract_error_code("mon terminal indique 43 et bloque tout") == "43"


def test_detect_language_franco():
    assert detect_language("TPE dyali ma fihch reseau") == "franco"


def test_detect_language_arabic():
    assert detect_language("جهازي معطل ولا يعمل") == "ar"


def test_detect_language_french_default():
    assert detect_language("mon terminal ne fonctionne plus") == "fr"


def test_critical_response_is_never_empty_and_language_aware():
    for lang in ["fr", "ar", "darija", "franco", "en"]:
        msg = get_critical_response("97", lang)
        assert msg and len(msg) > 5


def test_normalize_combines_language_and_code():
    result = normalize("code 41 sur mon TPE")
    assert result["error_code"] == "41"
    assert result["language"] == "fr"


def test_detect_language_franco_real_world_phrasing():
    """Message reellement observe en test manuel — variantes d'orthographe
    latine du darija (muchkil/baghi/ych3l) absentes de la liste initiale de
    mots-cles, ce qui faisait retomber la detection sur "fr" par defaut."""
    assert detect_language("3ndi muchkil f tpe tfa mb9ach baghi ych3l") == "franco"


def test_detect_language_darija_written_in_arabic_script():
    """Message reellement observe en test manuel : darija en alphabet arabe
    SANS mot-cle latin (donc _FRANCO_WORDS ne matche pas) etait classee "ar"
    (arabe standard) au lieu de "darija" — le LLM repondait alors en arabe
    litteral formel au lieu de darija. _DARIJA_ARABIC_WORDS_RE corrige ça
    via des mots specifiquement darija ("ديال", "شنو", "خاصني"...)."""
    assert detect_language("سلام، التيبي ديالي ما خدامش، شنو خاصني نديير؟") == "darija"


def test_detect_language_standard_arabic_without_darija_markers_stays_ar():
    """Contrôle : un texte arabe sans marqueur darija reste classé 'ar' —
    on ne veut pas sur-classer tout l'arabe en darija non plus."""
    assert detect_language("من فضلك قم بتفعيل الجهاز الطرفي للدفع الإلكتروني") == "ar"


def test_is_bare_greeting_true_for_common_greetings():
    for greeting in ["salam", "Salam!", "salut", "bonjour", "hi", "hello", "hey", "cc", "coucou"]:
        assert is_bare_greeting(greeting), greeting


def test_is_bare_greeting_false_for_substantive_messages():
    assert not is_bare_greeting("salam, mon TPE ne fonctionne plus")
    assert not is_bare_greeting("3ndi muchkil f tpe tfa mb9ach baghi ych3l")
    assert not is_bare_greeting("bonjour, j'ai un problème")


def test_is_resolution_confirmation_true_for_real_examples():
    """Exemples reellement observes en test manuel."""
    for msg in ["oui merci", "nn c bon merci", "merci", "c'est bon ça marche", "safi chokrane", "thanks it works"]:
        assert is_resolution_confirmation(msg), msg


def test_is_resolution_confirmation_false_for_negation():
    assert not is_resolution_confirmation("non ça ne marche toujours pas")
    assert not is_resolution_confirmation("merci mais c'est pas encore résolu")


def test_is_resolution_confirmation_false_for_questions():
    assert not is_resolution_confirmation("merci, et pour le papier ça marche comment ?")


def test_is_resolution_confirmation_false_for_long_messages_mentioning_merci_in_passing():
    assert not is_resolution_confirmation(
        "merci de m'expliquer mais mon TPE affiche toujours le meme ecran noir depuis ce matin"
    )


def test_is_resolution_confirmation_false_for_unrelated_messages():
    assert not is_resolution_confirmation("mon TPE ne s'allume plus")


def test_is_resolution_confirmation_true_regardless_of_apostrophe_typing():
    """Observé en réel (revue de session) : "Oui c'est bon merci maintenant
    il est fonctionnel." (8 mots avec l'apostrophe de "c'est") passait,
    mais la même phrase sans apostrophe ("c est" au lieu de "c'est" — très
    courant en frappe mobile) devient 9 mots ("c"/"est" comptés séparément)
    et ne passait plus — bascule silencieuse sur une variation
    orthographique triviale. Devenu critique depuis que ce signal sert de
    dernier filet contre un ticket halluciné par le LLM sur une
    confirmation de résolution (voir nodes.py::decide_and_respond_node)."""
    with_apostrophe = "Oui c'est bon merci maintenant il est fonctionnel."
    without_apostrophe = "Oui c est bon merci maintenant il est fonctionnel."
    assert is_resolution_confirmation(with_apostrophe)
    assert is_resolution_confirmation(without_apostrophe)


def test_is_offtopic_true_for_real_examples():
    """Observe en reel : "c'est quoi le prix d'un iPhone 15" a fini par
    creer un VRAI ticket back-office, le LLM l'ayant traite comme une
    demande directe legitime — voir orchestrator.py::is_offtopic."""
    assert is_offtopic("c'est quoi le prix d'un iPhone 15")
    assert is_offtopic("prix iphone 15 pro max en maroc")
    assert is_offtopic("il fait quel temps aujourd'hui, la météo est bonne ?")
    assert is_offtopic("c'est quoi le prix d'un Samsung Galaxy S24")


def test_is_offtopic_false_for_tpe_messages():
    assert not is_offtopic("mon TPE ne s'allume plus")
    assert not is_offtopic("il me faut un rouleau de papier")
    assert not is_offtopic("j'ai le code erreur 9019")
    assert not is_offtopic("bonjour, ça ne marche pas")


def test_is_offtopic_false_when_tpe_context_present_despite_marker():
    """Un commercant qui mentionne un TPE explicitement, meme dans une
    phrase contenant un mot-cle hors-sujet, ne doit pas etre bloque a tort."""
    assert not is_offtopic("mon iPhone sert de TPE, il affiche une erreur")
