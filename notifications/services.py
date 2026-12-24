"""Création centralisée des notifications, avec regroupement (CLI-NOT-04)."""

from .models import Notification


def notifier(*, destinataire, type_notification, acteur, cible_type, cible_id):
    # Jamais de notification pour une action sur son propre contenu (CLI-NOT-04).
    if destinataire_id_egal(destinataire, acteur):
        return

    existante = (
        Notification.objects.filter(
            recipient=destinataire,
            type=type_notification,
            target_type=cible_type,
            target_id=cible_id,
            is_read=False,
        )
        .order_by("-created_at")
        .first()
    )
    if existante and existante.actor_id != acteur.pk:
        existante.acteurs_supplementaires += 1
        existante.actor = acteur
        existante.save(update_fields=["acteurs_supplementaires", "actor"])
        return
    if existante and existante.actor_id == acteur.pk:
        return  # déjà notifié par la même personne, pas de doublon

    Notification.objects.create(
        recipient=destinataire,
        type=type_notification,
        actor=acteur,
        target_type=cible_type,
        target_id=cible_id,
    )


def destinataire_id_egal(destinataire, acteur):
    return acteur is not None and destinataire_pk(destinataire) == destinataire_pk(acteur)


def destinataire_pk(utilisateur):
    return utilisateur.pk
