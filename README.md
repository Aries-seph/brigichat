# Brigi+ Chat

> « L'échec est aussi une bénédiction »

Application de réseau social développée en Python / Django, conforme au **Cahier des charges v2.0**
(Prof. MVIBUNDULU Gaëtan). Partie client (fil d'actualité, publications, likes, commentaires
hiérarchiques, abonnements, stories, messagerie, notifications) et partie administration
entièrement développée sur mesure, sans `django.contrib.admin` ni `django.forms`.

## 1. Prérequis

- Python 3.10+
- pip

## 2. Installation

```bash
# 1. Cloner le dépôt puis se placer dedans
cd brigiplus

# 2. Créer et activer un environnement virtuel
python3 -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate

# 3. Installer les dépendances figées
pip install -r requirements.txt

# 4. Copier le fichier d'environnement et l'adapter si besoin
cp .env.example .env

# 5. Appliquer les migrations
python manage.py migrate

# 6. Créer un compte administrateur (zone d'administration, pas d'interface Django)
python manage.py shell -c "
from comptes.models import Utilisateur
Utilisateur.objects.create_superuser(
    username='admin', email='admin@brigiplus.local', password='ChangeMoi2026!'
)
"

# 7. Lancer le serveur de développement
python manage.py runserver
```

L'application est alors disponible sur `http://127.0.0.1:8000/`.

## 3. Comptes de test

| Rôle          | URL de connexion                         | Identifiant | Mot de passe     |
|---------------|-------------------------------------------|-------------|------------------|
| Client        | `/connexion/`                             | à créer via `/inscription/` | — |
| Administrateur| `/<ADMIN_URL_PREFIX>/` (voir `.env`)      | `admin`     | `ChangeMoi2026!` |

Le préfixe de l'administration (`ADMIN_URL_PREFIX`) est défini dans `.env` et n'est **jamais**
`admin/` (SEC-01/SEC-02) : consultez votre fichier `.env` pour connaître le chemin exact
(`gestion-interne-7f3a` par défaut en développement).

## 4. Architecture du projet

```
config/            Réglages Django, urls racine, wsgi/asgi
noyau/              Transversal : validation centralisée, middlewares de sécurité,
                    stockage (noms de fichiers aléatoires), throttling, audit, pages d'erreur
comptes/            Authentification maison, profils, recherche, abonnements (vues)
social/             Publications, images, likes, commentaires, stories, signalements
messagerie/         Conversations privées, messages, présence en ligne
notifications/      Centre de notifications, regroupement
administration/     Zone d'administration sur mesure (tableau de bord, modération,
                    exports CSV, journal d'audit)
templates/          Gabarits HTML écrits à la main (aucun gabarit Django par défaut)
static/css/         variables.css (thème clair/sombre) + main.css (design system unique)
static/js/          app.js (AJAX natif : likes, commentaires, thème, notifications)
```

**Aucun formulaire Django (`django.forms`) et aucune interface `django.contrib.admin`
ne sont utilisés**, conformément à la consigne de l'enseignant (section 3.2 du CDC).
Toute validation serveur est centralisée dans `noyau/validation.py`.

## 5. Sécurité (section 4 du CDC)

- Administration non exposée : `/admin/`, `/django-admin/`, etc. renvoient une page 404
  personnalisée, jamais un formulaire de connexion (SEC-01).
- Préfixe d'administration défini par variable d'environnement (`ADMIN_URL_PREFIX`, SEC-02).
- Contrôle de rôle serveur sur chaque vue d'administration (SEC-03) et sur chaque action
  (lecture/modification/suppression) au niveau objet (SEC-12).
- Anti force-brute : 5 échecs → blocage 15 minutes, par identifiant et par IP (SEC-04).
- Mots de passe hachés (PBKDF2, défaut Django), 8 caractères min. client / 12 admin (SEC-05).
- Session admin expirée après 30 minutes d'inactivité (SEC-06).
- Cookies sécurisés, jeton CSRF obligatoire sur tout formulaire et requête AJAX d'écriture
  (SEC-07, SEC-08).
