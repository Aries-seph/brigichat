# Documentation technique — Brigi+ Chat

Document court complémentaire au `README.md`, requis par la section 11.1 du cahier des charges
(« documentation technique courte : modèle de données, décisions »).

## 1. Modèle de données

Le modèle de données suit fidèlement la section 8 du CDC, réparti dans les apps Django
correspondantes :

| Table         | App            | Rôle |
|---------------|-----------------|------|
| `Utilisateur` | `comptes`       | Remplace `User` Django (`AUTH_USER_MODEL`). Porte `role` (client/admin), `is_blocked`, `is_active`. |
| `Profile`     | `comptes`       | 1-1 avec `Utilisateur`. Bio, ville, profession, centres d'intérêt, lien externe, avatar, couverture. |
| `LoginAttempt`| `comptes`       | Historique des tentatives de connexion (anti force-brute, SEC-04). |
| `Post`        | `social`        | Publication. Suppression logique (`is_deleted`) pour préserver l'arbre des commentaires. |
| `PostImage`   | `social`        | 1 à 4 images par publication, ordonnées. |
| `Like`        | `social`        | Contrainte unique (`user`, `post`). |
| `Comment`     | `social`        | Arbre auto-référencé (`parent`), profondeur illimitée. Suppression logique si réponses existantes. |
| `Follow`      | `social`        | Contrainte unique (`follower`, `followed`) + contrainte anti-auto-abonnement. |
| `Repost`      | `social`        | Modèle prêt (republication), UI non branchée dans cette itération (bonus CLI-PUB-06). |
| `Story`       | `social`        | `expires_at` = `created_at` + 24h, calculé à la création. |
| `StoryView`   | `social`        | Contrainte unique (`story`, `viewer`) pour éviter les doublons de vue. |
| `Notification`| `notifications` | Regroupement simplifié : `acteurs_supplementaires` compte les acteurs fusionnés sur une même notification non lue. |
| `Conversation`| `messagerie`    | Contrainte unique sur la paire d'utilisateurs ; masquage pour soi (`masquee_pour_userX`). |
| `Message`     | `messagerie`    | Appartient à une conversation ; `is_read` pour le compteur de non-lus. |
| `Report`      | `administration`| Contrainte unique (`reporter`, `target_type`, `target_id`) : un signalement par utilisateur et par contenu. |
| `AuditLog`    | `noyau`         | Journal d'audit : acteur, action, cible, IP, horodatage. |

Toutes les relations respectent les contraintes clés de la section 8 (unicité, anti-auto-follow,
suppression logique).

## 2. Décisions d'architecture

- **Six apps Django séparées** (`comptes`, `social`, `messagerie`, `notifications`,
  `administration`, `noyau`) comme imposé en section 3.1. `noyau` porte tout ce qui est
  transversal : validation centralisée, middlewares de sécurité, stockage des fichiers,
  limitation de débit, audit, pages d'erreur, context processor de thème/notifications.
- **Aucun `django.forms`/`ModelForm`** : tous les formulaires sont des balises HTML écrites à la
  main avec `{% csrf_token %}`. La validation est centralisée dans `noyau/validation.py` ; chaque
  vue appelle ces fonctions et collecte une liste d'erreurs en français affichée dans le template.
- **Aucune interface `django.contrib.admin`** : `django.contrib.admin` est absent de
  `INSTALLED_APPS`. La zone d'administration est une app Django classique (`administration`)
  servie sous un préfixe défini par variable d'environnement (`ADMIN_URL_PREFIX`), avec sa propre
  page de connexion, ses propres décorateurs de contrôle d'accès (`role_admin_requis`,
  `verifier_session_admin`) et ses propres vues/templates.
- **Nommage aléatoire des fichiers** (`noyau/stockage.py`) : une classe `@deconstructible`
  (nécessaire pour que Django puisse sérialiser la fonction dans les migrations) régénère un nom
  UUID4 pour chaque fichier téléversé (avatar, couverture, image de publication, story).
- **Limitation de débit maison** (`noyau/throttle.py`) : décorateur basé sur le cache Django
  (`LocMemCache` par défaut), sans dépendance externe, avec des seuils différenciés par action
  (connexion, inscription, publication, like, commentaire, message).
- **Temps réel simplifié** : AJAX + interrogation périodique (30 s) comme l'autorise le CDC pour
  le MVP (section 3.1), WebSocket/Channels laissé en bonus non livré dans cette itération.
- **CSS unique avec variables** (`static/css/variables.css` + `static/css/main.css`) pour la
  cohérence du design (DES-02) et la bascule clair/sombre par attribut `data-theme` sur `<html>`,
  persistée via cookie côté client.
- **JavaScript natif** (`static/js/app.js`) : aucune dépendance externe, AJAX via `fetch`, jeton
  CSRF lu depuis le cookie `csrftoken` et transmis en en-tête `X-CSRFToken`.

## 3. Points d'attention sécurité spécifiques

- Le contrôle du type d'image téléversée se fait sur la **signature binaire réelle** des premiers
  octets du fichier (`noyau/validation.py::valider_image_televersee`), jamais sur l'extension
  déclarée par le client.
- Le téléchargement d'image (`social/views.py::telecharger_image`) revérifie `allow_download`
  côté serveur indépendamment de l'affichage du bouton côté interface (SEC-14).
- Le rôle administrateur est vérifié sur **chaque** vue d'administration via le décorateur
  `role_admin_requis`, qui renvoie une 404 (jamais une 403) pour ne révéler ni l'existence ni la
  nature de la zone à un visiteur ou un client (SEC-03, conformité avec la non-divulgation voulue
  par le CDC).

## 4. Limites connues / bonus non livrés dans cette itération

Voir la section « Périmètre livré » du `README.md`.
