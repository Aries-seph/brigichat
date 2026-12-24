"""Jeu de données de démonstration (livrable section 11.1).

Usage : python manage.py seed_demo
Crée quelques comptes clients, un compte administrateur, des publications,
des commentaires hiérarchiques, des abonnements et une conversation de test.
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from administration.models import Report
from comptes.models import Profile, Utilisateur
from messagerie.models import Conversation, Message
from social.models import Comment, Follow, Like, Post


class Command(BaseCommand):
    help = "Crée un jeu de données de démonstration pour Brigi+ Chat."

    def handle(self, *args, **options):
        if Utilisateur.objects.filter(username="admin_demo").exists():
            self.stdout.write(self.style.WARNING("Les données de démonstration existent déjà."))
            return

        admin = Utilisateur.objects.create_superuser(
            username="admin_demo", email="admin_demo@brigiplus.local", password="DemoAdmin2026!"
        )

        donnees_clients = [
            ("alice", "alice@brigiplus.local", "J'apprends Django et j'adore partager mes progrès."),
            ("boris", "boris@brigiplus.local", "Développeur freelance, passionné de vidéo."),
            ("chloe", "chloe@brigiplus.local", "Étudiante en informatique à Pointe-Noire."),
        ]
        clients = []
        for username, email, bio in donnees_clients:
            u = Utilisateur.objects.create_user(username=username, email=email, password="DemoClient2026!")
            Profile.objects.create(user=u, bio=bio, city="Pointe-Noire")
            clients.append(u)

        alice, boris, chloe = clients

        post1 = Post.objects.create(author=alice, text="Mon premier échec en programmation s'est transformé en apprentissage. Brigi+ avait raison !")
        post2 = Post.objects.create(author=boris, text="Nouvelle vidéo montée aujourd'hui, un vrai plaisir malgré les galères de rendu.")
        post3 = Post.objects.create(author=chloe, text="Qui d'autre révise les commentaires hiérarchiques pour le projet Django ? 😄")

        for u in (boris, chloe):
            Like.objects.get_or_create(user=u, post=post1)
        Like.objects.get_or_create(user=alice, post=post2)

        c1 = Comment.objects.create(post=post1, author=boris, text="Courage, on est tous passés par là !")
        Comment.objects.create(post=post1, author=chloe, parent=c1, text="Exactement, l'échec fait partie du chemin.")

        Follow.objects.get_or_create(follower=chloe, followed=alice)
        Follow.objects.get_or_create(follower=boris, followed=alice)

        u1, u2 = sorted([alice, boris], key=lambda u: u.pk)
        conversation = Conversation.objects.create(user1=u1, user2=u2)
        Message.objects.create(conversation=conversation, sender=alice, text="Salut Boris, prêt pour la soutenance ?")
        Message.objects.create(conversation=conversation, sender=boris, text="Presque ! Encore deux-trois tests à finir.")

        Report.objects.create(
            reporter=chloe, target_type="post", target_id=post3.pk,
            reason=Report.Motif.AUTRE, detail="Signalement de démonstration (non réel)."
        )

        self.stdout.write(self.style.SUCCESS(
            "Jeu de données créé : admin_demo/DemoAdmin2026! et alice, boris, chloe / DemoClient2026!"
        ))
