from django.conf import settings
from django.db import models


class Report(models.Model):
    class Motif(models.TextChoices):
        SPAM = "spam", "Spam"
        HARCELEMENT = "harcelement", "Harcèlement"
        CONTENU_ILLICITE = "illicite", "Contenu illicite"
        AUTRE = "autre", "Autre"

    class Statut(models.TextChoices):
        NON_TRAITE = "non_traite", "Non traité"
        TRAITE = "traite", "Traité"
        REJETE = "rejete", "Rejeté"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="signalements")
    target_type = models.CharField(max_length=20)   # "post" | "comment" | "profile"
    target_id = models.PositiveIntegerField()
    reason = models.CharField(max_length=20, choices=Motif.choices)
    detail = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, choices=Statut.choices, default=Statut.NON_TRAITE)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="signalements_traites"
    )
    handled_at = models.DateTimeField(null=True, blank=True)
    note_admin = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["reporter", "target_type", "target_id"], name="unique_signalement")
        ]

    def __str__(self):
        return f"Signalement #{self.pk} ({self.get_reason_display()}) — {self.get_status_display()}"
