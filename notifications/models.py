from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Type(models.TextChoices):
        LIKE = "like", "Like"
        COMMENT = "comment", "Commentaire"
        REPLY = "reply", "Réponse"
        FOLLOW = "follow", "Abonnement"
        REPOST = "repost", "Republication"
        NEW_POST = "new_post", "Nouvelle publication"
        MESSAGE = "message", "Message"

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField(max_length=20, choices=Type.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications_emises",
        null=True, blank=True,
    )
    target_type = models.CharField(max_length=30)   # ex. "post", "comment"
    target_id = models.PositiveIntegerField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    # Regroupement CLI-NOT-04 ("A, B et 3 autres personnes…") : compteur d'acteurs fusionnés.
    acteurs_supplementaires = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["recipient", "is_read", "-created_at"])]

    def __str__(self):
        return f"Notification #{self.pk} pour {self.recipient}"
