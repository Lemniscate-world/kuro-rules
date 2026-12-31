# LifeTrack — 28 papiers de recherche pour améliorer le produit

> Date : 2026-12-31 · Règle : kuro-rules R135 (Product Research Radar)
> Métadonnées (titre, auteurs, année, journal, DOI) vérifiées via Crossref/OpenAlex.
> Radar hebdomadaire : `python scripts/product_research_radar.py` → `RESEARCH_MEMORY/product-research-latest.md`.

## À lire en premier (impact produit direct)

| Papier | Pourquoi ça compte pour LifeTrack |
|---|---|
| Lally et al. (2010) — *How are habits formed* | La formation d'une habitude prend ~66 jours en médiane, et manquer un jour n'annule pas le processus → copie anti-culpabilité, pas de honte sur les streaks. |
| Nahum-Shani et al. (2018) — *JITAIs in Mobile Health* | Passer des rappels génériques à des interventions **juste-au-bon-moment** selon l'état de risque (ex. téléphone pas rangé + GYM manqué = fenêtre à risque No PMO). |
| Wohl et al. (2010) — *Self-forgiveness for procrastinating* | Pardonner un raté réduit la procrastination suivante → ton « mode doux » après une journée manquée est soutenu par la recherche. |
| Ward et al. (2017) + Chang et al. (2015) + Kroese et al. (2014) | La simple présence du téléphone consomme de la cognition ; les écrans le soir retardent le sommeil ; la procrastination du coucher est un construit mesurable → règle « téléphone au bureau avant le coucher ». |
| Lieberman et al. (2007) + Pennebaker & Beall (1986) | Nommer ses émotions et écrire ce qui s'est passé réduisent la charge émotionnelle → cœur du Traitement émotionnel. |
| Michie et al. (2013) + Ryan & Deci (2000) | Les recommandations IA doivent s'appuyer sur des **techniques de changement de comportement** nommées et soutenir autonomie/compétence/relation, pas seulement des points. |

---

## 1. Formation des habitudes & auto-suivi

1. **Lally, P., van Jaarsveld, C. H. M., Potts, H. W. W., & Wardle, J. (2010).** How are habits formed: Modelling habit formation in the real world. *European Journal of Social Psychology*. https://doi.org/10.1002/ejsp.674
   - **Idée clé** : médiane ~66 jours avant automatisme, très variable selon la personne/le geste ; manquer une occasion ne détruit pas l'habitude.
   - **LifeTrack** : messages « 1 jour manqué ≠ échec », courbe de formation plutôt que streak binaire ; éviter la culpabilité.

2. **Gardner, B., Rebar, A. L., & Lally, P. (2022).** How does habit form? Guidelines for tracking real-world habit formation. *Cogent Psychology*. https://doi.org/10.1080/23311908.2022.2041277
   - **Idée clé** : distinguer fréquence du comportement et force de l'habitude ; mesurer les indices contextuels.
   - **LifeTrack** : demander/afficher le contexte (lieu, heure, déclencheur) et pas seulement la coche ; mini-question « automatique ou effort ? ».

3. **Wood, W., & Neal, D. T. (2007).** A new look at habits and the habit-goal interface. *Psychological Review*. https://doi.org/10.1037/0033-295X.114.4.843
   - **Idée clé** : l'habitude est déclenchée par le contexte, pas seulement par la motivation.
   - **LifeTrack** : ancrages contextuels (après le café, au bureau, avant le coucher) et suggestions de redesign d'environnement (téléphone hors de portée).

4. **Gollwitzer, P. M. (1999).** Implementation intentions: Strong effects of simple plans. *American Psychologist*. https://doi.org/10.1037/0003-066X.54.7.493
   - **Idée clé** : les plans « Si… alors… » augmentent fortement le passage à l'action.
   - **LifeTrack** : déjà présent (`ifThen`) ; à rendre plus visible au moment du besoin (bannière de risque, pas enfoui dans un éditeur).

