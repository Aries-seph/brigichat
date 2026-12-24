from django.test import TestCase
from django.urls import reverse
from django.db import IntegrityError, transaction

from comptes.models import Utilisateur
from .models import Comment, Follow, Like, Post


class ReglesLikeTests(TestCase):
    """CLI-LIK-01/02/04 : unicité du like, bascule, seuil du cœur rouge."""

    def setUp(self):
        self.auteur = Utilisateur.objects.create_user("auteur", "auteur@test.local", "motdepasse123")
        self.lecteur = Utilisateur.objects.create_user("lecteur", "lecteur@test.local", "motdepasse123")
        self.post = Post.objects.create(author=self.auteur, text="Un contenu de test")

    def test_unicite_like_en_base(self):
        Like.objects.create(user=self.lecteur, post=self.post)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Like.objects.create(user=self.lecteur, post=self.post)

    def test_bascule_like_via_la_vue(self):
        self.client.force_login(self.lecteur)
        url = reverse("social:basculer_like", args=[self.post.pk])
        reponse = self.client.post(url)
        self.assertEqual(reponse.json()["aime"], True)
        reponse2 = self.client.post(url)
        self.assertEqual(reponse2.json()["aime"], False)

    def test_coeur_rouge_apparait_a_dix_likes(self):
        self.assertFalse(self.post.coeur_actif)
        for i in range(10):
            u = Utilisateur.objects.create_user(f"u{i}", f"u{i}@test.local", "motdepasse123")
            Like.objects.create(user=u, post=self.post)
        self.assertTrue(self.post.coeur_actif)


class ReglesCommentaireTests(TestCase):
    """CLI-COM : hiérarchie sans limite de profondeur, suppression logique si réponses."""

    def setUp(self):
        self.auteur = Utilisateur.objects.create_user("auteur2", "auteur2@test.local", "motdepasse123")
        self.autre = Utilisateur.objects.create_user("autre2", "autre2@test.local", "motdepasse123")
        self.post = Post.objects.create(author=self.auteur, text="Publication à commenter")

    def test_reponse_rattachee_au_parent(self):
        parent = Comment.objects.create(post=self.post, author=self.auteur, text="Premier niveau")
        enfant = Comment.objects.create(post=self.post, author=self.autre, parent=parent, text="Réponse")
        self.assertEqual(enfant.parent_id, parent.pk)
        self.assertEqual(parent.nb_reponses_directes, 1)

    def test_suppression_logique_si_reponses_existantes(self):
        parent = Comment.objects.create(post=self.post, author=self.auteur, text="À supprimer")
        Comment.objects.create(post=self.post, author=self.autre, parent=parent, text="Une réponse")

        self.client.force_login(self.auteur)
        url = reverse("social:supprimer_commentaire", args=[parent.pk])
        self.client.post(url)

        parent.refresh_from_db()
        self.assertTrue(parent.is_deleted)
        self.assertEqual(parent.texte_affiche, "Commentaire supprimé")
        # L'arbre est préservé : la réponse existe toujours.
        self.assertTrue(Comment.objects.filter(parent=parent).exists())

    def test_suppression_definitive_si_pas_de_reponse(self):
        seul = Comment.objects.create(post=self.post, author=self.auteur, text="Isolé")
        self.client.force_login(self.auteur)
        self.client.post(reverse("social:supprimer_commentaire", args=[seul.pk]))
        self.assertFalse(Comment.objects.filter(pk=seul.pk).exists())


class AutorisationsTests(TestCase):
    """SEC-12 : autorisations au niveau objet — on ne peut agir que sur son propre contenu."""

    def setUp(self):
        self.proprietaire = Utilisateur.objects.create_user("proprio", "proprio@test.local", "motdepasse123")
        self.intrus = Utilisateur.objects.create_user("intrus", "intrus@test.local", "motdepasse123")
        self.post = Post.objects.create(author=self.proprietaire, text="Contenu protégé")

    def test_un_tiers_ne_peut_pas_modifier_la_publication_dautrui(self):
        self.client.force_login(self.intrus)
        url = reverse("social:modifier_publication", args=[self.post.pk])
        reponse = self.client.post(url, {"text": "Texte modifié par un intrus"})
        self.assertEqual(reponse.status_code, 403)
        self.post.refresh_from_db()
        self.assertEqual(self.post.text, "Contenu protégé")

    def test_un_tiers_ne_peut_pas_supprimer_la_publication_dautrui(self):
        self.client.force_login(self.intrus)
        url = reverse("social:supprimer_publication", args=[self.post.pk])
        reponse = self.client.post(url)
        self.assertEqual(reponse.status_code, 403)
        self.post.refresh_from_db()
        self.assertFalse(self.post.is_deleted)


class ReglesAbonnementTests(TestCase):
    """CLI-ABO-01 : pas d'auto-abonnement, pas de doublon."""

    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user("soliste", "soliste@test.local", "motdepasse123")

    def test_auto_abonnement_interdit_en_base(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Follow.objects.create(follower=self.utilisateur, followed=self.utilisateur)

    def test_auto_abonnement_refuse_par_la_vue(self):
        self.client.force_login(self.utilisateur)
        url = reverse("social:basculer_abonnement", args=[self.utilisateur.username])
        reponse = self.client.post(url)
        self.assertEqual(reponse.status_code, 403)
