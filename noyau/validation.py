"""
Validation serveur centralisée (section 3.2 du CDC).

Puisque django.forms est interdit, TOUTE validation d'entrée utilisateur passe par ce module.
Chaque fonction renvoie une liste de messages d'erreur en français (liste vide = valide).
Les vues appellent ces fonctions puis remontent les erreurs dans le contexte du template.
"""

import re
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password as _validate_password_django

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def valider_nom_utilisateur(valeur):
    erreurs = []
    if not valeur:
        erreurs.append("Le nom d'utilisateur est obligatoire.")
    elif not USERNAME_RE.match(valeur):
        erreurs.append(
            "Le nom d'utilisateur doit contenir entre 3 et 30 caractères : lettres, chiffres, "
            "points ou underscores uniquement."
        )
    return erreurs


def valider_email(valeur):
    erreurs = []
    if not valeur:
        erreurs.append("L'e-mail est obligatoire.")
    elif not EMAIL_RE.match(valeur):
        erreurs.append("Le format de l'e-mail est invalide.")
    return erreurs


def valider_mot_de_passe(valeur, *, est_admin=False, utilisateur=None):
    erreurs = []
    longueur_min = 12 if est_admin else 8
    if not valeur:
        erreurs.append("Le mot de passe est obligatoire.")
        return erreurs
    if len(valeur) < longueur_min:
        erreurs.append(f"Le mot de passe doit contenir au moins {longueur_min} caractères.")
    try:
        _validate_password_django(valeur, user=utilisateur)
    except ValidationError as exc:
        erreurs.extend(exc.messages)
    return erreurs


def valider_texte(valeur, *, champ, max_longueur, obligatoire=True):
    erreurs = []
    valeur = (valeur or "").strip()
    if obligatoire and not valeur:
        erreurs.append(f"{champ} ne peut pas être vide.")
    if len(valeur) > max_longueur:
        erreurs.append(f"{champ} ne doit pas dépasser {max_longueur} caractères.")
    return erreurs


def valider_choix(valeur, *, champ, choix_valides):
    if valeur not in choix_valides:
        return [f"{champ} : valeur non autorisée."]
    return []


def valider_image_televersee(fichier, *, max_octets):
    """SEC-13 : contrôle sur le contenu réel (signature binaire), pas sur l'extension."""
    from django.conf import settings
    erreurs = []
    if fichier is None:
        return erreurs

    if fichier.size > max_octets:
        erreurs.append(f"L'image dépasse la taille maximale autorisée ({max_octets // (1024*1024)} Mo).")

    fichier.seek(0)
    entete = fichier.read(12)
    fichier.seek(0)

    est_jpeg = entete[:3] == b"\xff\xd8\xff"
    est_png = entete[:8] == b"\x89PNG\r\n\x1a\n"

    if not (est_jpeg or est_png):
        erreurs.append("Seuls les formats JPG et PNG sont acceptés (contrôle du contenu réel du fichier).")
    else:
        content_type = "image/jpeg" if est_jpeg else "image/png"
        if content_type not in settings.ALLOWED_IMAGE_CONTENT_TYPES:
            erreurs.append("Format d'image non autorisé.")

    return erreurs
