from django.utils import timezone


class EnTetesSecuriteMiddleware:
    """Ajoute les en-têtes de sécurité (SEC-10) : CSP, nosniff, anti-clickjacking, referrer-policy.

    SecurityMiddleware de Django gère déjà nosniff / referrer-policy / HSTS (voir settings.py) ;
    ce middleware maison n'ajoute que la CSP, que Django ne fournit pas nativement.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        from django.conf import settings
        self.csp = getattr(settings, "CONTENT_SECURITY_POLICY", "")

    def __call__(self, request):
        response = self.get_response(request)
        if self.csp:
            response["Content-Security-Policy"] = self.csp
        return response


class DernierActiviteMiddleware:
    """Met à jour Utilisateur.derniere_activite pour le statut de présence (CLI-MES-05)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            # Écriture légère, limitée pour éviter une requête UPDATE à chaque requête HTTP.
            now = timezone.now()
            derniere = user.derniere_activite
            if derniere is None or (now - derniere).total_seconds() > 60:
                # `request.user` est un SimpleLazyObject : type(user) renverrait cette classe
                # proxy et non le modèle réel. `user.__class__` est en revanche redirigé par
                # SimpleLazyObject vers la classe de l'objet enveloppé (Utilisateur).
                user.__class__.objects.filter(pk=user.pk).update(derniere_activite=now)
        return response
