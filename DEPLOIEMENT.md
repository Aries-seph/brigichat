# Déploiement en production — Brigi+ Chat

Ce guide déploie Brigi+ sur **Render** (hébergeur gratuit pour démarrer, PostgreSQL managé
inclus, aucun serveur à administrer soi-même — pas de Nginx/Gunicorn à configurer à la main).
Le code est prêt pour ça : base de données PostgreSQL (section 3.1 du CDC), fichiers statiques
servis par WhiteNoise, serveur WSGI Gunicorn.

Tout ce qui suit a été testé localement avant d'être écrit : build complet (`./build.sh`),
migrations contre un vrai PostgreSQL, démarrage avec Gunicorn, et vérification en navigateur
réel (connexion, en-têtes de sécurité, zone d'administration bien masquée en 404).

## 1. Mettre le code sur GitHub

Render déploie depuis un dépôt Git. Si ce n'est pas déjà fait :

```
git remote add origin https://github.com/<ton-compte>/brigiplus.git
git push -u origin master
```

(Le dépôt peut être privé — Render te laissera l'y connecter depuis ton compte GitHub.)

## 2. Créer le Blueprint sur Render

Un fichier `render.yaml` est déjà dans le projet : il décrit à Render qu'il faut créer **un
service web** + **une base PostgreSQL gratuite**, et les relier automatiquement.

1. Va sur [render.com](https://render.com), crée un compte (gratuit, pas de carte bancaire
   nécessaire pour le plan gratuit).
2. Dans le tableau de bord : **New > Blueprint**.
3. Choisis ton dépôt `brigiplus`. Render détecte le `render.yaml` et te propose de créer :
   - `brigiplus-db` (PostgreSQL)
   - `brigiplus` (service web)
4. Il va te demander de remplir plusieurs variables manuellement (marquées `sync: false` dans
   le fichier) :
   - `ADMIN_URL_PREFIX` : choisis un préfixe secret à toi (pas `admin`, pas facile à deviner —
     ex. `backoffice-x7k2`). Ne le partage qu'avec les personnes qui doivent administrer.
   - `CSRF_TRUSTED_ORIGINS` : laisse vide pour l'instant, tu la rempliras à l'étape 3 une fois
     l'URL connue.
   - `ADMIN_USERNAME`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` : les identifiants de ton tout premier
     compte administrateur (mot de passe d'au moins 12 caractères). **Le plan gratuit de
     Render n'offre pas d'accès Shell**, donc ce compte est créé automatiquement au moment du
     build à partir de ces trois variables (voir `build.sh` /
     `comptes/management/commands/creer_admin_initial.py`) — rejouer un build ne recrée pas le
     compte s'il existe déjà, c'est sans risque.
5. Clique sur **Apply**. Render construit l'image (`build.sh` : installe les dépendances,
   collecte les fichiers statiques, applique les migrations) et démarre le service.

Le `SECRET_KEY` est généré automatiquement et en toute sécurité par Render
(`generateValue: true` dans le `render.yaml`) — tu n'as rien à faire pour celui-là.

## 3. Récupérer l'URL et la compléter

Une fois le déploiement terminé, Render affiche une URL du type :

```
https://brigiplus-xxxx.onrender.com
```

Retourne dans **Environment** sur le service `brigiplus` et mets à jour :

```
CSRF_TRUSTED_ORIGINS=https://brigiplus-xxxx.onrender.com
```

(sans cette valeur, les formulaires — connexion, publication, message — seraient refusés par
protection CSRF, puisque Django ne connaît pas encore ce domaine comme étant le tien.)

Sauvegarde : Render redéploie automatiquement.

## 4. Créer le premier compte administrateur

Si `ADMIN_USERNAME` / `ADMIN_EMAIL` / `ADMIN_PASSWORD` ont été remplies à l'étape 2, le compte
a déjà été créé automatiquement pendant le build — regarde les logs de build, tu dois voir :
```
creer_admin_initial : compte administrateur '...' créé.
```
Connecte-toi directement sur `https://brigiplus-xxxx.onrender.com/<ton-prefixe-admin>/`.

Si tu ne les avais pas encore remplies : va dans **Environment**, ajoute les trois variables,
sauvegarde (Render redéploie automatiquement, ce qui relance `build.sh` et donc la création du
compte). Une fois connecté, tu peux retirer `ADMIN_PASSWORD` des variables d'environnement si
tu préfères ne pas la laisser stockée en clair sur le long terme — la commande ne la redemandera
pas tant que le compte existe déjà.

*(Si un jour tu passes sur un plan payant avec Shell, `python manage.py createsuperuser` reste
disponible en complément.)*

## 5. Vérifications après mise en ligne

```
python manage.py check --deploy
```

(à lancer depuis le Shell Render) doit ressortir sans avertissement si `SECRET_KEY`,
`SECURE_SSL_REDIRECT=True` (déjà positionné par défaut) et `DEBUG=False` sont bien en place —
c'est le cas par défaut dans `render.yaml`.

Teste ensuite dans un navigateur :
- Créer un compte, se connecter, publier, commenter, liker, suivre quelqu'un.
- Vérifier que `https://brigiplus-xxxx.onrender.com/<prefixe-admin-au-hasard>/` renvoie bien
  une page 404 (pas de fuite d'existence de la zone d'administration).

## À savoir sur le plan gratuit Render

- **Le service web s'endort après 15 minutes d'inactivité** et met ~30 à 50 secondes à se
  réveiller au prochain visiteur. Pour une démo ou un projet étudiant c'est généralement
  acceptable ; pour un usage réel continu, il faudra passer sur un plan payant (quelques
  dollars/mois) pour désactiver la mise en veille.
- **Le disque du service web est éphémère** : les images téléversées par les utilisateurs
  (`media/`) seraient perdues à chaque redéploiement ou redémarrage. Deux options si ça devient
  un problème :
  1. Passer sur un plan Render avec disque persistant (payant), ou
  2. Stocker les médias sur un service de stockage d'objets externe (ex. Cloudflare R2,
     compatible S3, qui a un plan gratuit généreux) — on peut faire cette évolution plus tard
     sans tout reprendre, si tu en as besoin.
- **La base PostgreSQL gratuite expire après 90 jours** (limite Render), après quoi il faut en
  recréer une (et réimporter les données si tu veux les garder). Pour un projet qui doit durer,
  prévoir de passer sur le plan payant avant l'échéance, ou faire des sauvegardes régulières
  (`pg_dump`, accessible via l'URL de connexion externe que Render fournit dans l'onglet de la
  base de données).

## Variables d'environnement à connaître (résumé)

| Variable | Rôle |
|---|---|
| `SECRET_KEY` | généré automatiquement par Render |
| `DEBUG` | doit rester `False` en production |
| `ALLOWED_HOSTS` | `.onrender.com` (déjà dans `render.yaml`) |
| `ADMIN_URL_PREFIX` | ton préfixe secret, à choisir toi-même |
| `DATABASE_URL` | remplie automatiquement par Render (liaison base ↔ service) |
| `CSRF_TRUSTED_ORIGINS` | ton URL `https://...` une fois connue |
| `SECURE_SSL_REDIRECT` | `True` en production |

## Mettre à jour le site après un nouveau commit

Render redéploie automatiquement à chaque `git push` sur la branche connectée — rien à faire
manuellement, les migrations tournent via `build.sh` à chaque build.
