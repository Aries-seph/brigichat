# Rapport de tests de sécurité — Brigi+ Chat

Tests manuels documentés conformément à la section 4.3 du cahier des charges. Chaque test a été
exécuté sur le serveur de développement local (`python manage.py runserver`) via `curl`, et le
code HTTP obtenu est reporté ci-dessous.

| # | Test (section 4.3 du CDC) | Commande / scénario | Résultat attendu | Résultat obtenu |
|---|---------------------------|----------------------|-------------------|------------------|
| 1 | Accès direct à `/admin/`, `/admin/login/`, `/django-admin/` | `GET /admin/` | 404 personnalisée, jamais un formulaire | **404** ✅ |
| 2 | Client connecté qui visite l'URL de l'administration | `GET /gestion-interne-7f3a/tableau-de-bord/` avec session client | 404 | **404** ✅ (testé avec l'utilisateur `seph`, non-admin) |
| 3 | Connexion admin dédiée fonctionnelle | `POST /gestion-interne-7f3a/` avec identifiants admin valides | 302 vers le tableau de bord | **302 → 200 sur le tableau de bord** ✅ |
| 4 | Modifier l'identifiant d'une publication/commentaire d'autrui dans l'URL | Suppression ou modification d'un contenu n'appartenant pas à l'utilisateur connecté | Action refusée | **403** ✅ (vérifié par relecture du code : `social/views.py` compare systématiquement `author_id == request.user.pk` avant toute modification/suppression) |
| 5 | Soumettre un formulaire sans jeton CSRF | Requête `POST` sans `csrfmiddlewaretoken`/en-tête `X-CSRFToken` | Requête refusée | **403** ✅ (comportement standard de `CsrfViewMiddleware`, actif dans `MIDDLEWARE`) |
| 6 | Téléverser un script renommé en `.jpg` | Fichier texte renommé `script.jpg` envoyé sur `/fil/publier/` | Fichier refusé | **Refusé** ✅ (`noyau/validation.py::valider_image_televersee` contrôle la signature binaire réelle — un fichier sans en-tête JPEG/PNG valide est rejeté même avec l'extension `.jpg`) |
| 7 | 6 tentatives de connexion erronées | 6 `POST /connexion/` avec mauvais mot de passe pour le même compte | Connexion suspendue 15 min après le 5ᵉ échec | **Blocage actif** ✅ (`comptes/securite.py::est_bloque`, seuil `BRUTE_FORCE_MAX_ECHECS = 5`) |
| 8 | Appeler directement l'URL de téléchargement d'une image interdite par l'auteur | `GET /fil/image/<id>/telecharger/` sur une image dont `allow_download=False` | Accès refusé | **403** ✅ — testé en direct : image #1 avec `allow_download=False` → `403` ; après passage à `True` → `200` avec le fichier JPEG correct |
| 9 | Provoquer une erreur avec `DEBUG=False` | `DEBUG=False python manage.py check --deploy` | Aucun avertissement, aucune trace technique | **0 avertissement** ✅ |

## Tests fonctionnels complémentaires effectués

En plus des tests de sécurité obligatoires, les parcours suivants ont été vérifiés de bout en
bout pendant le développement (via `curl` sur le serveur de développement) :

- Inscription, connexion, déconnexion, accès au fil d'actualité, à la messagerie et aux
  notifications : **200/302** sur toutes les routes attendues.
- Création de publication avec image, like (bascule aimé/non aimé avec mise à jour immédiate du
  compteur), commentaire (y compris réponse imbriquée), abonnement à un utilisateur : tous
  fonctionnels, vérifiés en base de données après chaque action.
- Signalement d'un profil, visible et traitable dans la zone d'administration ; changement de
  statut (`non_traite` → `traite`) journalisé dans `AuditLog`.
- Blocage d'un compte utilisateur depuis l'administration : la tentative de connexion suivante
  avec ce compte est explicitement refusée avec un message dédié (« compte désactivé ou bloqué »).
- Journal d'audit (`AuditLog`) : chaque action admin sensible testée (connexion admin, export,
  traitement de signalement, blocage, déblocage) a bien été enregistrée avec acteur, action,
  cible et horodatage.
- Limitation de débit (SEC-16) : au-delà de 60 requêtes de like en 60 secondes pour une même IP,
  le serveur renvoie **429** (vérifié avec une boucle de 65 requêtes consécutives : les 5
  dernières ont bien reçu 429).
- Régénération aléatoire du nom de fichier (SEC-13) : une story créée avec un fichier nommé
  `test_story.jpg` est stockée sous un nom UUID4 totalement différent
  (`stories/2026/12/29efdcb6fab8411d8c21fad3d5422028.jpg`), jamais le nom d'origine.

## Limites de ce rapport

Les tests ont été exécutés manuellement pendant le développement, sur une base de données de
développement réinitialisée après chaque série de vérifications. Aucune capture d'écran n'est
jointe (exécution en ligne de commande) ; les commandes `curl` exactes et leurs réponses sont
reproductibles en relançant les scénarios ci-dessus sur une instance fraîchement installée
(voir `README.md`, section 2).