5. **Wang, G., Wang, Y., & Gai, X. (2021).** A Meta-Analysis of the Effects of Mental Contrasting With Implementation Intentions on Goal Attainment. *Frontiers in Psychology*. https://doi.org/10.3389/fpsyg.2021.565202
   - **Idée clé** : MCII (contraster le souhait avec l'obstacle, puis plan si-alors) améliore l'atteinte des objectifs.
   - **LifeTrack** : ajouter un mini-parcours WOOP/MCII dans la création d'objectif ou la fiche d'un prédicteur.

6. **Harkin, B., Webb, T. L., Chang, B. P. I., et al. (2016).** Does monitoring goal progress promote goal attainment? A meta-analysis of the experimental evidence. *Psychological Bulletin*. https://doi.org/10.1037/bul0000025
   - **Idée clé** : suivre et recevoir un feedback sur sa progression améliore l'atteinte des objectifs.
   - **LifeTrack** : feedback de progression hebdomadaire (pas juste un streak) ; récapitulatif « où tu en es / ce qui bouge ».

7. **Burke, L. E., Wang, J., & Sevick, M. A. (2011).** Self-Monitoring in Weight Loss: A Systematic Review of the Literature. *Journal of the American Dietetic Association*. https://doi.org/10.1016/j.jada.2010.10.008
   - **Idée clé** : l'auto-surveillance régulière est associée à de meilleurs résultats, mais l'adhérence au logging est le point de friction.
   - **LifeTrack** : réduire la friction de la coche quotidienne, rappels doux, feedback immédiat.

## 2. Prédicteurs, N-of-1, JITAI & personal informatics

8. **Nahum-Shani, I., Smith, S. N., Spring, B. J., et al. (2018).** Just-in-Time Adaptive Interventions (JITAIs) in Mobile Health: Key Components and Design Principles for Ongoing Health Behavior Support. *Annals of Behavioral Medicine*. https://doi.org/10.1007/s12160-016-9830-8
   - **Idée clé** : une intervention efficace est déclenchée quand la personne est réceptive et que l'état de risque est détecté, avec un contenu adapté.
   - **LifeTrack** : utiliser les prédicteurs (GYM, téléphone au bureau) + l'état du soir pour déclencher un rappel ciblé au bon moment ; mesurer la réceptivité pour ne pas harceler.

9. **Shiffman, S., Stone, A. A., & Hufford, M. R. (2008).** Ecological Momentary Assessment. *Annual Review of Clinical Psychology*. https://doi.org/10.1146/annurev.clinpsy.3.022806.091415
   - **Idée clé** : capter les états dans le moment réel réduit les biais de mémoire et révèle les déclencheurs.
   - **LifeTrack** : micro-check-ins contextuels (envie, humeur, lieu) au moment où ça se produit, pas seulement le soir.

10. **Lillie, E. O., Patay, B., Diamant, J., et al. (2011).** The N-Of-1 Clinical Trial: The Ultimate Strategy For Individualizing Medicine? *Personalized Medicine*. https://doi.org/10.2217/pme.11.7
    - **Idée clé** : les essais N-of-1 permettent de tester une hypothèse sur une seule personne avec des mesures répétées.
    - **LifeTrack** : formaliser les prédicteurs en mini-expériences N-of-1 (« 2 semaines avec téléphone au bureau vs sans »), avec critère de succès défini à l'avance.

11. **Li, I., Dey, A., & Forlizzi, J. (2010).** A stage-based model of personal informatics systems. *CHI 2010*. https://doi.org/10.1145/1753326.1753409
    - **Idée clé** : les utilisateurs passent par préparation → collecte → intégration → réflexion → action ; beaucoup d'outils bloquent à la collecte.
    - **LifeTrack** : chaque écran de données doit déboucher sur une action/reflexion (Insights = hub d'action, pas mur de stats).

## 3. Téléphone, sommeil & procrastination du coucher

12. **Ward, A. F., Duke, K., Gneezy, A., & Bos, M. W. (2017).** Brain Drain: The Mere Presence of One's Own Smartphone Reduces Available Cognitive Capacity. *Journal of the Association for Consumer Research*. https://doi.org/10.1086/691462
    - **Idée clé** : même éteint/posé sur le bureau, le téléphone peut ponctionner l'attention.
    - **LifeTrack** : privilégier « téléphone hors de la pièce / au bureau » plutôt que simples notifications ; rappel avant le coucher.

13. **Chang, A.-M., Aeschbach, D., Duffy, J. F., & Czeisler, C. A. (2015).** Evening use of light-emitting eReaders negatively affects sleep, circadian timing, and next-morning alertness. *PNAS*. https://doi.org/10.1073/pnas.1418490112
    - **Idée clé** : les écrans émissifs le soir retardent l'endormissement, décalent l'horloge circadienne et réduisent la vigilance le matin.
    - **LifeTrack** : règle « pas d'écran après X » / téléphone au bureau avant le coucher, lien avec l'énergie du lendemain.

14. **Kroese, F. M., De Ridder, D. T. D., Evers, C., & Adriaanse, M. A. (2014).** Bedtime procrastination: introducing a new area of procrastination. *Frontiers in Psychology*. https://doi.org/10.3389/fpsyg.2014.00611
    - **Idée clé** : aller se coucher plus tard que prévu sans obstacle externe est une forme de procrastination liée à l'autorégulation.
    - **LifeTrack** : tracker l'heure de coucher/départ du téléphone, traiter la routine du soir comme une habitude d'auto-régulation mesurable.

## 4. Émotions, écriture & autorégulation

15. **Lieberman, M. D., Eisenberger, N. I., Crockett, M. J., et al. (2007).** Putting Feelings Into Words: Affect Labeling Disrupts Amygdala Activity in Response to Affective Stimuli. *Psychological Science*. https://doi.org/10.1111/j.1467-9280.2007.01916.x
    - **Idée clé** : nommer précisément une émotion réduit l'activation amygdalienne.
    - **LifeTrack** : rendre le choix d'émotions rapide et précis (chips), valoriser le fait de nommer avant d'analyser.

16. **Torre, J. B., & Lieberman, M. D. (2018).** Putting Feelings Into Words: Affect Labeling as Implicit Emotion Regulation. *Emotion Review*. https://doi.org/10.1177/1754073917742706
    - **Idée clé** : l'étiquetage affectif régule implicitement l'émotion, même sans instruction explicite.
    - **LifeTrack** : micro-check-in émotionnel intégré aux événements/urges ; suggestions de mots d'émotion.

17. **Pennebaker, J. W., & Beall, S. K. (1986).** Confronting a traumatic event: Toward an understanding of inhibition and disease. *Journal of Abnormal Psychology*. https://doi.org/10.1037/0021-843X.95.3.274
    - **Idée clé** : écrire à propos d'un événement stressant plusieurs jours améliore la santé et la régulation.
    - **LifeTrack** : le journal/closure note du Traitement émotionnel est fondé ; proposer une écriture guidée en 3-4 sessions.

18. **Gross, J. J. (1998).** The Emerging Field of Emotion Regulation: An Integrative Review. *Review of General Psychology*. https://doi.org/10.1037/1089-2680.2.3.271
    - **Idée clé** : réévaluation cognitive vs suppression ; intervenir tôt dans le processus émotionnel est plus efficace.
    - **LifeTrack** : proposer des stratégies adaptées (réévaluation, distancing, plan d'action) plutôt que « pense positif ».

19. **Wohl, M. J. A., Pychyl, T. A., & Bennett, S. H. (2010).** I forgive myself, now I can study: How self-forgiveness for procrastinating can reduce future procrastination. *Personality and Individual Differences*. https://doi.org/10.1016/j.paid.2010.01.029
    - **Idée clé** : se pardonner une procrastination passée réduit la procrastination future.
    - **LifeTrack** : après un raté, proposer un reset compatissant (doux) plutôt qu'une sanction ; « ne jamais manquer deux fois » sans honte.

20. **Neff, K. D. (2003).** Self-Compassion: An Alternative Conceptualization of a Healthy Attitude Toward Oneself. *Self and Identity*. https://doi.org/10.1080/15298860309032
    - **Idée clé** : l'auto-compassion (bienveillance, humanité commune, pleine conscience) est plus efficace que l'auto-critique.
    - **LifeTrack** : formulations de feedback non culpabilisantes ; distinguer « je n'ai pas fait » de « je suis nul ».

## 5. Motivation & gamification

21. **Ryan, R. M., & Deci, E. L. (2000).** Self-determination theory and the facilitation of intrinsic motivation, social development, and well-being. *American Psychologist*. https://doi.org/10.1037/0003-066X.55.1.68
    - **Idée clé** : autonomie, compétence et lien social nourrissent la motivation autodéterminée.
    - **LifeTrack** : laisser choisir ses objectifs (pas de streak imposé), montrer la progression de compétence, éviter les récompenses contrôlantes.

22. **Hamari, J., Koivisto, J., & Sarsa, H. (2014).** Does Gamification Work? — A Literature Review of Empirical Studies on Gamification. *HICSS 2014*. https://doi.org/10.1109/HICSS.2014.377
    - **Idée clé** : la gamification fonctionne mais avec des effets hétérogènes et des risques (récompenses contingentes).
    - **LifeTrack** : mesurer l'effet réel des médailles/XP ; ne pas surcharger.

23. **Sailer, M., Hense, J. U., Mayr, S. K., & Mandl, H. (2017).** How gamification motivates: An experimental study of the effects of specific game design elements on psychological need satisfaction. *Computers in Human Behavior*. https://doi.org/10.1016/j.chb.2016.12.033
    - **Idée clé** : badges, classements, histoires satisfont différemment compétence/autonomie/relation.
    - **LifeTrack** : associer chaque élément de gamification à un besoin psychologique (ex. médailles → compétence, personas → identité/autonomie).

## 6. PMO / comportement sexuel compulsif / addictions

24. **Kraus, S. W., Krueger, R. B., Briken, P., et al. (2018).** Compulsive sexual behaviour disorder in the ICD-11. *World Psychiatry*. https://doi.org/10.1002/wps.20499
    - **Idée clé** : le cadre clinique met l'accent sur le contrôle altéré, la compulsivité et la détresse fonctionnelle — pas sur la morale.
    - **LifeTrack** : éviter le langage moral (« pureté », « honte ») ; suivre contexte, envies, facteurs de risque, fonctionnement.

25. **Bőthe, B., Tóth-Király, I., Zsila, Á., et al. (2018).** The Development of the Problematic Pornography Consumption Scale (PPCS). *The Journal of Sex Research*. https://doi.org/10.1080/00224499.2017.1291798
    - **Idée clé** : outil validé multidimensionnel (contrôle, priorité, conflit, etc.).
    - **LifeTrack** : proposer un auto-questionnaire optionnel et privé (sans diagnostic) si l'utilisateur veut mesurer l'évolution ; ne jamais afficher de score alarmiste.

26. **Baumeister, A., Gehlenborg, J., Schuurmans, L., & Moritz, S. (2024).** Reducing problematic pornography use with imaginal retraining — a randomized controlled trial. *Journal of Behavioral Addictions*. https://doi.org/10.1556/2006.2024.00018
    - **Idée clé** : l'entraînement imaginal (représentation mentale d'une réponse alternative) réduit l'usage problématique dans un RCT.
    - **LifeTrack** : ajouter des scripts d'imagerie mentale/urge surfing réutilisables dans le SOS, à tester avant/après.

27. **Crosby, J. M., & Twohig, M. P. (2016).** Acceptance and Commitment Therapy for Problematic Internet Pornography Use: A Randomized Trial. *Behavior Therapy*. https://doi.org/10.1016/j.beth.2016.02.001
    - **Idée clé** : l'ACT (acceptation, valeurs, engagement) montre des effets dans un essai randomisé.
    - **LifeTrack** : prompts orientés valeurs et action engagée plutôt que suppression seule ; relier No PMO aux valeurs/identité.

28. **Linke, S. E., & Ussher, M. (2015).** Exercise-based treatments for substance use disorders: evidence, theory, and practicality. *The American Journal of Drug and Alcohol Abuse*. https://doi.org/10.3109/00952990.2014.976708
    - **Idée clé** : l'exercice est une aide thérapeutique adjuvante crédible dans les troubles liés à l'usage de substances (mécanismes : humeur, craving, structures de journée).
    - **LifeTrack** : soutenir le lien GYM → No PMO comme prédicteur/test N-of-1 ; ne pas le présenter comme cure mais comme levier observé.

---

## 7. Backlog d'amélioration LifeTrack priorisé

### P0 — à faire maintenant
- **Prédicteurs → interventions JITAI** (Nahum-Shani 2018) : si GYM ✓ et Téléphone au bureau ✓ → message positif/rappel de force ; si l'un manque en fin de journée → micro-action ciblée (pas un rappel générique).
- **Écran « jamais manquer deux fois » compatissant** (Lally 2010, Wohl 2010, Neff 2003) : copie anti-honte, reset doux automatique.
- **Règle téléphone / coucher** (Ward 2017, Chang 2015, Kroese 2014) : rappel de déposer le téléphone au bureau avant le coucher, mesurer l'effet sur sommeil/énergie/No PMO.
- **Émotion en 1 geste** (Lieberman 2007, Torre 2018) : étiquetage affectif rapide avant l'analyse ; le Traitement émotionnel existe déjà, affiner le flux.

### P1 — ensuite
- **WOOP / MCII guidé** (Wang 2021) dans la création d'objectif/prédicteur.
- **Étiquetage BCT** (Michie 2013) sur les recommandations IA (self-monitoring, implementation intention, prompts/cues, social support…).
- **Audit gamification SDT** (Ryan & Deci 2000, Sailer 2017, Hamari 2014) : moins de récompenses contrôlantes, plus d'autonomie/compétence.
- **Auto-évaluation PPCS optionnelle** (Bőthe 2018) + scripts imaginal retraining (Baumeister 2024) et ACT (Crosby 2016) dans le SOS.
- **N-of-1 intégré** (Lillie 2011) : tester un prédicteur sur 2 semaines avec critère de succès décidé à l'avance.

### P2 — plus tard
- **Personal informatics reflection loop** (Li 2010) : chaque insight doit proposer une action ou une question, pas seulement un graphique.
- **Contexte & indices** (Wood & Neal 2007, Gardner 2022) : demander lieu/heure/état automatique pour affiner les prédicteurs.

---

## 8. Veille continue

- **Règle** : `~/Documents/kuro-rules/rules/rule_135_product_research_radar.md`.
- **Cron Windows** : tâche `KuroResearchRadar`, chaque mercredi 08:30 (`scripts/Install-KuroScheduledTask.ps1`).
- **Script** : `python scripts/product_research_radar.py` (config `config/product_research_topics.json`) → `RESEARCH_MEMORY/product-research-latest.md`.
- **Rythme** : 15 min/semaine max, classer les nouveaux papiers **BUILD / TEST / IGNORE** ; avant toute feature comportementale majeure, citer ≥ 1 papier avec DOI.
