"""Anti force-brute (SEC-04) : 5 échecs consécutifs → blocage 15 minutes, par identifiant ET par IP."""

from django.conf import settings
from django.utils import timezone

from .models import LoginAttempt


def ip_client(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "0.0.0.0")


def _fenetre_bloquee(identifier):
    seuil = timezone.now() - timezone.timedelta(seconds=settings.BRUTE_FORCE_BLOCAGE_SECONDES)
    recentes = list(
        LoginAttempt.objects.filter(identifier=identifier, attempted_at__gte=seuil).order_by("-attempted_at")
    )
    if len(recentes) < settings.BRUTE_FORCE_MAX_ECHECS:
        return False
    dernieres = recentes[: settings.BRUTE_FORCE_MAX_ECHECS]
    return all(not tentative.success for tentative in dernieres)


def est_bloque(request, username):
    """Vrai si le compte OU l'IP est actuellement en période de blocage."""
    return _fenetre_bloquee(username) or _fenetre_bloquee(ip_client(request))


def enregistrer_tentative(request, username, succes):
    LoginAttempt.objects.create(identifier=username, success=succes)
    LoginAttempt.objects.create(identifier=ip_client(request), success=succes)
