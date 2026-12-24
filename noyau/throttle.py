"""Limitation de débit (SEC-16) sur connexion, inscription, messages, likes, commentaires.

Implémentation maison basée sur le cache Django (LocMemCache par défaut), sans dépendance
externe. Fenêtre glissante simplifiée : on compte les requêtes dans une fenêtre de temps fixe.
"""

from functools import wraps

from django.core.cache import cache
from django.http import HttpResponse, JsonResponse


def ip_client(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "0.0.0.0")


def limiter_debit(*, cle, max_requetes, fenetre_secondes):
    """Décorateur : au-delà de `max_requetes` par `fenetre_secondes` pour une IP donnée,
    renvoie 429. `cle` identifie l'action limitée (ex. "inscription", "like")."""

    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            identifiant = f"throttle:{cle}:{ip_client(request)}"
            compteur = cache.get(identifiant, 0)
            if compteur >= max_requetes:
                message = "Trop de requêtes. Merci de patienter avant de réessayer."
                if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.content_type == "multipart/form-data" and request.path.endswith(("/like/", "/commenter/", "/envoyer/")):
                    return JsonResponse({"erreurs": [message]}, status=429)
                return HttpResponse(message, status=429, content_type="text/plain; charset=utf-8")
            cache.set(identifiant, compteur + 1, timeout=fenetre_secondes)
            return vue(request, *args, **kwargs)

        return enveloppe

    return decorateur
