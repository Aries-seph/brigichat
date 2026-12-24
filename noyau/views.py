from django.shortcuts import render


def erreur_400(request, exception=None):
    return render(request, "noyau/erreurs/400.html", status=400)


def erreur_403(request, exception=None):
    return render(request, "noyau/erreurs/403.html", status=403)


def erreur_404(request, exception=None):
    return render(request, "noyau/erreurs/404.html", status=404)


def erreur_500(request):
    # DEBUG=False : aucune trace technique ne doit remonter ici (SEC-17).
    return render(request, "noyau/erreurs/500.html", status=500)
