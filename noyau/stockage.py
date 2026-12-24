"""Nommage aléatoire des fichiers téléversés (SEC-13) : jamais le nom d'origine,
qui pourrait contenir un chemin, un script déguisé ou des informations sensibles."""

import uuid

from django.utils.deconstruct import deconstructible
from django.utils import timezone


def _extension_sure(nom_original):
    extension = nom_original.rsplit(".", 1)[-1].lower() if "." in nom_original else ""
    return extension if extension in ("jpg", "jpeg", "png") else "jpg"


@deconstructible
class chemin_aleatoire:
    """Callable utilisable comme `upload_to`, sérialisable dans les migrations
    (une closure ne l'est pas) : régénère systématiquement un nom aléatoire."""

    def __init__(self, sous_dossier):
        self.sous_dossier = sous_dossier

    def __call__(self, instance, filename):
        extension = _extension_sure(filename)
        nom = f"{uuid.uuid4().hex}.{extension}"
        maintenant = timezone.now()
        return f"{self.sous_dossier}/{maintenant:%Y}/{maintenant:%m}/{nom}"

    def __eq__(self, autre):
        return isinstance(autre, chemin_aleatoire) and self.sous_dossier == autre.sous_dossier
