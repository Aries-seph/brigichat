"""
Crée (ou vérifie) le premier compte administrateur à partir de variables d'environnement.

Pensé pour les hébergeurs dont le plan gratuit n'offre pas d'accès shell (ex. Render) :
appelée à chaque build (voir build.sh), cette commande est sans danger à répéter —
si le compte existe déjà, elle ne fait rien et le dit simplement.

Variables lues : ADMIN_USERNAME, ADMIN_EMAIL, ADMIN_PASSWORD.
Si l'une d'elles manque, la commande ne fait rien (silencieusement côté build, un message
explicite est tout de même affiché dans les logs).
"""

import os

from django.core.management.base import BaseCommand

from comptes.models import Utilisateur


class Command(BaseCommand):
    help = "Crée le compte administrateur initial depuis ADMIN_USERNAME/ADMIN_EMAIL/ADMIN_PASSWORD."

    def handle(self, *args, **options):
        username = os.environ.get("ADMIN_USERNAME", "").strip()
        email = os.environ.get("ADMIN_EMAIL", "").strip()
        password = os.environ.get("ADMIN_PASSWORD", "")

        if not (username and email and password):
            self.stdout.write(
                "creer_admin_initial : variables ADMIN_USERNAME/ADMIN_EMAIL/ADMIN_PASSWORD "
                "non définies, aucune action."
            )
            return

        if Utilisateur.objects.filter(username=username).exists():
            self.stdout.write(f"creer_admin_initial : le compte '{username}' existe déjà, rien à faire.")
            return

        if len(password) < 12:
            self.stdout.write(
                self.style.ERROR(
                    "creer_admin_initial : ADMIN_PASSWORD doit faire au moins 12 caractères "
                    "(règle SEC-05 des comptes administrateurs) — compte non créé."
                )
            )
            return

        Utilisateur.objects.create_superuser(username=username, email=email, password=password)
        self.stdout.write(self.style.SUCCESS(f"creer_admin_initial : compte administrateur '{username}' créé."))
