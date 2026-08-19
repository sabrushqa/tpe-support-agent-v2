"""
TPE Knowledge Base — documents enrichis pour RAG.
Chaque document a un id, des métadonnées et du texte multilingue indexable.
"""

KB_DOCS: list[dict] = [
    # ── Codes erreur transaction ───────────────────────────────────────────────
    {
        "id": "err_51", "type": "error", "code": "51", "intent": "transaction",
        "tags": ["provision", "solde", "fonds", "carte"],
        "text": (
            "Erreur 51 — Provision insuffisante. La carte client n'a pas assez de solde. "
            "Solution : demander au client une autre carte ou de vérifier son solde bancaire. "
            "Aucune intervention technique sur le TPE nécessaire. "
            "Error 51 insufficient funds customer card no balance. "
            "كود 51 رصيد الكارطة ناقص — قول للعميل يستعمل كارطة أخرى. "
            "code 51 rçid lkarta na9s — 9ol l client ydiru carte okhra."
        ),
        "fix_fr": "Demandez au client d'utiliser une autre carte ou de vérifier son solde.",
        "fix_franco": "9ol l client ydiru carte okhra wla ychef rçido.",
        "fix_darija": "قول للعميل يستعمل كارطة أخرى أو يشوف رصيده.",
        "fix_ar": "اطلب من العميل استخدام بطاقة أخرى أو التحقق من الرصيد.",
        "fix_en": "Ask the customer to use a different card or check their bank balance.",
        "can_self_fix": True, "needs_ticket": False, "priority": "low",
    },
    {
        "id": "err_54", "type": "error", "code": "54", "intent": "transaction",
        "tags": ["expirée", "date", "validité", "carte expirée"],
        "text": (
            "Erreur 54 — Carte expirée. La date de validité de la carte est dépassée. "
            "Solution : demander une carte valide. "
            "Error 54 expired card date validity. "
            "كود 54 كارطة منتهية الصلاحية. "
            "code 54 lkarta mdate."
        ),
        "fix_fr": "La carte est expirée. Demandez au client une carte valide.",
        "fix_franco": "Lkarta mdate — 9ol l client yjib carte valide okhra.",
        "fix_darija": "الكارطة منتهية — قول للعميل يجيب كارطة أخرى صالحة.",
        "fix_ar": "البطاقة منتهية الصلاحية. اطلب من العميل بطاقة أخرى.",
        "fix_en": "Card is expired. Ask the customer for a valid card.",
        "can_self_fix": True, "needs_ticket": False, "priority": "low",
    },
    {
        "id": "err_55", "type": "error", "code": "55", "intent": "transaction",
        "tags": ["pin", "code secret", "mot de passe", "code incorrect"],
        "text": (
            "Erreur 55 — Code PIN incorrect. Le client a saisi un mauvais code secret. "
            "3 tentatives maximum avant blocage de la carte. "
            "Error 55 wrong PIN code incorrect. "
            "كود 55 كود PIN غلط — 3 محاولات قبل الحجب. "
            "code 55 code PIN ghalt — 3 mrat maximum."
        ),
        "fix_fr": "Le client a saisi un mauvais PIN. Il peut réessayer (3 tentatives max avant blocage).",
        "fix_franco": "Client dkhel PIN ghalt — y9der y3awd 3 mrat f l9sa.",
        "fix_darija": "العميل دخل PIN غلط — يقدر يعاود 3 مرات ماكسيموم.",
        "fix_ar": "رمز PIN خاطئ. يمكن المحاولة مرة أخرى (3 مرات كحد أقصى).",
        "fix_en": "Wrong PIN. Customer can retry up to 3 times before card is blocked.",
        "can_self_fix": True, "needs_ticket": False, "priority": "low",
    },
    {
        "id": "err_57", "type": "error", "code": "57", "intent": "transaction",
        "tags": ["non autorisé", "type transaction", "refusé banque"],
        "text": (
            "Erreur 57 — Transaction non autorisée par la banque. "
            "Solution : redémarrer le TPE (bouton ON/OFF 10 secondes). "
            "Vérifier si la carte supporte ce type de paiement. "
            "Error 57 transaction not authorized bank refused. "
            "كود 57 معاملة غير مسموح بها — أعد تشغيل الجهاز. "
            "code 57 transaction ma9blatsh — 3id tshghil TPE."
        ),
        "fix_fr": "Redémarrer le TPE (ON/OFF 10 sec). Si persistant, vérifier si la carte supporte ce paiement.",
        "fix_franco": "3id tshghil TPE (ON/OFF 10 secondes). Ila bqa, chek wash lkarta katsupport had naw3 d paiement.",
        "fix_darija": "عيد تشغيل التيبي (ON/OFF 10 ثواني). إلا بقى، شوف واش الكارطة كتسوپورت هاد الدفع.",
        "fix_ar": "أعد تشغيل الجهاز 10 ثوانٍ. إذا استمر، تحقق من نوع البطاقة.",
        "fix_en": "Restart TPE (hold ON/OFF 10 sec). If persists, verify card supports this payment type.",
        "can_self_fix": True, "needs_ticket": True, "priority": "high",
    },
    {
        "id": "err_62", "type": "error", "code": "62", "intent": "transaction",
        "tags": ["restreinte", "restricted", "opération interdite"],
        "text": (
            "Erreur 62 — Carte restreinte. Ce type d'opération n'est pas permis pour cette carte. "
            "Error 62 restricted card operation not allowed. "
            "كود 62 كارطة محدودة — العملية ممنوعة. "
            "code 62 lkarta mr9oba — had l3amaliya mamno3a."
        ),
        "fix_fr": "Cette carte ne permet pas ce type d'opération. Utiliser une autre carte.",
        "fix_franco": "Had lkarta ma9adarch tdir had l3amaliya — 9ol l client ydiru carte okhra.",
        "fix_darija": "هاد الكارطة ما تقدرش تدير هاد العملية — اطلب كارطة أخرى.",
        "fix_ar": "البطاقة مقيدة لهذا النوع من المعاملات. استخدم بطاقة أخرى.",
        "fix_en": "Card restricted for this operation type. Ask customer to use another card.",
        "can_self_fix": True, "needs_ticket": False, "priority": "low",
    },
    {
        "id": "err_75", "type": "error", "code": "75", "intent": "transaction",
        "tags": ["pin bloqué", "tentatives dépassées", "carte bloquée"],
        "text": (
            "Erreur 75 — Nombre de tentatives PIN dépassé. Carte bloquée. "
            "Le client doit contacter sa banque pour débloquer. "
            "Error 75 PIN tries exceeded card blocked. "
            "كود 75 عدد المحاولات تجاوز الحد — الكارطة محجوبة. "
            "code 75 lkarta m7jouba — 3ddt lmo7awlat tajawzat l7ad."
        ),
        "fix_fr": "La carte est bloquée (trop de tentatives PIN). Le client doit appeler sa banque.",
        "fix_franco": "Lkarta m7jouba — client khasso yttsawar m3a banki dyalo.",
        "fix_darija": "الكارطة محجوبة — العميل خاصه يتصل بالبنك ديالو.",
        "fix_ar": "البطاقة محجوبة بسبب تجاوز عدد المحاولات. يجب الاتصال بالبنك.",
        "fix_en": "Card blocked (too many PIN attempts). Customer must contact their bank.",
        "can_self_fix": False, "needs_ticket": False, "priority": "medium",
    },
    {
        "id": "err_91", "type": "error", "code": "91", "intent": "connectivity",
        "tags": ["serveur bancaire", "inaccessible", "déconnexion", "réseau"],
        "text": (
            "Erreur 91 — Serveur bancaire inaccessible / émetteur non joignable. "
            "Problème de connexion entre le TPE et les serveurs de paiement. "
            "Étapes : 1. Redémarrer le TPE. 2. Vérifier la connexion SIM/WiFi. "
            "3. Tester avec un autre réseau. "
            "Error 91 bank server unreachable payment server connection problem. "
            "كود 91 السيرفور البنكي ما كاينش — مشكل في الاتصال. "
            "code 91 serveur ma kaynch — mochkil f connexion."
        ),
        "fix_fr": "1. Redémarrer le TPE (ON/OFF 10 sec).\n2. Vérifier la connexion réseau.\n3. Tester sur réseau mobile personnel.\n4. Si persiste → ticket technicien.",
        "fix_franco": "1. 3id tshghil TPE.\n2. Chek connexion réseau.\n3. Jrb m3a réseau mobile dyalek.\n4. Ila bqa → ticket.",
        "fix_darija": "1. عيد تشغيل التيبي.\n2. شوف الاتصال.\n3. جرب بشبكة تيليفونك.\n4. إلا بقى → تيكي.",
        "fix_ar": "1. أعد تشغيل الجهاز.\n2. تحقق من الاتصال بالشبكة.\n3. جرب شبكة الهاتف الشخصي.\n4. إذا استمر → تذكرة.",
        "fix_en": "1. Restart TPE.\n2. Check network connection.\n3. Try personal mobile network.\n4. If persists → create ticket.",
        "can_self_fix": True, "needs_ticket": True, "priority": "critical",
    },
    {
        "id": "err_96", "type": "error", "code": "96", "intent": "connectivity",
        "tags": ["communication", "serveur", "timeout", "connexion perdue"],
        "text": (
            "Erreur 96 — Perte de communication avec le serveur bancaire. "
            "Le TPE n'arrive pas à joindre le réseau de paiement. "
            "Étapes : 1. Redémarrer le TPE. 2. Vérifier SIM/4G ou WiFi. "
            "3. Rapprocher le TPE du routeur ou zone réseau. "
            "Error 96 communication lost bank server network timeout payment. "
            "كود 96 انقطاع الاتصال بالسيرفور البنكي — SIM أو WiFi. "
            "code 96 lkhata d connexion m3a serveur — SIM wla WiFi makaynch."
        ),
        "fix_fr": "1. Redémarrer le TPE (10 sec).\n2. Vérifier signal SIM/4G ou WiFi.\n3. Réinsérer la carte SIM.\n4. Rapprocher du routeur si WiFi.\n5. Si persiste → ticket prioritaire.",
        "fix_franco": "1. 3id tshghil TPE.\n2. Chek réseau SIM/4G wla WiFi.\n3. Nzal w 3awd dir SIM.\n4. Qrb TPE m3a routeur.\n5. Ila bqa → ticket.",
        "fix_darija": "1. عيد تشغيل التيبي.\n2. شوف الشبكة SIM/4G أو WiFi.\n3. نزل ودير SIM من جديد.\n4. قرب التيبي من الروتور.\n5. إلا بقى → تيكي.",
        "fix_ar": "1. أعد تشغيل الجهاز.\n2. تحقق من إشارة SIM/4G أو WiFi.\n3. أعد إدخال شريحة SIM.\n4. اقترب من الراوتر.\n5. إذا استمر → تذكرة عاجلة.",
        "fix_en": "1. Restart TPE (10 sec).\n2. Check SIM/4G or WiFi signal.\n3. Reinsert SIM card.\n4. Move closer to router.\n5. If persists → urgent ticket.",
        "can_self_fix": True, "needs_ticket": True, "priority": "critical",
    },
    {
        "id": "err_05", "type": "error", "code": "05", "intent": "transaction",
        "tags": ["refusé", "banque", "transaction refusée", "do not honor"],
        "text": (
            "Erreur 05 — Transaction refusée par la banque (Do Not Honor). "
            "La banque émettrice refuse la transaction sans raison spécifique. "
            "Error 05 do not honor bank declined transaction refused. "
            "كود 05 رفضت البنك المعاملة بدون سبب محدد."
        ),
        "fix_fr": "La banque refuse la transaction. Le client doit appeler sa banque pour comprendre.",
        "fix_franco": "Banque rfdat — client khasso yttsawar m3a banki dyalo.",
        "fix_darija": "البنك رفض — العميل خاصه يتصل بالبنك.",
        "fix_ar": "رفضت البنك المعاملة. يجب على العميل الاتصال ببنكه.",
        "fix_en": "Bank declined. Customer must call their bank to understand the reason.",
        "can_self_fix": False, "needs_ticket": False, "priority": "medium",
    },
    {
        "id": "err_14", "type": "error", "code": "14", "intent": "transaction",
        "tags": ["numéro carte invalide", "carte invalide", "PAN incorrect"],
        "text": (
            "Erreur 14 — Numéro de carte invalide (PAN incorrect). "
            "La carte est endommagée ou la piste magnétique est défectueuse. "
            "Error 14 invalid card number PAN magnetic stripe damaged. "
            "كود 14 رقم الكارطة غير صحيح — كارطة تالفة."
        ),
        "fix_fr": "La carte est endommagée. Essayer de saisir le numéro manuellement ou utiliser une autre carte.",
        "fix_franco": "Lkarta mkharba — jrb dir rqm yedewi wla isti3mel carte okhra.",
        "fix_darija": "الكارطة محروقة — جرب دخل الرقم يدويا أو استعمل كارطة أخرى.",
        "fix_ar": "البطاقة تالفة. حاول إدخال الرقم يدوياً أو استخدم بطاقة أخرى.",
        "fix_en": "Card damaged (invalid PAN). Try manual entry or use another card.",
        "can_self_fix": True, "needs_ticket": False, "priority": "low",
    },
    {
        "id": "err_06", "type": "error", "code": "06", "intent": "hardware",
        "tags": ["erreur générale", "general error", "terminal interne", "panne"],
        "text": (
            "Erreur 06 — Erreur générale interne du terminal TPE. "
            "Problème interne matériel ou logiciel du terminal de paiement. "
            "Error 06 general error internal terminal failure. "
            "كود 06 خطأ عام داخلي — مشكل في الجهاز. "
            "code 06 khata 3am dakhili f jiaz — 3id start wla reset."
        ),
        "fix_fr": (
            "1. Redémarrez le TPE (ON/OFF 10 sec)\n"
            "2. Si l'erreur revient : effectuez un reset usine (ON/OFF + touche * pendant 15 sec)\n"
            "3. Si toujours présente → intervention technique nécessaire"
        ),
        "fix_franco": (
            "1. 3id tshghil TPE (ON/OFF 10 thwani)\n"
            "2. Ila rj3 l khata : dir reset (ON/OFF + * 15 thwani)\n"
            "3. Ila mzal kayn → technicien"
        ),
        "fix_darija": (
            "1. عيد تشغيل التيبي (ON/OFF 10 ثواني)\n"
            "2. إلا رجع الخطأ: دير reset بضغط ON/OFF + * 15 ثواني\n"
            "3. إلا مزال كاين → تقني"
        ),
        "fix_ar": "أعد التشغيل. إذا عاد الخطأ: reset بالضغط على ON/OFF + * لمدة 15 ثانية.",
        "fix_en": "1. Restart. 2. If error returns: reset by holding ON/OFF + * for 15 sec. 3. If still present → technician.",
        "can_self_fix": True, "needs_ticket": True, "priority": "high",
    },
    {
        "id": "err_97", "type": "alert", "code": "97", "intent": "hardware",
        "tags": ["tamper", "erreur 97", "alerte sécurité", "infrection", "manipulation", "irruption"],
        "text": (
            "Erreur 97 — Alerte de sécurité physique (tamper). "
            "Le terminal a détecté une tentative d'ouverture non autorisée ou une manipulation physique. "
            "Error 97 tamper alert security breach physical manipulation. "
            "كود 97 تنبيه أمني — الجهاز كشف تلاعبًا جسديًا. "
            "code 97 alerte infrection tamper — manipulation physique detectée."
        ),
        "fix_fr": (
            "🔴 **Alerte sécurité critique — Erreur 97** :\n\n"
            "1. **Éteignez immédiatement** le TPE\n"
            "2. **Ne tentez pas** de le réinitialiser vous-même\n"
            "3. Ce code signifie que le terminal a détecté une ouverture ou manipulation physique\n"
            "4. Le TPE est **bloqué pour raison de sécurité** (protection anti-fraude)\n"
            "5. **Contactez LanaCash immédiatement** — un technicien doit intervenir"
        ),
        "fix_franco": (
            "🔴 **Alerte sécurité — code 97** :\n\n"
            "1. **T9leb jiaz daba**\n"
            "2. Matprobtch t3id start b rasek\n"
            "3. Code 97 ka9sd jiaz chaf manipulation fizik\n"
            "4. TPE **m7jub** pour sécurité\n"
            "5. **3yyt LanaCash daba** — technicien darori"
        ),
        "fix_darija": (
            "🔴 **تنبيه أمني — كود 97** :\n\n"
            "1. **قلب الجهاز دابا**\n"
            "2. ما تحاولش تعيد تشغيله بروحك\n"
            "3. الكود 97 معناه الجهاز شاف تلاعب جسدي\n"
            "4. TPE **محجوب للأمن**\n"
            "5. **عيط على LanaCash دابا** — خاصك تقني"
        ),
        "fix_ar": (
            "🔴 **تنبيه أمني — كود 97** :\n\n"
            "1. أوقف الجهاز فورًا\n"
            "2. لا تحاول إعادة تشغيله بنفسك\n"
            "3. الكود 97 يعني اكتشاف تلاعب جسدي\n"
            "4. الجهاز مقفل لأسباب أمنية\n"
            "5. اتصل بـ LanaCash فورًا — يلزم تدخل تقني"
        ),
        "fix_en": (
            "🔴 **Security alert — Error 97** :\n\n"
            "1. Power off the TPE now\n"
            "2. Do NOT attempt to reset it yourself\n"
            "3. Error 97 means physical tampering was detected\n"
            "4. TPE is locked for security (anti-fraud protection)\n"
            "5. Contact LanaCash immediately — technician must intervene"
        ),
        "can_self_fix": False, "needs_ticket": True, "priority": "critical",
    },
    {
        "id": "err_01", "type": "error", "code": "01", "intent": "transaction",
        "tags": ["contacter émetteur", "refer issuer", "banque émettrice", "autorisation"],
        "text": (
            "Erreur 01 — Contacter l'émetteur. La banque émettrice demande un contact téléphonique. "
            "Error 01 refer to issuer call bank authorization needed. "
            "كود 01 — اتصل بالبنك المُصدر للحصول على التفويض. "
            "code 01 — 9ol l client y3yyet l banktah bash y9bel lmouamala."
        ),
        "fix_fr": (
            "La transaction nécessite une autorisation spéciale :\n"
            "1. Demandez au client de contacter sa banque par téléphone\n"
            "2. La banque peut autoriser la transaction manuellement\n"
            "3. Aucune action à faire sur le TPE"
        ),
        "fix_franco": (
            "1. 9ol l client y3yyet l banktah\n"
            "2. Banque 9ader tsmah b mouamala yedewi\n"
            "3. Matderch walo f TPE"
        ),
        "fix_darija": (
            "1. قول للعميل يعيط للبنك ديالو\n"
            "2. البنك يقدر يسمح بالمعاملة يدويا\n"
            "3. ما تدير والو فالجهاز"
        ),
        "fix_ar": "اطلب من العميل الاتصال ببنكه. البنك قد يوافق يدوياً. لا تتدخل في الجهاز.",
        "fix_en": "Ask the customer to call their bank for manual authorization. No action on TPE.",
        "can_self_fix": False, "needs_ticket": False, "priority": "medium",
    },
    {
        "id": "err_04", "type": "alert", "code": "04", "intent": "transaction",
        "tags": ["confiscation", "pick up card", "carte suspecte", "fraude", "retenir"],
        "text": (
            "Erreur 04 — Confiscation de carte demandée. La banque demande de retenir la carte (fraude suspectée). "
            "Error 04 pick up card fraud suspected confiscate. "
            "كود 04 — البنك يطلب مصادرة الكارطة (احتيال مشتبه). "
            "code 04 — banque kathdar retenir lkarta (fraude m7tammala)."
        ),
        "fix_fr": (
            "⚠️ La banque demande de retenir cette carte :\n"
            "1. Si vous vous sentez en sécurité, demandez calmement une autre carte au client\n"
            "2. Ne confrontez pas le client sur la fraude suspectée\n"
            "3. Conservez la carte si le client l'accepte\n"
            "4. Contactez votre banque acquéreur pour signalement"
        ),
        "fix_franco": (
            "⚠️ Banque kathdar retenir had lkarta :\n"
            "1. Ila anta bkher, 9ol l client b9dar yjib carte okhra\n"
            "2. Matwajehhch client 3la fraude\n"
            "3. H7el lkarta ila client 9bel\n"
            "4. 3yyt banque acquéreur"
        ),
        "fix_darija": (
            "⚠️ البنك يطلب مصادرة هاد الكارطة :\n"
            "1. إلا أنت بخير، قول للعميل يجيب كارطة أخرى\n"
            "2. ما تواجهش العميل على الاحتيال\n"
            "3. حتل الكارطة إلا العميل قبل\n"
            "4. عيط للبنك ديالك"
        ),
        "fix_ar": "البنك يطلب مصادرة البطاقة (احتيال مشتبه). اطلب بطاقة أخرى بلطف. لا تواجه العميل. اتصل بالبنك.",
        "fix_en": "Bank requests card confiscation (fraud suspected). Calmly request another card. Don't confront the customer. Report to your bank.",
        "can_self_fix": False, "needs_ticket": True, "priority": "high",
    },
    {
        "id": "err_12", "type": "error", "code": "12", "intent": "transaction",
        "tags": ["transaction invalide", "invalid transaction", "opération rejetée"],
        "text": (
            "Erreur 12 — Transaction invalide. Ce type de transaction n'est pas accepté. "
            "Error 12 invalid transaction type not supported. "
            "كود 12 — معاملة غير صالحة. "
            "code 12 — mouamala ghir ma9boula f had ljiaz."
        ),
        "fix_fr": (
            "1. Vérifiez que le montant est correct\n"
            "2. Essayez un autre type de paiement (débit/crédit/contactless)\n"
            "3. Redémarrez le TPE et réessayez\n"
            "4. Si persiste → contactez le support technique"
        ),
        "fix_franco": (
            "1. Chek montant mzyan\n"
            "2. Jrb type de paiement okhra\n"
            "3. 3id tshghil TPE w 3awd\n"
            "4. Ila bqa → support"
        ),
        "fix_darija": (
            "1. شوف واش المبلغ صحيح\n"
            "2. جرب نوع دفع آخر\n"
            "3. عيد تشغيل التيبي وعاود\n"
            "4. إلا بقى → اتصل بالدعم"
        ),
        "fix_ar": "تحقق من المبلغ. جرب نوع دفع آخر. أعد تشغيل الجهاز. إذا استمر → دعم تقني.",
        "fix_en": "Check amount is correct. Try another payment type. Restart TPE and retry. If persists → contact support.",
        "can_self_fix": True, "needs_ticket": True, "priority": "medium",
    },
    {
        "id": "err_30", "type": "error", "code": "30", "intent": "transaction",
        "tags": ["format erreur", "format error", "message invalide", "données corrompues"],
        "text": (
            "Erreur 30 — Erreur de format de message. Données de la transaction corrompues ou mal formées. "
            "Error 30 format error message malformed corrupted data. "
            "كود 30 — خطأ في صيغة الرسالة. "
            "code 30 — erreur format message — données corrompues."
        ),
        "fix_fr": (
            "1. Redémarrez le TPE (ON/OFF 10 sec)\n"
            "2. Effectuez une mise à jour du logiciel si disponible\n"
            "3. Si l'erreur persiste → ticket urgent (problème logiciel terminal)"
        ),
        "fix_franco": (
            "1. 3id tshghil TPE\n"
            "2. Dir màj logiciel ila kayna\n"
            "3. Ila bqa → ticket urgent"
        ),
        "fix_darija": (
            "1. عيد تشغيل التيبي\n"
            "2. دير تحديث برنامج إلا كاين\n"
            "3. إلا بقى → تيكي عاجل"
        ),
        "fix_ar": "أعد تشغيل الجهاز. حدّث البرنامج إن أمكن. إذا استمر → تذكرة عاجلة.",
        "fix_en": "Restart TPE. Update software if available. If persists → urgent ticket (software issue).",
        "can_self_fix": True, "needs_ticket": True, "priority": "high",
    },
    {
        "id": "err_41", "type": "alert", "code": "41", "intent": "transaction",
        "tags": ["carte perdue", "lost card", "vol", "alerte"],
        "text": (
            "Erreur 41 — Carte perdue. Cette carte a été déclarée perdue par le propriétaire. "
            "Error 41 lost card reported stolen fraud. "
            "كود 41 — الكارطة مبلغ عن ضياعها. "
            "code 41 — lkarta m3lam 3liha belli dhat."
        ),
        "fix_fr": (
            "⚠️ Cette carte a été déclarée **perdue** :\n"
            "1. N'effectuez pas la transaction\n"
            "2. Si possible, retenez la carte calmement\n"
            "3. Contactez votre banque acquéreur pour signalement\n"
            "4. Ne confrontez pas le porteur"
        ),
        "fix_franco": (
            "⚠️ Lkarta m3lam 3liha belli dhat :\n"
            "1. Matdirch mouamala\n"
            "2. Ila m9der, h7el lkarta bchwa\n"
            "3. 3yyt banque acquéreur\n"
            "4. Matwajehhch had ch-khes"
        ),
        "fix_darija": (
            "⚠️ هاد الكارطة مبلغ عنها بلي ضاعت :\n"
            "1. ما تدير المعاملة\n"
            "2. إلا تقدر، حتل الكارطة بهدوء\n"
            "3. عيط للبنك ديالك\n"
            "4. ما تواجهش الشخص"
        ),
        "fix_ar": "بطاقة مفقودة. لا تُتم المعاملة. احتجز البطاقة إن أمكن. أبلغ البنك. لا تواجه الحامل.",
        "fix_en": "Card declared lost. Do not process. Retain card if possible. Report to your bank. Don't confront the bearer.",
        "can_self_fix": False, "needs_ticket": True, "priority": "high",
    },
    {
        "id": "err_43", "type": "alert", "code": "43", "intent": "transaction",
        "tags": ["carte volée", "stolen card", "vol", "fraude"],
        "text": (
            "Erreur 43 — Carte volée. Cette carte a été déclarée volée. "
            "Error 43 stolen card fraud reported. "
            "كود 43 — الكارطة مسروقة. "
            "code 43 — lkarta msro9a — ma tprocesses hadd mouamala."
        ),
        "fix_fr": (
            "⚠️ Cette carte a été déclarée **volée** :\n"
            "1. N'effectuez pas la transaction\n"
            "2. Retenez la carte si possible (et si vous êtes en sécurité)\n"
            "3. Contactez votre banque acquéreur immédiatement\n"
            "4. Ne confrontez pas le porteur — appelez la police si nécessaire"
        ),
        "fix_franco": (
            "⚠️ Lkarta msro9a :\n"
            "1. Matdirch mouamala\n"
            "2. H7el lkarta ila mts9ar\n"
            "3. 3yyet banque acquéreur daba\n"
            "4. Matwajehhch — 3yyet police ila darori"
        ),
        "fix_darija": (
            "⚠️ هاد الكارطة مسروقة :\n"
            "1. ما تدير المعاملة\n"
            "2. حتل الكارطة إلا أمان\n"
            "3. عيط للبنك دابا\n"
            "4. ما تواجهش — عيط للشرطة إلا ضروري"
        ),
        "fix_ar": "بطاقة مسروقة. لا تُتم المعاملة. احتجز البطاقة إن كان آمناً. أبلغ البنك فوراً. لا تواجه الحامل.",
        "fix_en": "Stolen card. Do not process. Retain card if safe. Report to your bank immediately. Don't confront — call police if needed.",
        "can_self_fix": False, "needs_ticket": True, "priority": "critical",
    },
    {
        "id": "err_58", "type": "error", "code": "58", "intent": "transaction",
        "tags": ["non autorisé terminal", "not permitted terminal", "type transaction interdit"],
        "text": (
            "Erreur 58 — Transaction non autorisée pour ce terminal. "
            "Ce type d'opération n'est pas permis sur ce TPE spécifique. "
            "Error 58 transaction not permitted to terminal type. "
            "كود 58 — نوع المعاملة غير مسموح لهذا الجهاز. "
            "code 58 — had naw3 d mouamala ma masmou7ch f had jiaz."
        ),
        "fix_fr": (
            "Ce type de transaction n'est pas autorisé pour votre terminal :\n"
            "1. Vérifiez si votre contrat commerçant permet ce type de paiement\n"
            "2. Contactez votre banque acquéreur pour activer cette fonctionnalité\n"
            "3. Redémarrez le TPE et réessayez"
        ),
        "fix_franco": (
            "Had naw3 d mouamala ma msmou7ch :\n"
            "1. Chek contrat dyalek wash katsmah b had naw3 d paiement\n"
            "2. 3yyet banque acquéreur bash y3tiwek l idhn\n"
            "3. 3id tshghil TPE w 3awd"
        ),
        "fix_darija": (
            "هاد نوع المعاملة ما مسموحش فجهازك :\n"
            "1. شوف عقدك مع البنك واش كيسمح بهاد الدفع\n"
            "2. عيط للبنك ديالك باش يفعلو هاد الخاصية\n"
            "3. عيد تشغيل التيبي وعاود"
        ),
        "fix_ar": "نوع المعاملة غير مسموح. تحقق من عقدك مع البنك. اتصل بالبنك لتفعيل هذه الخاصية.",
        "fix_en": "Transaction type not permitted for your terminal. Check your merchant contract. Contact your bank to enable this feature.",
        "can_self_fix": False, "needs_ticket": True, "priority": "medium",
    },
    {
        "id": "err_76", "type": "error", "code": "76", "intent": "transaction",
        "tags": ["clé invalide", "invalid key", "cryptographie", "chiffrement"],
        "text": (
            "Erreur 76 — Clé cryptographique invalide. "
            "Le terminal a une clé de chiffrement invalide ou expirée. "
            "Error 76 invalid key cryptography encryption key expired. "
            "كود 76 — مفتاح التشفير غير صالح. "
            "code 76 — clé chiffrement invalide — khasso technicien."
        ),
        "fix_fr": (
            "🔑 Problème de clé cryptographique :\n"
            "1. Redémarrez le TPE\n"
            "2. Si l'erreur persiste : le terminal a besoin d'un rechargement de clés\n"
            "3. Contactez le support technique LanaCash — intervention requise"
        ),
        "fix_franco": (
            "🔑 Mochkil clé :\n"
            "1. 3id tshghil TPE\n"
            "2. Ila bqa : jiaz khasso ychargi clés jdad\n"
            "3. 3yyet support LanaCash — technicien darori"
        ),
        "fix_darija": (
            "🔑 مشكل المفتاح :\n"
            "1. عيد تشغيل التيبي\n"
            "2. إلا بقى : الجهاز محتاج يشحن مفاتيح جديدة\n"
            "3. عيط على دعم LanaCash — تقني ضروري"
        ),
        "fix_ar": "مشكلة في مفتاح التشفير. أعد التشغيل. إذا استمر → يلزم تحميل مفاتيح جديدة من الدعم التقني.",
        "fix_en": "Cryptographic key invalid. Restart TPE. If persists → key reload required, contact LanaCash support.",
        "can_self_fix": False, "needs_ticket": True, "priority": "critical",
    },
    {
        "id": "err_89", "type": "error", "code": "89", "intent": "transaction",
        "tags": ["PIN block invalide", "invalid PIN block", "chiffrement PIN", "clé PIN"],
        "text": (
            "Erreur 89 — Bloc PIN invalide. "
            "Problème de chiffrement du code PIN entre le TPE et la banque. "
            "Error 89 invalid PIN block encryption key. "
            "كود 89 — كتلة PIN غير صالحة — مشكل تشفير. "
            "code 89 — PIN block invalide — problème chiffrement clé."
        ),
        "fix_fr": (
            "🔑 Problème de bloc PIN :\n"
            "1. Redémarrez le TPE\n"
            "2. Si l'erreur persiste : le terminal a besoin d'une injection de clés\n"
            "3. Contactez le support LanaCash — intervention technicien nécessaire"
        ),
        "fix_franco": (
            "🔑 Mochkil PIN block :\n"
            "1. 3id tshghil TPE\n"
            "2. Ila bqa : khasso injection d clés\n"
            "3. 3yyet LanaCash — technicien darori"
        ),
        "fix_darija": (
            "🔑 مشكل PIN block :\n"
            "1. عيد تشغيل التيبي\n"
            "2. إلا بقى : خاصو injection d clés\n"
            "3. عيط على LanaCash — تقني ضروري"
        ),
        "fix_ar": "مشكلة في كتلة PIN. أعد التشغيل. إذا استمر → يلزم حقن مفاتيح من الدعم التقني.",
        "fix_en": "Invalid PIN block. Restart TPE. If persists → key injection required, contact LanaCash support.",
        "can_self_fix": False, "needs_ticket": True, "priority": "critical",
    },

    # ── Connexion SIM/4G ───────────────────────────────────────────────────────
    {
        "id": "conn_sim", "type": "connectivity", "code": None, "intent": "connectivity",
        "tags": ["SIM", "4G", "réseau mobile", "opérateur", "signal faible"],
        "text": (
            "Problème de connexion SIM/4G sur TPE. Le terminal n'arrive pas à se connecter "
            "via la carte SIM. Causes possibles : signal faible, SIM mal insérée, crédit data épuisé. "
            "SIM 4G connection problem weak signal operator. "
            "مشكل SIM/4G — إشارة ضعيفة أو SIM مش مركبة مزيان. "
            "mochkil SIM/4G — réseau dha3if wla SIM machi m7tta mzyan."
        ),
        "fix_fr": (
            "Problème SIM/4G :\n"
            "1. Vérifier que le signal opérateur est disponible (Maroc Telecom/Inwi/Orange)\n"
            "2. Retirer et réinsérer la carte SIM proprement\n"
            "3. Redémarrer le TPE (ON/OFF 10 secondes)\n"
            "4. Vérifier que le crédit data de la SIM n'est pas épuisé\n"
            "5. Tester si votre téléphone personnel capte au même endroit"
        ),
        "fix_franco": (
            "Mochkil SIM/4G :\n"
            "1. Chek wash réseau d opérateur kayn (IAM/Inwi/Orange)\n"
            "2. Nzal w 3awd dir SIM mzyan\n"
            "3. 3id tshghil TPE (ON/OFF 10 secondes)\n"
            "4. Chek wash data d SIM mazal kayna\n"
            "5. Chof wash tilifon dyalek katnqat f nfs lmkan"
        ),
        "fix_darija": (
            "مشكل SIM/4G :\n"
            "1. شوف واش شبكة الأوبيراتور كاينة (اتصالات/إنوي/أورانج)\n"
            "2. نزل وركب SIM من جديد مزيان\n"
            "3. عيد تشغيل التيبي (ON/OFF 10 ثواني)\n"
            "4. شوف واش data د SIM مازالت كاينة\n"
            "5. شوف واش تيليفونك كيشد فنفس المكان"
        ),
        "fix_ar": (
            "مشكلة SIM/4G :\n"
            "1. تحقق من وجود إشارة المشغّل\n"
            "2. أخرج وأعد إدخال الشريحة بشكل صحيح\n"
            "3. أعد تشغيل الجهاز (10 ثوانٍ)\n"
            "4. تحقق من رصيد بيانات الشريحة\n"
            "5. تحقق من إشارة هاتفك الشخصي في نفس المكان"
        ),
        "fix_en": (
            "SIM/4G issue :\n"
            "1. Check operator signal (IAM/Inwi/Orange)\n"
            "2. Remove and reinsert SIM card properly\n"
            "3. Restart TPE (hold ON/OFF 10 sec)\n"
            "4. Check SIM data credit is not exhausted\n"
            "5. Test if your personal phone has signal at the same location"
        ),
        "can_self_fix": True, "needs_ticket": True, "priority": "medium",
    },

    # ── Connexion WiFi ─────────────────────────────────────────────────────────
    {
        "id": "conn_wifi", "type": "connectivity", "code": None, "intent": "connectivity",
        "tags": ["WiFi", "wireless", "routeur", "box", "mot de passe wifi"],
        "text": (
            "Problème de connexion WiFi sur TPE. Terminal déconnecté du réseau WiFi. "
            "Causes : routeur redémarré, mot de passe changé, signal faible. "
            "WiFi connection problem router password signal weak. "
            "مشكل WiFi — راوتر أو باسووورد أو إشارة. "
            "mochkil WiFi — routeur wla password wla réseau dha3if."
        ),
        "fix_fr": (
            "Problème WiFi :\n"
            "1. Vérifier que le WiFi est activé sur le TPE (menu Paramètres)\n"
            "2. Redémarrer le routeur/box (débrancher 30 sec)\n"
            "3. Rapprocher le TPE du routeur\n"
            "4. Vérifier le mot de passe WiFi dans les paramètres TPE\n"
            "5. Oublier le réseau et se reconnecter"
        ),
        "fix_franco": (
            "Mochkil WiFi :\n"
            "1. Chek wash WiFi mfto7 f TPE (menu Paramètres)\n"
            "2. 3id tshghil routeur (fsel 30 secondes)\n"
            "3. Qrb TPE m3a routeur\n"
            "4. Chek password WiFi f paramètres TPE\n"
            "5. Nsa lmri réseau w 3awd twsl"
        ),
        "fix_darija": (
            "مشكل WiFi :\n"
            "1. شوف واش WiFi مفتوح فالتيبي (قائمة الإعدادات)\n"
            "2. عيد تشغيل الروتور (افصلو 30 ثانية)\n"
            "3. قرب التيبي من الروتور\n"
            "4. شوف الباسووورد WiFi فالإعدادات\n"
            "5. نسا الشبكة وعاود تتصل"
        ),
        "fix_ar": (
            "مشكلة WiFi :\n"
            "1. تحقق من تفعيل WiFi على الجهاز\n"
            "2. أعد تشغيل الراوتر (افصله 30 ثانية)\n"
            "3. اقترب من الراوتر\n"
            "4. تحقق من كلمة مرور WiFi في الإعدادات\n"
            "5. انسَ الشبكة وأعد الاتصال"
        ),
        "fix_en": (
            "WiFi issue :\n"
            "1. Check WiFi is enabled on TPE settings\n"
            "2. Restart router (unplug 30 sec)\n"
            "3. Move TPE closer to router\n"
            "4. Verify WiFi password in TPE settings\n"
            "5. Forget network and reconnect"
        ),
        "can_self_fix": True, "needs_ticket": True, "priority": "medium",
    },

    # ── Connexion Ethernet ─────────────────────────────────────────────────────
    {
        "id": "conn_eth", "type": "connectivity", "code": None, "intent": "connectivity",
        "tags": ["câble", "ethernet", "RJ45", "filaire"],
        "text": (
            "Problème connexion Ethernet câble RJ45 TPE. "
            "Le terminal filaire ne se connecte pas au réseau. "
            "Ethernet cable RJ45 connection problem wired network. "
            "مشكل كابل إيثرنت RJ45. "
            "mochkil cable ethernet RJ45."
        ),
        "fix_fr": (
            "Problème câble Ethernet :\n"
            "1. Vérifier que le câble est bien branché des deux côtés\n"
            "2. Vérifier les LED du port réseau (doit clignoter)\n"
            "3. Tester avec un autre câble RJ45\n"
            "4. Redémarrer le TPE et le switch réseau"
        ),
        "fix_franco": (
            "Mochkil cable ethernet :\n"
            "1. Chek cable mrbout mzyan mn juj jihat\n"
            "2. Chof LED f port réseau (khasso y7al)\n"
            "3. Jrb cable RJ45 okhra\n"
            "4. 3id tshghil TPE w switch réseau"
        ),
        "fix_darija": (
            "مشكل كابل إيثرنت :\n"
            "1. شوف واش الكابل مربوط مزيان من جهتين\n"
            "2. شوف LED فبورت الشبكة (خاصو يحال)\n"
            "3. جرب كابل RJ45 أخرى\n"
            "4. عيد تشغيل التيبي والسويتش"
        ),
        "fix_ar": (
            "مشكلة كابل Ethernet :\n"
            "1. تحقق من توصيل الكابل بشكل صحيح من الجانبين\n"
            "2. تحقق من إضاءة LED في منفذ الشبكة\n"
            "3. جرب كابلاً آخر\n"
            "4. أعد تشغيل الجهاز والسويتش"
        ),
        "fix_en": (
            "Ethernet cable issue :\n"
            "1. Check cable is firmly connected on both ends\n"
            "2. Check LED lights on network port (should blink)\n"
            "3. Try a different RJ45 cable\n"
            "4. Restart TPE and network switch"
        ),
        "can_self_fix": True, "needs_ticket": True, "priority": "medium",
    },

    # ── Problèmes matériels ────────────────────────────────────────────────────
    {
        "id": "hw_screen", "type": "hardware", "code": None, "intent": "hardware",
        "tags": ["écran noir", "écran vide", "blanc", "éteint", "ne s'allume pas"],
        "text": (
            "TPE écran noir vide éteint ne s'allume pas. "
            "Terminal mort batterie déchargée alimentation. "
            "Black screen blank dead terminal power battery. "
            "شاشة سوداء فارغة — التيبي ما يضوش. "
            "chha kahla khawiya — TPE ma kaydwich."
        ),
        "fix_fr": (
            "Écran noir :\n"
            "1. Appuyer sur le bouton ON/OFF pendant 10 secondes\n"
            "2. Brancher le chargeur et attendre 5 minutes\n"
            "3. Vérifier l'alimentation électrique (prise fonctionnelle ?)\n"
            "4. Si toujours éteint → ticket technicien (panne matérielle)"
        ),
        "fix_franco": (
            "Chha kahla :\n"
            "1. Doz 3la bouton ON/OFF 10 secondes\n"
            "2. Rkb chargeur w tsna 5 minutes\n"
            "3. Chek courant (brise kayn?)\n"
            "4. Ila bqa → ticket (3atl matériel)"
        ),
        "fix_darija": (
            "شاشة سوداء :\n"
            "1. دوز على زر ON/OFF 10 ثواني\n"
            "2. ركب الشاحن وانتظر 5 دقائق\n"
            "3. شوف واش الكوران كاين (البريزة)\n"
            "4. إلا بقى → تيكي (عطل مادي)"
        ),
        "fix_ar": (
            "الشاشة سوداء :\n"
            "1. اضغط على زر التشغيل 10 ثوانٍ\n"
            "2. اشحن الجهاز وانتظر 5 دقائق\n"
            "3. تحقق من مصدر الكهرباء\n"
            "4. إذا لم يستجب → تذكرة تقنية"
        ),
        "fix_en": (
            "Black screen :\n"
            "1. Hold ON/OFF button 10 seconds\n"
            "2. Plug charger and wait 5 minutes\n"
            "3. Check power source (outlet working?)\n"
            "4. Still off → create technician ticket"
        ),
        "can_self_fix": True, "needs_ticket": True, "priority": "high",
    },
    {
        "id": "hw_printer", "type": "hardware", "code": None, "intent": "hardware",
        "tags": ["imprimante", "ticket", "papier", "reçu", "n'imprime pas", "bourrage"],
        "text": (
            "TPE n'imprime pas de ticket reçu. Imprimante papier bourrage. "
            "Terminal printer not printing receipt paper jam. "
            "التيبي ما كيطبعش — مشكل في الطابعة أو الورق. "
            "TPE ma kaytba3ch — mochkil f printer wla papier."
        ),
        "fix_fr": (
            "Problème d'impression :\n"
            "1. Vérifier qu'il y a du papier (rouleau bien inséré, face lisse vers le bas)\n"
            "2. Ouvrir le compartiment papier, retirer et réinsérer le rouleau\n"
            "3. Imprimer un ticket de test (menu TPE)\n"
            "4. Si bourrage : retirer délicatement le papier coincé"
        ),
        "fix_franco": (
            "Mochkil impression :\n"
            "1. Chek wash kayn papier (rouleau mrkab mzyan)\n"
            "2. Ft7 compartiment papier, nzal w 3awd dir rouleau\n"
            "3. Tba3 ticket test (menu TPE)\n"
            "4. Bourrage : khrej papier bchwa"
        ),
        "fix_darija": (
            "مشكل الطباعة :\n"
            "1. شوف واش كاين ورق (اللفافة مركبة مزيان)\n"
            "2. فتح المكان ديال الورق، نزل وركب من جديد\n"
            "3. طبع تيكي اختبار (من قائمة التيبي)\n"
            "4. انسداد : أخرج الورق برفق"
        ),
        "fix_ar": (
            "مشكلة الطباعة :\n"
            "1. تحقق من وجود الورق (لفافة مدخلة صحيحاً)\n"
            "2. افتح مقصورة الورق وأعد إدخال اللفافة\n"
            "3. اطبع تذكرة اختبار من القائمة\n"
            "4. انسداد : أخرج الورق بلطف"
        ),
        "fix_en": (
            "Printer issue :\n"
            "1. Check paper roll is present and properly inserted (smooth side down)\n"
            "2. Open paper compartment, remove and reinsert roll\n"
            "3. Print a test receipt from TPE menu\n"
            "4. If jam : gently remove stuck paper"
        ),
        "can_self_fix": True, "needs_ticket": False, "priority": "low",
    },

    # ── Problèmes logiciels ────────────────────────────────────────────────────
    {
        "id": "sw_update", "type": "software", "code": None, "intent": "software",
        "tags": ["mise à jour", "update", "logiciel", "version", "freeze", "bloqué"],
        "text": (
            "TPE bloqué mise à jour logiciel freeze écran. "
            "Terminal frozen software update hang stuck. "
            "التيبي مجمود — تحديث برنامج. "
            "TPE me9ewed — màj logiciel."
        ),
        "fix_fr": (
            "Terminal bloqué / mise à jour :\n"
            "1. Patienter 5-10 minutes (certaines mises à jour sont longues)\n"
            "2. Si bloqué depuis plus de 30 min : forcer l'arrêt (ON/OFF 15 sec)\n"
            "3. Redémarrer et observer si la mise à jour reprend\n"
            "4. Si boucle de redémarrage → ticket urgent"
        ),
        "fix_franco": (
            "TPE me9ewed :\n"
            "1. Tsna 5-10 minutes (ba3d màj kat7waj wa9t)\n"
            "2. Ila me9wed +30 min : wqef b force (ON/OFF 15 secondes)\n"
            "3. 3id tshghil w chof ila màj tkml\n"
            "4. Ila kaydur f 7al9a → ticket urgent"
        ),
        "fix_darija": (
            "التيبي مجمود :\n"
            "1. انتظر 5-10 دقائق (بعض التحديثات تحتاج وقت)\n"
            "2. إلا مجمود أكثر من 30 دقيقة : وقف بالقوة (ON/OFF 15 ثانية)\n"
            "3. عيد تشغيل وشوف إلا التحديث يكمل\n"
            "4. إلا كيدور فحلقة → تيكي عاجل"
        ),
        "fix_ar": (
            "الجهاز متجمد / تحديث :\n"
            "1. انتظر 5-10 دقائق\n"
            "2. إذا استمر أكثر من 30 دق : أغلق بالقوة (15 ثانية)\n"
            "3. أعد التشغيل وراقب إتمام التحديث\n"
            "4. إذا دار في حلقة → تذكرة عاجلة"
        ),
        "fix_en": (
            "Terminal frozen / update :\n"
            "1. Wait 5-10 minutes (some updates take time)\n"
            "2. If frozen 30+ min : force off (hold ON/OFF 15 sec)\n"
            "3. Restart and check if update completes\n"
            "4. If reboot loop → urgent ticket"
        ),
        "can_self_fix": True, "needs_ticket": True, "priority": "high",
    },

    # ── Messages texte TPE (détectés par le modèle vision) ───────────────────
    {
        "id": "tamper_alert", "type": "alert", "code": None, "intent": "hardware",
        "tags": ["tamper", "infrection", "irruption", "alerte", "sécurité", "sabotage", "fraude"],
        "text": (
            "ALERTE INFRECTION ALERTE IRRUPTION tamper alert security breach TPE terminal paiement. "
            "Le terminal détecte une tentative de manipulation physique ou une ouverture non autorisée du boîtier. "
            "Alert irruption alerte infrection tamper detected security violation. "
            "Ingenico Verifone PAX tamper alert boitier ouvert manipulation physique. "
            "تنبيه اختراق تنبيه أمني — الجهاز كشف تلاعبًا. "
            "alerte infrection irruption tamper kchf tala3ob fizik f jiaz."
        ),
        "fix_fr": (
            "🔴 **Alerte sécurité critique** — Ne pas continuer à utiliser le terminal.\n\n"
            "1. **Éteignez immédiatement** le TPE\n"
            "2. **Ne tentez pas** de le réinitialiser vous-même\n"
            "3. Ce message signifie que le terminal a détecté une ouverture ou manipulation physique\n"
            "4. Le TPE est **bloqué pour raison de sécurité** (protection anti-fraude)\n"
            "5. **Contactez LanaCash immédiatement** — un technicien doit intervenir"
        ),
        "fix_franco": (
            "🔴 **Alerte sécurité** — matferch tkml tst3ml jiaz.\n\n"
            "1. **T9leb jiaz daba**\n"
            "2. Matprobtch t3id start b rasek\n"
            "3. Had message ka9sd jiaz chaf chi had khdam fiha b ida\n"
            "4. TPE **m7jub l'sécurité** (7imaya d fraude)\n"
            "5. **3yyt LanaCash daba** — khassek technicien"
        ),
        "fix_darija": (
            "🔴 **تنبيه أمني حرج** — ما تكملش تستعمل الجهاز.\n\n"
            "1. **قلب الجهاز دابا**\n"
            "2. ما تحاولش تعيد تشغيله بروحك\n"
            "3. هاد الرسالة معناها الجهاز شاف شي حد خدم فيه بيدو\n"
            "4. TPE **محجوب للأمن** (حماية من التزوير)\n"
            "5. **عيط على LanaCash دابا** — خاصك تقني"
        ),
        "fix_ar": (
            "🔴 **تنبيه أمني حرج** — لا تستمر في استخدام الجهاز.\n\n"
            "1. **أوقف الجهاز فورًا**\n"
            "2. لا تحاول إعادة تشغيله بنفسك\n"
            "3. هذه الرسالة تعني أن الجهاز اكتشف تلاعبًا جسديًا\n"
            "4. الجهاز **مقفل لأسباب أمنية** (حماية من الاحتيال)\n"
            "5. **اتصل بـ LanaCash فورًا** — يلزم تدخل تقني"
        ),
        "fix_en": (
            "🔴 **Critical security alert** — Stop using the terminal immediately.\n\n"
            "1. **Power off** the TPE now\n"
            "2. Do NOT attempt to reset it yourself\n"
            "3. This message means the terminal detected physical tampering or unauthorized opening\n"
            "4. TPE is **locked for security** (anti-fraud protection)\n"
            "5. **Contact LanaCash immediately** — a technician must intervene"
        ),
        "can_self_fix": False, "needs_ticket": True, "priority": "critical",
    },
    {
        "id": "key_jammed", "type": "hardware", "code": None, "intent": "hardware",
        "tags": ["key jammed", "touche bloquée", "clavier bloqué", "keypad stuck", "warning key"],
        "text": (
            "Warning key jammed touche bloquée clavier bloqué keypad stuck TPE terminal. "
            "Key stuck keyboard problem bouton coincé. "
            "تحذير المفتاح عالق — لوحة مفاتيح TPE مسدودة. "
            "warning key jammed touche bloquee clavier coincé."
        ),
        "fix_fr": (
            "⚠️ **Touche clavier bloquée** :\n\n"
            "1. Vérifiez si un objet est coincé sous le clavier\n"
            "2. Essuyez doucement les touches avec un chiffon sec\n"
            "3. Appuyez sur toutes les touches une par une pour débloquer\n"
            "4. Redémarrez le TPE (ON/OFF 10 secondes)\n"
            "5. Si le problème persiste → ticket de remplacement clavier"
        ),
        "fix_franco": (
            "⚠️ **Touche msdoda** :\n\n"
            "1. Chof ila kayn chi haja m7chora t7t clavier\n"
            "2. Msah les touches b chiffon jaf\n"
            "3. Doz 3la kulshi touche wa7da wa7da\n"
            "4. 3id start TPE (ON/OFF 10 secondes)\n"
            "5. Ila bgha → ticket"
        ),
        "fix_darija": (
            "⚠️ **مفتاح عالق** :\n\n"
            "1. شوف إلا كاين شي حاجة محشورة تحت الكلافيي\n"
            "2. مسح المفاتيح بقطعة قماش جافة\n"
            "3. دوز على كل مفتاح واحد واحد\n"
            "4. عيد تشغيل TPE (ON/OFF 10 ثواني)\n"
            "5. إلا بقا المشكل → تيكي"
        ),
        "fix_ar": (
            "⚠️ **مفتاح عالق** :\n\n"
            "1. تحقق من وجود جسم عالق تحت لوحة المفاتيح\n"
            "2. امسح المفاتيح بقطعة قماش جافة\n"
            "3. اضغط على كل مفتاح بشكل فردي لتحريره\n"
            "4. أعد تشغيل الجهاز (ON/OFF 10 ثوانٍ)\n"
            "5. إذا استمر → تذكرة استبدال"
        ),
        "fix_en": (
            "⚠️ **Key jammed** :\n\n"
            "1. Check if any object is stuck under the keypad\n"
            "2. Gently wipe the keys with a dry cloth\n"
            "3. Press each key individually to free it\n"
            "4. Restart the TPE (hold ON/OFF 10 seconds)\n"
            "5. If issue persists → replacement ticket"
        ),
        "can_self_fix": True, "needs_ticket": True, "priority": "high",
    },
    {
        "id": "battery_low", "type": "hardware", "code": None, "intent": "hardware",
        "tags": ["batterie faible", "low battery", "pile", "charge", "battery weak"],
        "text": (
            "Batterie faible low battery pile déchargée charge TPE terminal paiement portable. "
            "Battery weak charging problem. "
            "بطارية ضعيفة — TPE بحاجة للشحن. "
            "batterie faible charg l jiaz."
        ),
        "fix_fr": (
            "🔋 **Batterie faible** :\n\n"
            "1. Branchez le chargeur du TPE immédiatement\n"
            "2. Attendez au moins 15 minutes avant de réutiliser\n"
            "3. Si la batterie ne charge pas → ticket maintenance"
        ),
        "fix_franco": (
            "🔋 **Batterie faible** :\n\n"
            "1. Branche chargeur d jiaz daba\n"
            "2. Tsena 15 minutes\n"
            "3. Ila ma-charge-ch → ticket"
        ),
        "fix_darija": (
            "🔋 **البطارية ضعيفة** :\n\n"
            "1. وصل الشاحن ديال الجهاز دابا\n"
            "2. تسنا 15 دقيقة\n"
            "3. إلا ما شارجاش → تيكي"
        ),
        "fix_ar": (
            "🔋 **البطارية ضعيفة** :\n\n"
            "1. قم بتوصيل الشاحن فوراً\n"
            "2. انتظر 15 دقيقة على الأقل\n"
            "3. إذا لم تشحن → تذكرة صيانة"
        ),
        "fix_en": (
            "🔋 **Low battery** :\n\n"
            "1. Plug the charger in immediately\n"
            "2. Wait at least 15 minutes before using\n"
            "3. If it doesn't charge → maintenance ticket"
        ),
        "can_self_fix": True, "needs_ticket": False, "priority": "medium",
    },
    {
        "id": "pin_blocked", "type": "error", "code": None, "intent": "transaction",
        "tags": ["pin bloqué", "pin blocked", "pin tries", "code secret bloqué", "carte bloquée", "75"],
        "text": (
            "PIN bloqué pin blocked trop de tentatives code secret carte bloquée PIN tries exceeded. "
            "Erreur 75 code PIN essais dépassés carte bloquée banque. "
            "PIN محجوب — تجاوز عدد المحاولات. "
            "pin bloki — weld l client dayez tentatives."
        ),
        "fix_fr": (
            "🔒 **PIN bloqué** :\n\n"
            "1. Ce blocage est côté **banque du client** — pas du TPE\n"
            "2. Demandez au client de contacter sa banque pour débloquer le PIN\n"
            "3. Le client peut aussi se rendre en agence avec sa carte\n"
            "4. Aucune action à faire sur le TPE"
        ),
        "fix_franco": (
            "🔒 **PIN bloki** :\n\n"
            "1. Had lmochkil mn **banque d client** — machi mn TPE\n"
            "2. 9ol l client y3yyet l banktah bch y7el PIN\n"
            "3. Wla ymchi l agence b kartah\n"
            "4. Matderch walo f TPE"
        ),
        "fix_darija": (
            "🔒 **PIN محجوب** :\n\n"
            "1. هاد المشكل من **بنك العميل** — مشي من TPE\n"
            "2. قول للعميل يعيط للبنك ديالو باش يحل PIN\n"
            "3. ولا يمشي للوكالة بكارطتو\n"
            "4. ما تدير والو فالجهاز"
        ),
        "fix_ar": (
            "🔒 **PIN محجوب** :\n\n"
            "1. هذه المشكلة من **بنك العميل** — ليس من الجهاز\n"
            "2. اطلب من العميل الاتصال ببنكه لإلغاء الحجب\n"
            "3. أو التوجه إلى الوكالة البنكية بالبطاقة\n"
            "4. لا يوجد ما تفعله على الجهاز"
        ),
        "fix_en": (
            "🔒 **PIN blocked** :\n\n"
            "1. This is a **customer's bank issue** — not the TPE\n"
            "2. Ask the customer to call their bank to unblock the PIN\n"
            "3. Or visit a branch with their card\n"
            "4. No action needed on the TPE"
        ),
        "can_self_fix": True, "needs_ticket": False, "priority": "low",
    },
    {
        "id": "comm_error", "type": "connectivity", "code": None, "intent": "connectivity",
        "tags": ["communication error", "erreur communication", "connexion perdue", "réseau", "offline"],
        "text": (
            "Communication error erreur communication connexion perdue offline TPE réseau. "
            "Network lost no connection please try again connection failed. "
            "خطأ في الاتصال — الشبكة مقطوعة. "
            "erreur communication réseau ma-kaynch connexion offline."
        ),
        "fix_fr": (
            "📡 **Erreur de communication** :\n\n"
            "1. Vérifiez que la SIM a du réseau (ou WiFi connecté)\n"
            "2. Redémarrez le TPE (ON/OFF 10 secondes)\n"
            "3. Si SIM : vérifiez que votre téléphone capte au même endroit\n"
            "4. Déplacez le TPE vers une zone avec meilleur signal\n"
            "5. Si WiFi : vérifiez la connexion internet du routeur"
        ),
        "fix_franco": (
            "📡 **Erreur communication** :\n\n"
            "1. Chof ila SIM 3nda réseau (wla WiFi mwsl)\n"
            "2. 3id start TPE (ON/OFF 10 thwani)\n"
            "3. Ila SIM : chof ila tilifonik ka-catches f nfs lmakan\n"
            "4. Zid jiaz l endroit f réseau\n"
            "5. Ila WiFi : chof connexion d routeur"
        ),
        "fix_darija": (
            "📡 **خطأ في الاتصال** :\n\n"
            "1. شوف إلا SIM 3ندها réseau (ولا WiFi مغلق)\n"
            "2. عيد تشغيل TPE (ON/OFF 10 ثواني)\n"
            "3. إلا SIM : شوف إلا التيليفون ديالك كيوصل فنفس المكان\n"
            "4. زيد الجهاز لمكان فيه شبكة\n"
            "5. إلا WiFi : شوف connexion ديال routeur"
        ),
        "fix_ar": (
            "📡 **خطأ في الاتصال** :\n\n"
            "1. تحقق من وجود شبكة على الشريحة (أو WiFi متصل)\n"
            "2. أعد تشغيل الجهاز (ON/OFF 10 ثوانٍ)\n"
            "3. إذا كان SIM: تحقق من استقبال هاتفك في نفس المكان\n"
            "4. انقل الجهاز إلى منطقة ذات إشارة أفضل\n"
            "5. إذا WiFi: تحقق من اتصال الراوتر بالإنترنت"
        ),
        "fix_en": (
            "📡 **Communication error** :\n\n"
            "1. Check SIM has network (or WiFi connected)\n"
            "2. Restart TPE (hold ON/OFF 10 seconds)\n"
            "3. If SIM: check your phone catches signal in same location\n"
            "4. Move TPE to area with better signal\n"
            "5. If WiFi: check router internet connection"
        ),
        "can_self_fix": True, "needs_ticket": False, "priority": "medium",
    },
    {
        "id": "hw_paper_empty", "type": "hardware", "code": None, "intent": "hardware",
        "tags": ["papier fini", "rouleau vide", "plus de papier", "manque papier", "papier kalas", "papier kala", "ma3ndouch papier"],
        "text": (
            "Papier TPE fini manque rouleau vide. "
            "Le rouleau de papier thermique du TPE est épuisé, terminal n'imprime plus. "
            "Paper empty out of paper roll finished. "
            "Papier kalas / rouleau fini / ma3ndouch papier f TPE. "
            "الورق انتهى — اللفافة فارغة في التيبي."
        ),
        "fix_fr": (
            "📜 **Papier épuisé** :\n\n"
            "1. Procurez-vous un rouleau de papier thermique 57mm (chez votre banque ou fournitures bureau)\n"
            "2. Ouvrez le couvercle du compartiment papier (côté haut du TPE)\n"
            "3. Insérez le nouveau rouleau, face lisse vers le bas / vers l'extérieur\n"
            "4. Laissez dépasser 3-4 cm de papier avant de refermer\n"
            "5. Imprimez un ticket test pour vérifier"
        ),
        "fix_franco": (
            "📜 **Papier kalas** :\n\n"
            "1. Dir rouleau papier thermique 57mm (3nd bank wla magasin fournitures)\n"
            "2. Ft7 ghita compartiment papier (f fo9 TPE)\n"
            "3. Dar rouleau jdid, wjh Na3im l ta7t\n"
            "4. Khrej 3-4cm d papier qbl ma tsdd\n"
            "5. Tba3 ticket test bash ttkd"
        ),
        "fix_darija": (
            "📜 **الورق كالاس** :\n\n"
            "1. جيب لفافة ورق حراري 57mm (عند البنك أو محل اللوازم)\n"
            "2. فتح غطاء مكان الورق (فوق التيبي)\n"
            "3. دير اللفافة الجديدة، الوجه النعيم لتحت\n"
            "4. خرج 3-4 سم قبل ما تسد\n"
            "5. طبع تيكي اختبار باش تتأكد"
        ),
        "fix_ar": (
            "📜 **نفد الورق** :\n\n"
            "1. احصل على لفافة ورق حراري 57mm (من البنك أو مكتبة)\n"
            "2. افتح غطاء مقصورة الورق (أعلى الجهاز)\n"
            "3. أدخل اللفافة الجديدة بالوجه الأملس للأسفل\n"
            "4. اترك 3-4 سم من الورق خارجاً قبل الإغلاق\n"
            "5. اطبع تذكرة اختبار للتحقق"
        ),
        "fix_en": (
            "📜 **Paper empty** :\n\n"
            "1. Get a 57mm thermal paper roll (from your bank or office supplies)\n"
            "2. Open the paper compartment cover (top of TPE)\n"
            "3. Insert new roll, smooth side facing down / outward\n"
            "4. Leave 3-4 cm of paper sticking out before closing\n"
            "5. Print a test receipt to confirm"
        ),
        "can_self_fix": True, "needs_ticket": False, "priority": "low",
    },
    {
        "id": "softpos_general", "type": "software", "code": None, "intent": "software",
        "domain": "payment_support", "channel": "softpos",
        "tags": ["softpos", "tap to phone", "nfc téléphone", "paiement sans contact mobile"],
        "text": "SoftPOS Tap to Phone paiement sans contact sur téléphone NFC application LanaCash activation terminal logiciel.",
        "fix_fr": "📱 **SoftPOS** : vérifiez que le téléphone possède le NFC, que le NFC et la connexion Internet sont actifs, puis relancez l'application. Si l'appareil n'est pas encore activé pour SoftPOS, une affiliation ou activation est nécessaire.",
        "fix_en": "📱 **SoftPOS**: check that the phone supports NFC, that NFC and Internet are enabled, then restart the app. If the device is not activated for SoftPOS, affiliation or activation is required.",
        "can_self_fix": True, "needs_ticket": False, "priority": "medium",
    },
    {
        "id": "qr_payment_general", "type": "transaction", "code": None, "intent": "transaction",
        "domain": "payment_support", "channel": "qr_payment",
        "tags": ["qr code paiement", "paiement qr", "qr illisible", "qr expiré"],
        "text": "Paiement QR Code LanaCash QR illisible expiré transaction QR non reconnue encaissement QR.",
        "fix_fr": "🔳 **Paiement QR** : régénérez le QR depuis l'application, vérifiez que le montant et la transaction sont toujours actifs, puis faites scanner le nouveau QR. Si le canal QR n'est pas activé sur votre compte, demandez son activation.",
        "fix_en": "🔳 **QR payment**: generate a new QR in the app, verify that the amount and transaction are still active, then scan the new QR. If QR payments are not enabled on the account, request activation.",
        "can_self_fix": True, "needs_ticket": False, "priority": "medium",
    },
    {
        "id": "ecommerce_webhook_auth", "type": "software", "code": None, "intent": "software",
        "domain": "payment_support", "channel": "ecommerce",
        "tags": ["webhook 401", "callback 401", "api paiement", "signature webhook", "clé api"],
        "text": "Paiement e-commerce webhook callback erreur 401 authentification signature clé API environnement test production.",
        "fix_fr": "🌐 **Webhook e-commerce 401** : vérifiez l'environnement utilisé (test ou production), l'identifiant d'API et le secret configurés côté serveur, ainsi que la validation de signature prévue par votre contrat d'intégration. Ne transmettez jamais vos secrets dans le chat. Si les valeurs correspondent à la documentation et que l'erreur persiste, ouvrez un ticket d'intégration.",
        "fix_en": "🌐 **E-commerce webhook 401**: verify the environment (test or production), the API identifier and server-side secret, and the signature validation required by your integration contract. Never send secrets in chat. If the settings match the documentation and the error persists, open an integration ticket.",
        "can_self_fix": True, "needs_ticket": False, "priority": "high",
    },
    {
        "id": "affiliation_tpe", "type": "affiliation", "code": None, "intent": "software",
        "domain": "affiliation", "channel": "physical_tpe",
        "tags": ["affiliation tpe", "demande terminal", "nouveau tpe", "ajouter terminal"],
        "text": "Demande affiliation TPE nouveau terminal physique point de vente encaissement carte 4G WiFi Ethernet autonome.",
        "fix_fr": "📝 **Affiliation TPE** : votre demande concerne l'ajout d'un terminal physique. Elle doit être transmise au parcours d'affiliation avec le point de vente concerné et le type de connectivité souhaité. Aucun engagement d'acceptation ou de délai ne peut être donné par le chatbot.",
        "fix_en": "📝 **TPE affiliation**: this request concerns a new physical terminal. It must follow the affiliation process with the relevant point of sale and preferred connectivity. The chatbot cannot guarantee approval or delivery time.",
        "can_self_fix": False, "needs_ticket": True, "priority": "medium",
    },
    {
        "id": "affiliation_ecommerce", "type": "affiliation", "code": None, "intent": "software",
        "domain": "affiliation", "channel": "ecommerce",
        "tags": ["affiliation ecommerce", "paiement site web", "ajouter paiement en ligne", "intégration e-commerce"],
        "text": "Demande affiliation e-commerce intégrer paiement en ligne site marchand API page lien de paiement.",
        "fix_fr": "📝 **Affiliation e-commerce** : votre demande concerne l'activation du paiement en ligne. Elle doit suivre le parcours d'affiliation e-commerce et préciser le site ou l'intégration concernée. Ne partagez aucune clé secrète dans le chat.",
        "fix_en": "📝 **E-commerce affiliation**: this request concerns online-payment activation. It must follow the e-commerce affiliation process and identify the website or integration. Do not share secret keys in chat.",
        "can_self_fix": False, "needs_ticket": True, "priority": "medium",
    },
    {
        "id": "affiliation_combined", "type": "affiliation", "code": None, "intent": "software",
        "domain": "affiliation", "channel": "cross_channel",
        "tags": ["affiliation tpe et ecommerce", "affiliation combinée", "tpe plus paiement en ligne"],
        "text": "Affiliation combinée multicanale TPE physique SoftPOS QR et paiement e-commerce pour le même commerçant.",
        "fix_fr": "📝 **Affiliation combinée** : précisez les canaux demandés (TPE, SoftPOS, QR et/ou e-commerce) et les points de vente concernés. La demande doit être instruite comme une affiliation multicanale ; le chatbot ne peut pas confirmer son acceptation.",
        "fix_en": "📝 **Combined affiliation**: specify the requested channels (TPE, SoftPOS, QR and/or e-commerce) and relevant points of sale. This must be processed as a multi-channel affiliation; the chatbot cannot confirm approval.",
        "can_self_fix": False, "needs_ticket": True, "priority": "medium",
    },
]
