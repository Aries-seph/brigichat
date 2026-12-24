from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from comptes.models import Utilisateur
from . import validation


class ValidationImageTests(TestCase):
    """SEC-13 : contrôle du contenu réel du fichier, pas de l'extension déclarée."""

    def test_script_renomme_en_jpg_est_refuse(self):
        faux_fichier = SimpleUploadedFile(
            "script.jpg", b"#!/bin/sh\necho hack", content_type="image/jpeg"
        )
        erreurs = validation.valider_image_televersee(faux_fichier, max_octets=2 * 1024 * 1024)
        self.assertTrue(erreurs)

    def test_vraie_image_jpeg_est_acceptee(self):
        entete_jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 100
        vrai_fichier = SimpleUploadedFile("photo.jpg", entete_jpeg, content_type="image/jpeg")
        erreurs = validation.valider_image_televersee(vrai_fichier, max_octets=2 * 1024 * 1024)
        self.assertEqual(erreurs, [])


class AccesAdministrationTests(TestCase):
    """SEC-01/SEC-03 : l'administration n'est jamais exposée à un visiteur ou un client."""

    def setUp(self):
        self.client_utilisateur = Utilisateur.objects.create_user(
            "clientlambda", "clientlambda@test.local", "motdepasse123"
        )

    def test_visiteur_anonyme_recoit_404_sur_le_tableau_de_bord(self):
        reponse = self.client.get(reverse("administration:tableau_bord"))
        self.assertEqual(reponse.status_code, 404)

    def test_client_connecte_recoit_404_sur_le_tableau_de_bord(self):
        self.client.force_login(self.client_utilisateur)
        reponse = self.client.get(reverse("administration:tableau_bord"))
        self.assertEqual(reponse.status_code, 404)

    def test_urls_django_admin_par_defaut_renvoient_404(self):
        for chemin in ("/admin/", "/admin/login/", "/django-admin/"):
            with self.subTest(chemin=chemin):
                reponse = self.client.get(chemin)
                self.assertEqual(reponse.status_code, 404)
