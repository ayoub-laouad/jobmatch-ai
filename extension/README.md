# Extension Chrome JobMatch

Pré-remplit les formulaires de candidature (site d'entreprise, Greenhouse, Lever, Workday…) avec ton profil
JobMatch et le dossier préparé pour l'offre : coordonnées, réponses aux questions, lettre, CV en PDF.
**Elle ne clique jamais sur « Envoyer »** : tu vérifies chaque champ surligné en bleu, puis tu envoies toi-même.

## Installation (2 minutes)

1. Ouvre `chrome://extensions` dans Chrome (ou `edge://extensions` dans Edge).
2. Active le **Mode développeur** (en haut à droite).
3. Clique sur **Charger l'extension non empaquetée** et choisis ce dossier `extension`.
4. Épingle l'icône JobMatch dans la barre d'outils.

## Utilisation

1. Lance JobMatch (`demarrer.bat`).
2. Dans JobMatch, ouvre l'offre et clique sur « Préparer ma candidature ».
3. Va sur le formulaire de candidature du site, clique sur l'icône JobMatch et connecte-toi (une seule fois).
4. Choisis le dossier (pré-sélectionné si l'offre vient du même site), puis « Pré-remplir le formulaire ».
5. Vérifie, complète les champs signalés, envoie. Clique enfin sur « J'ai envoyé ma candidature » pour le suivi.

## Confidentialité et limites

- L'extension ne s'exécute que sur l'onglet où tu cliques (permission `activeTab`) ; elle ne lit aucune autre page.
- Elle ne parle qu'à ton API locale (`http://localhost:8000`).
- Les formulaires intégrés dans un cadre d'un autre site (iframe) ne sont pas remplis : ouvre le formulaire
  dans son propre onglet.
- Les champs non reconnus restent vides et sont signalés ; les CAPTCHA et l'envoi restent à faire par toi.
