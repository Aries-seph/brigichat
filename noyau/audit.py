import logging

from .models import AuditLog

logger = logging.getLogger("brigiplus.audit")


def ip_client(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def journaliser(request, action, *, target_type="", target_id=None):
    """SEC-19 : enregistre toute action admin sensible (auteur, date, cible, IP)."""
    AuditLog.objects.create(
        actor=request.user if request.user.is_authenticated else None,
        action=action,
        target_type=target_type,
        target_id=target_id,
        ip=ip_client(request),
    )
    logger.info("AUDIT %s by %s on %s#%s", action, request.user, target_type, target_id)
