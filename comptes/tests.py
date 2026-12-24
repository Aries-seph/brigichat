from django.test import TestCase
from django.urls import reverse

from .models import Utilisateur
from .securite import enregistrer_tentative, est_bloque


class AuthentificationTests(TestCase):
    """CLI-AUT-01/02/03/05 : inscription, unicité, connexion, compte bloqué."""

    def test_unicite_nom_utilisateur_et_email(self):
        Utilisateur.objects.create_user("marie", "marie@test.local", "motdepasse123")
        reponse = self.client.post(reverse("comptes:inscription"), {
            "username": "marie", "email": "autre@test.local",
            "password": "motdepasse123", "password_confirm": "motdepasse123",
        })
        self.assertContains(reponse, "déjà pris")

    def test_compte_bloque_ne_peut_pas_se_connecter(self):
        u = Utilisateur.objects.create_user("bloque", "bloque@test.local", "motdepasse123")
        u.is_blocked = True
        u.save()
        reponse = self.client.post(reverse("comptes:connexion"), {
            "username": "bloque", "password": "motdepasse123",
        })
        self.assertContains(reponse, "désactivé ou bloqué")
        self.assertFalse(reponse.wsgi_request.user.is_authenticated)


class AntiForceBruteTests(TestCase):
    """SEC-04 : blocage après 5 échecs consécutifs."""

    def test_blocage_apres_cinq_echecs(self):
        from django.test import RequestFactory
        rf = RequestFactory()
        requete = rf.post("/connexion/")

        for _ in range(5):
            enregistrer_tentative(requete, "victime", succes=False)

        self.assertTrue(est_bloque(requete, "victime"))

    def test_pas_de_blocage_sous_le_seuil(self):
        from django.test import RequestFactory
        rf = RequestFactory()
        requete = rf.post("/connexion/")

        for _ in range(4):
            enregistrer_tentative(requete, "presque", succes=False)

        self.assertFalse(est_bloque(requete, "presque"))
