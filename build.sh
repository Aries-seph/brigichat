#!/usr/bin/env bash
# Script de build pour l'hébergeur (ex. Render : "Build Command" = ./build.sh)
set -o errexit

pip install -r requirements.txt

python manage.py collectstatic --no-input
python manage.py migrate

# Crée le premier compte administrateur si ADMIN_USERNAME/ADMIN_EMAIL/ADMIN_PASSWORD sont
# définis (utile sur un plan gratuit sans accès shell) ; sans effet si le compte existe déjà.
python manage.py creer_admin_initial
