from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "Chapitre_IA_Agent_Conversationnel_PFE.docx"

BLUE = "123B67"
CYAN = "00A6A6"
PALE = "EAF3F8"
LIGHT = "F5F7FA"
TEXT = RGBColor(31, 41, 55)
MUTED = RGBColor(84, 101, 120)


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def margins(cell, top=70, start=90, bottom=70, end=90):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcMar = tcPr.first_child_found_in("w:tcMar")
    if tcMar is None:
        tcMar = OxmlElement("w:tcMar")
        tcPr.append(tcMar)
    for tag, val in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tcMar.find(qn(f"w:{tag}"))
        if node is None:
            node = OxmlElement(f"w:{tag}")
            tcMar.append(node)
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("Page ")
    run.font.size = Pt(9)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    paragraph._p.append(fld)


def add_kicker(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text.upper())
    r.bold = True
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(0, 166, 166)
    r.font.letter_spacing = Pt(0.6)


def add_h1(doc, text):
    p = doc.add_paragraph(style="Heading 1")
    p.add_run(text)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph(style="Heading 2")
    p.add_run(text)
    return p


def body(doc, text, after=5):
    p = doc.add_paragraph(text)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.06
    return p


def bullet(doc, lead, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(lead)
    r.bold = True
    p.add_run(text)
    return p


def callout(doc, title, text):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    cell = table.cell(0, 0)
    cell.width = Inches(6.35)
    shade(cell, PALE)
    margins(cell, 100, 130, 100, 130)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(title + " — ")
    r.bold = True
    r.font.color.rgb = RGBColor(18, 59, 103)
    p.add_run(text)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def page_break(doc):
    doc.add_page_break()


def set_cell_text(cell, text, bold=False, color=None, size=8.3):
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run(str(text))
    r.bold = bold
    r.font.size = Pt(size)
    if color:
        r.font.color.rgb = RGBColor(*color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    margins(cell, 45, 50, 45, 50)


def add_table(doc, headers, rows, widths, font_size=8.2):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = "Table Grid"
    hdr = table.rows[0]
    set_repeat_table_header(hdr)
    for idx, text in enumerate(headers):
        hdr.cells[idx].width = Inches(widths[idx])
        shade(hdr.cells[idx], BLUE)
        set_cell_text(hdr.cells[idx], text, True, (255, 255, 255), font_size)
    for ridx, row in enumerate(rows):
        cells = table.add_row().cells
        for idx, text in enumerate(row):
            cells[idx].width = Inches(widths[idx])
            if ridx % 2:
                shade(cells[idx], LIGHT)
            set_cell_text(cells[idx], text, idx == 0, None, font_size)
    return table


doc = Document()
sec = doc.sections[0]
sec.page_width = Inches(8.5)
sec.page_height = Inches(11)
sec.top_margin = Inches(0.62)
sec.bottom_margin = Inches(0.58)
sec.left_margin = Inches(0.78)
sec.right_margin = Inches(0.78)
sec.header_distance = Inches(0.25)
sec.footer_distance = Inches(0.25)

styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(9.7)
normal.font.color.rgb = TEXT
normal.paragraph_format.space_after = Pt(4)

for style_name, size, color, before, after in (
    ("Heading 1", 18, BLUE, 0, 9),
    ("Heading 2", 12.5, BLUE, 7, 3),
):
    st = styles[style_name]
    st.font.name = "Calibri"
    st.font.size = Pt(size)
    st.font.bold = True
    st.font.color.rgb = RGBColor.from_string(color)
    st.paragraph_format.space_before = Pt(before)
    st.paragraph_format.space_after = Pt(after)
    st.paragraph_format.keep_with_next = True

styles["List Bullet"].font.name = "Calibri"
styles["List Bullet"].font.size = Pt(9.4)

header = sec.header.paragraphs[0]
header.text = "PFE  ·  CONCEPTION D’UN AGENT DE SUPPORT TPE"
header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
header.runs[0].font.size = Pt(8.5)
header.runs[0].font.bold = True
header.runs[0].font.color.rgb = MUTED
add_page_number(sec.footer.paragraphs[0])

# PAGE 1 — architecture
add_kicker(doc, "Chapitre — Intelligence artificielle")
title = doc.add_paragraph()
title.paragraph_format.space_after = Pt(4)
r = title.add_run("Conception de l’agent conversationnel intelligent")
r.bold = True
r.font.size = Pt(22)
r.font.color.rgb = RGBColor(18, 59, 103)
sub = doc.add_paragraph("Architecture agentique, fonctionnement multimodal et principes de sûreté")
sub.paragraph_format.space_after = Pt(10)
sub.runs[0].italic = True
sub.runs[0].font.size = Pt(10.5)
sub.runs[0].font.color.rgb = MUTED

add_h2(doc, "1. Objectif et périmètre fonctionnel")
body(doc, "Lana Assist est un agent conversationnel spécialisé dans l’assistance aux commerçants pour les services d’encaissement : terminaux TPE physiques (autonomes, 4G, Wi-Fi, Ethernet, SoftPOS et QR), encaissement e-commerce et affiliation combinant ces deux canaux. Son objectif n’est pas de produire une réponse générale, mais de qualifier l’incident, exploiter les données disponibles, proposer un diagnostic guidé et créer une réclamation uniquement lorsque les conditions métier sont satisfaites.")
body(doc, "Le système adopte une approche agentique contrôlée. Le modèle de langage participe à la compréhension et à la décision, tandis que les actions sensibles restent gouvernées par des règles déterministes. Cette séparation limite les hallucinations et empêche qu’une formulation persuasive, un contenu hors périmètre ou une image non liée à un TPE déclenche une opération métier.")

add_h2(doc, "2. Architecture logique")
callout(doc, "Chaîne principale", "Interface Angular → API Spring Boot → garde-fous déterministes → graphe LangGraph → classification et RAG → décision Qwen → réponse ou outil métier → persistance et traçabilité.")
bullet(doc, "Canal d’entrée : ", "texte, audio ou image, associés au commerçant, au point de vente et au terminal sélectionné.")
bullet(doc, "Orchestration : ", "LangGraph maintient l’état de la conversation et enchaîne les nœuds de normalisation, classification, recherche, décision, confirmation et escalade.")
bullet(doc, "Couche IA : ", "classifieur multilingue, Qdrant pour la recherche vectorielle, Qwen pour la décision et la reformulation, Whisper pour l’audio, Gemma pour la vision et Tesseract pour l’OCR.")
bullet(doc, "Couche métier : ", "Spring Boot expose les données du commerçant et réalise les actions autorisées ; Redis conserve l’état court de la session.")

add_h2(doc, "3. Gouvernance des décisions")
body(doc, "Avant tout appel au modèle, une barrière de périmètre distingue une demande support d’un sujet général. Une demande hors sujet reçoit un refus bref, la session est clôturée et aucune création de ticket n’est possible. La même règle s’applique aux images manifestement étrangères à un terminal. Pour une demande valide, le ticket exige des éléments minimaux : terminal ou canal concerné, symptôme, vérifications réalisées et confirmation explicite de l’utilisateur. Le modèle propose donc une action ; le backend vérifie ensuite les préconditions et conserve la décision finale.")
callout(doc, "Propriété de sûreté", "Un ticket ne peut être créé ni pour un contenu hors périmètre, ni à partir d’un code OCR non confirmé, ni avant collecte des informations obligatoires.")

page_break(doc)

# PAGE 2 — pipeline, RAG, multimodal
add_kicker(doc, "Fonctionnement")
add_h1(doc, "Pipeline conversationnel, RAG et données")

add_h2(doc, "1. Déroulement d’une requête")
for i, (lead, text) in enumerate([
    ("Réception et normalisation", "détection de langue, nettoyage des variantes FR/AR/Darija et rattachement au contexte commerçant."),
    ("Contrôle du périmètre", "classification TPE, e-commerce, affiliation ou hors sujet ; les cas non pertinents ferment immédiatement la session."),
    ("Qualification", "identification de l’intention, du type d’encaissement, du terminal et de la criticité ; une question ciblée est posée si une information manque."),
    ("Recherche documentaire", "construction d’une requête, recherche sémantique dans Qdrant, puis sélection des passages les plus proches."),
    ("Décision agentique", "Qwen 2.5 3B choisit entre réponse guidée, demande de précision, appel d’outil ou escalade."),
    ("Validation métier", "contrôle des préconditions, exécution éventuelle de l’outil, journalisation et restitution d’une réponse concise."),
], 1):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Inches(0.12)
    r = p.add_run(f"{i}. {lead}. ")
    r.bold = True
    r.font.color.rgb = RGBColor(18, 59, 103)
    p.add_run(text)

add_h2(doc, "2. RAG et base documentaire")
body(doc, "Le RAG (Retrieval-Augmented Generation) ancre la réponse dans la documentation technique au lieu de demander au modèle de mémoriser les procédures. La base actuelle contient 39 documents indexés dans Qdrant. Chaque document est découpé en segments, transformé en vecteur par un modèle Sentence-Transformers, puis enrichi de métadonnées telles que la famille de terminal, le canal, la langue et le type d’incident. À l’exécution, la similarité vectorielle fournit les passages les plus pertinents au modèle avec l’instruction de ne pas dépasser les éléments disponibles.")
callout(doc, "Résultat retrieval", "Sur 14 requêtes annotées, Recall@3 = 100 % et MRR = 100 %. Ce résultat valide le pipeline sur le corpus courant, mais l’échantillon reste trop petit pour conclure à une généralisation industrielle.")

add_h2(doc, "3. Traitement multimodal")
add_table(doc,
    ["Entrée", "Composant", "Traitement et contrôle"],
    [
        ["Texte", "Qwen + RAG", "Compréhension FR/AR/Darija, décision outillée et réponse fondée sur les passages récupérés."],
        ["Audio", "Whisper Small", "Transcription locale, conservation des codes et reprise par le pipeline textuel."],
        ["Image TPE", "Gemma 3 4B", "Vérifie la présence d’un terminal et distingue écran noir, allumé ou message visible."],
        ["Code écran", "Tesseract OCR", "Extraction du code ; une confirmation exacte de l’utilisateur est obligatoire avant action."],
        ["Image hors TPE", "Double garde", "Rejet déterministe + vision ; clôture de session sans ticket."],
    ], [0.75, 1.15, 4.45], 8.5)

add_h2(doc, "4. Données et traçabilité")
body(doc, "Les jeux d’évaluation séparent développement et validation. Sorties brutes, latences, décisions d’outil et consommation mémoire sont conservées pour l’audit. Les données métier sont limitées au besoin ; secrets et informations de paiement sont exclus des prompts et de la base vectorielle.")

page_break(doc)

# PAGE 3 — benchmarking
add_kicker(doc, "Validation expérimentale")
add_h1(doc, "Benchmarking des modèles et des outils")

add_h2(doc, "1. Protocole d’évaluation")
body(doc, "Les modèles sont comparés avec les mêmes scénarios, paramètres de génération et machine cible. Pour le choix principal, Qwen 2.5 3B et 7B ont chacun exécuté 240 générations, soit 30 répétitions par scénario. Le protocole mesure la décision correcte, le tool-calling réel, les tickets prématurés ou manqués, les marqueurs d’invention, la latence P50/P95, le débit en tokens/s et la VRAM. Les outils sont simulés : aucun test ne crée de vrai ticket.")

add_table(doc,
    ["Modèle texte", "N", "Acc.", "Tool", "Prém.", "Manq.", "P95", "tok/s", "VRAM"],
    [
        ["Qwen 2.5 3B", "240", "75,42 %", "100 %", "0 %", "0 %", "889 ms", "90,16", "2,16 Go"],
        ["Qwen 2.5 7B", "240", "75,00 %", "84,44 %", "24 %", "15,56 %", "2 497 ms", "47,89", "4,74 Go"],
        ["Llama 3.1 8B", "40", "52,50 %", "100 %", "76 %", "0 %", "1 630 ms", "53,95", "5,26 Go"],
        ["Mistral Nemo", "40", "50,00 %", "0 %", "0 %", "100 %", "3 456 ms", "38,14", "7,48 Go"],
    ], [1.15, 0.35, 0.63, 0.58, 0.58, 0.62, 0.70, 0.55, 0.67], 7.7)
body(doc, "Qwen 2.5 3B est retenu : il combine la meilleure exactitude observée, un tool-calling complet, aucun ticket prématuré ou manqué et le meilleur compromis latence–débit–mémoire. Les résultats Llama et Mistral constituent une qualification exploratoire, car leur nombre d’exécutions est inférieur à celui des deux variantes Qwen.", 7)

add_h2(doc, "2. Langues, vision, OCR et audio")
add_table(doc,
    ["Catégorie", "Candidat retenu", "Mesure principale", "Performance", "Lecture"],
    [
        ["Darija", "Qwen 7B", "Termes / script", "65,17 % / 95,67 %", "Meilleur des 3 modèles sur 600 sorties."],
        ["Vision", "Gemma 3 4B + garde", "Accuracy / macro-F1", "95,45 % / ≈95,44 %", "FAR 8,33 % ; un smartphone accepté à tort."],
        ["OCR", "Tesseract", "Exact / F1", "74,07 % / 80,00 %", "27 images synthétiques ; précision 100 %."],
        ["Audio", "Whisper Small", "WER / codes", "43,75 % / 75 %", "Mieux que Base ; P95 625 ms."],
        ["Périmètre", "Double garde", "Accuracy / FAR", "100 % / 0 %", "22 cas seulement ; à élargir."],
        ["RAG", "Qdrant", "Recall@3 / MRR", "100 % / 100 %", "14 requêtes annotées ; corpus réduit."],
    ], [0.75, 1.15, 1.10, 1.15, 2.10], 8.0)

add_h2(doc, "3. Métriques retenues")
body(doc, "Accuracy, précision, rappel et macro-F1 mesurent la qualité globale et équilibrent les classes. Le FAR suit les contenus hors périmètre acceptés ; le FRR suit les demandes légitimes rejetées. La faithfulness évalue l’alignement aux sources RAG. P50, P95, TTFT, tokens/s, RAM et VRAM quantifient l’exploitabilité. Enfin, les taux de tool-call, ticket prématuré et ticket manqué mesurent directement le risque métier, plus important qu’une simple similarité textuelle.")

page_break(doc)

# PAGE 4 — interpretation and limits
add_kicker(doc, "Synthèse")
add_h1(doc, "Évaluation globale et limites")

add_h2(doc, "Lecture des résultats")
body(doc, "L’évaluation montre que l’architecture hybride est plus robuste qu’un chatbot reposant uniquement sur un grand modèle. Les règles déterministes prennent en charge les invariants de sécurité, le RAG fournit la connaissance technique et les modèles spécialisés traitent chaque modalité. Le choix d’un modèle plus petit pour la décision principale est cohérent : Qwen 2.5 3B est environ deux fois plus rapide que la variante 7B dans cette campagne, utilise moins de la moitié de sa VRAM et évite les tickets prématurés observés avec le 7B.")
body(doc, "Les tests fonctionnels confirment le comportement critique attendu : une demande de brunch ou une image de chien produit une réponse hors périmètre, session_closed=true et ticket=null ; tout message suivant reste bloqué. Pour une image valide, le code extrait par Tesseract doit être confirmé avant d’influencer le diagnostic ou la réclamation.")

add_h2(doc, "Limites scientifiques")
bullet(doc, "Taille des corpus : ", "22 cas de périmètre, 14 requêtes RAG et 27 images OCR ne suffisent pas pour estimer précisément la performance en production.")
bullet(doc, "Comparabilité : ", "Llama et Mistral ont 40 générations chacun, contre 240 pour chaque Qwen ; la comparaison doit être présentée comme exploratoire.")
bullet(doc, "Données synthétiques : ", "l’OCR et une partie de la vision doivent être complétés par des photographies réelles : reflets, flou, faible lumière, angles et écrans endommagés.")
bullet(doc, "Audio marocain : ", "le WER reste élevé ; davantage de voix, accents, bruits de commerce et codes alphanumériques sont nécessaires.")
bullet(doc, "Contexte métier : ", "la base de 39 documents doit être versionnée, dédupliquée et enrichie avec les procédures e-commerce et les variantes de TPE réellement déployées.")

add_h2(doc, "Plan de consolidation")
add_table(doc,
    ["Priorité", "Action", "Critère de sortie"],
    [
        ["P0", "Conserver les garde-fous hors sujet, image non-TPE et confirmation OCR dans le backend.", "0 ticket créé sur les campagnes adversariales."],
        ["P1", "Porter chaque classe critique à ≥100 exemples réels et équilibrés.", "IC documentés ; macro-F1, FAR et FRR stables."],
        ["P1", "Étendre le corpus RAG et tester les documents absents, contradictoires ou obsolètes.", "Recall@3 ≥95 % et réponses citées fidèlement."],
        ["P1", "Rejouer Llama et Mistral avec 30 répétitions par scénario.", "Comparaison strictement symétrique et reproductible."],
        ["P2", "Mettre en place une non-régression continue texte, image, audio et sécurité.", "Seuils bloquants avant déploiement."],
    ], [0.55, 3.90, 1.80], 8.25)

add_h2(doc, "Conclusion")
body(doc, "Le projet aboutit à un agent conversationnel multimodal et agentique, mais encadré : l’IA comprend et propose, les règles métier autorisent et exécutent. Les benchmarks justifient Qwen 2.5 3B pour la décision, Qwen 7B pour la Darija, Gemma 3 4B pour la vision, Tesseract pour l’OCR confirmé, Whisper Small pour l’audio et Qdrant pour le RAG. Ces choix reposent sur des métriques fonctionnelles, de sûreté et de ressources, avec des limites d’échantillonnage clairement déclarées.")

note = doc.add_paragraph()
note.paragraph_format.space_before = Pt(5)
note.paragraph_format.space_after = Pt(0)
rr = note.add_run("Source : campagnes expérimentales locales de Lana Assist, état consolidé au 17 août 2026.")
rr.italic = True
rr.font.size = Pt(8.2)
rr.font.color.rgb = MUTED

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print(OUT)
