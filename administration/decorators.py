from functools import wraps

from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone

from django.conf import settings


def role_admin_requis(vue):
    """SEC-03 : toute vue d'administration vérifie le rôle admin côté serveur.
    Visiteur ou client → 404 (jamais un indice que la zone existe, ADM-ACC-03)."""

    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.est_admin:
            raise Http404()
        return vue(request, *args, **kwargs)

    return enveloppe


def verifier_session_admin(vue):
    """ADM-ACC-04 / SEC-06 : expiration de session admin après 30 min d'inactivité."""

    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        derniere = request.session.get("admin_derniere_action")
        maintenant = timezone.now().timestamp()
        if derniere is not None and (maintenant - derniere) > settings.ADMIN_SESSION_IDLE_TIMEOUT:
            from django.contrib.auth import logout
            logout(request)
            return redirect("administration:connexion")
        request.session["admin_derniere_action"] = maintenant
        return vue(request, *args, **kwargs)

    return enveloppe
