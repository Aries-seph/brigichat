from django.conf import settings
from django.db import models


class Conversation(models.Model):
    user1 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations_1")
    user2 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations_2")
    created_at = models.DateTimeField(auto_now_add=True)
    # CLI-MES-07 (bonus) : suppression pour soi uniquement.
    masquee_pour_user1 = models.BooleanField(default=False)
    masquee_pour_user2 = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user1", "user2"], name="unique_conversation_paire")]

    def autre_participant(self, utilisateur):
        return self.user2 if utilisateur == self.user1 else self.user1

    def masquee_pour(self, utilisateur):
        return self.masquee_pour_user1 if utilisateur == self.user1 else self.masquee_pour_user2

    def __str__(self):
        return f"Conversation #{self.pk} ({self.user1} ↔ {self.user2})"


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="messages_envoyes")
    text = models.CharField(max_length=1000)
    sent_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["sent_at"]
        indexes = [models.Index(fields=["conversation", "sent_at"])]

    def __str__(self):
        return f"Message #{self.pk} de {self.sender}"
