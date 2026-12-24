from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from noyau import views as noyau_views

urlpatterns = [
    path("", include("comptes.urls")),
    path("fil/", include("social.urls")),
    path("messagerie/", include("messagerie.urls")),
    path("notifications/", include("notifications.urls")),
    # SEC-02 : préfixe non standard, lu depuis la variable d'environnement, jamais "admin/".
    path(f"{settings.ADMIN_URL_PREFIX}/", include("administration.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# SEC-01 / SEC-17 : pages d'erreur personnalisées, aucune trace technique affichée.
handler400 = noyau_views.erreur_400
handler403 = noyau_views.erreur_403
handler404 = noyau_views.erreur_404
handler500 = noyau_views.erreur_500