- `DEBUG`, `SECRET_KEY`, préfixe admin : exclusivement via variables d'environnement (SEC-09).
- En-têtes de sécurité (CSP, nosniff, anti-clickjacking, Referrer-Policy) (SEC-10).
- Validation serveur systématique, ORM uniquement, pas de SQL concaténé (SEC-11).
- Téléversement d'images : contrôle du contenu binaire réel (pas de l'extension), 2 Mo max,
  nom de fichier régénéré aléatoirement (SEC-13).
- Téléchargement d'image soumis à l'autorisation du publieur, vérifiée **côté serveur**
  (`social/views.py::telecharger_image`), pas seulement masquée côté interface (SEC-14).
- Export CSV : jamais de mot de passe/hachage, neutralisation de l'injection de formule
  (`=`, `+`, `-`, `@`) (SEC-15).
- Limitation de débit sur connexion, inscription, publications, likes, commentaires et
  messages (`noyau/throttle.py`) (SEC-16).
- Pages d'erreur personnalisées (400/403/404/500), aucune trace technique affichée (SEC-17).
- Comptes bloqués/inactifs : sessions invalidées immédiatement (SEC-18).
- Journal d'audit de toute action d'administration sensible (`noyau/models.py::AuditLog`,
  consultable depuis la zone admin) (SEC-19).
- Dépendances figées dans `requirements.txt`, aucun secret dans le dépôt (`.env` exclu via
  `.gitignore`) (SEC-21).

### Tests de sécurité manuels (section 4.3)

| Test                                                         | Résultat attendu |
|----------------------------------------------------------------|-------------------|
| Visiter `/admin/`, `/admin/login/`, `/django-admin/`           | 404 personnalisée |
| Client connecté visite l'URL d'administration                  | 404 |
| Modifier l'identifiant d'une publication/commentaire d'autrui dans l'URL | Action refusée (403) |
| Soumettre un formulaire sans jeton CSRF                        | Requête refusée (403) |
| Téléverser un script renommé en `.jpg`                         | Fichier refusé (contrôle du contenu réel) |
| 6 tentatives de connexion erronées                              | Connexion suspendue 15 min |
| Appeler l'URL de téléchargement d'une image non autorisée      | Accès refusé (403) |
| Provoquer une erreur avec `DEBUG=False`                         | Aucune trace technique affichée |

## 6. Sauvegarde des données (NFR-07)

```bash
# Exporter toutes les données de l'application (hors tables système Django)
python manage.py dumpdata comptes social messagerie notifications administration noyau \
    --indent 2 > sauvegarde.json

# Restaurer
python manage.py loaddata sauvegarde.json
```

## 7. Périmètre livré

Le MVP (section 13 du CDC) est intégralement implémenté. Bonus livrés : neutralisation de
l'injection CSV (SEC-15), suppression de conversation pour soi (CLI-MES-07, CLI-SIG assimilés).
Bonus non livrés dans cette itération (hors périmètre MVP, cf. section 13.1) : authentification
TOTP admin (SEC-06), temps réel WebSocket/Channels (SEC-20, CLI-NOT-03/CLI-MES-06), visionneuse
plein écran et historique des stories (CLI-STO-03/04/05), republication d'image seule
(CLI-IMG-03/CLI-PUB-06), graphiques du tableau de bord (ADM-STA-02/03), tests unitaires
automatisés (NFR-08).

## 8. Commandes utiles

```bash
python manage.py check --deploy     # vérification avant mise en production (SEC-09/NFR-06)
python manage.py test               # lancer les tests
python manage.py createsuperuser    # à éviter : préférer create_superuser via le shell (voir §2)
```

## 9. Déploiement en production

Voir [`DEPLOIEMENT.md`](./DEPLOIEMENT.md) : guide pas à pas pour héberger Brigi+ sur Render
avec une base PostgreSQL managée (gratuit pour démarrer). Le projet contient déjà tout le
nécessaire (`render.yaml`, `build.sh`, `whitenoise`, `gunicorn`, `psycopg`) ; ce fichier
explique comment les relier.
