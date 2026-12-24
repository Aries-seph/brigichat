from django.conf import settings
from django.db import models
from django.utils import timezone


def chemin_image_post(instance, filename):
    return f"posts/{instance.post.author_id}/{filename}"


class Post(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="publications")
    text = models.CharField("texte", max_length=2000, blank=True)
    created_at = models.DateTimeField("créé le", default=timezone.now)
    updated_at = models.DateTimeField("modifié le", null=True, blank=True)
    allow_download = models.BooleanField("autoriser le téléchargement des images", default=True)
    allow_repost = models.BooleanField("autoriser la republication", default=True)
    is_deleted = models.BooleanField("supprimé", default=False)  # suppression logique (modèle de données §8)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["-created_at"])]

    def __str__(self):
        return f"Publication #{self.pk} de {self.author}"

    @property
    def a_ete_modifie(self):
        return self.updated_at is not None

    @property
    def nb_likes(self):
        return self.likes.count()

    @property
    def nb_commentaires(self):
        return self.comments.filter(is_deleted=False).count()

    @property
    def nb_republications(self):
        return self.republications.count()

    @property
    def coeur_actif(self):
        # Le pouce reste toujours visible ; le cœur rouge apparaît en badge à partir de 10 (CLI-LIK-02).
        return self.nb_likes >= 10


class PostImage(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="images")
    path = models.ImageField("image", upload_to=chemin_image_post)
    order = models.PositiveSmallIntegerField("ordre", default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"Image {self.order} de la publication #{self.post_id}"


class Like(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="likes")
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="likes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "post"], name="unique_like_user_post")]

    def __str__(self):
        return f"{self.user} aime la publication #{self.post_id}"


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="commentaires")
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="reponses"
    )
    text = models.CharField("texte", max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField("supprimé", default=False)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["post", "parent"])]

    def __str__(self):
        return f"Commentaire #{self.pk} sur publication #{self.post_id}"

    @property
    def texte_affiche(self):
        return "Commentaire supprimé" if self.is_deleted else self.text

    @property
    def nb_reponses_directes(self):
        return self.reponses.count()


class Follow(models.Model):
    follower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="abonnements")
    followed = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="abonnes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["follower", "followed"], name="unique_follow"),
            models.CheckConstraint(check=~models.Q(follower=models.F("followed")), name="pas_autoabonnement"),
        ]

    def __str__(self):
        return f"{self.follower} suit {self.followed}"


class Repost(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="republications")
    original_post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="republications")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} republie la publication #{self.original_post_id}"


class Story(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="stories")
    image_path = models.ImageField("image", upload_to="stories/%Y/%m/")
    caption = models.CharField("légende", max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField("expire le")

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = timezone.now() + timezone.timedelta(hours=24)
        super().save(*args, **kwargs)

    @property
    def est_expiree(self):
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"Story #{self.pk} de {self.author}"


class StoryView(models.Model):
    story = models.ForeignKey(Story, on_delete=models.CASCADE, related_name="vues")
    viewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="stories_vues")
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["story", "viewer"], name="unique_story_view")]
