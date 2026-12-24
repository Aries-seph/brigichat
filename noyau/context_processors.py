def theme_et_notifications(request):
    """Injecte dans tous les templates : le thème choisi (cookie) et le compteur de
    notifications non lues (cloche, CLI-NOT-01), sans requête superflue si anonyme."""
    theme = request.COOKIES.get("theme", "clair")
    if theme not in ("clair", "sombre"):
        theme = "clair"

    notifications_non_lues = 0
    messages_non_lus = 0
    signalements_non_traites = 0

    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        notifications_non_lues = user.notifications.filter(is_read=False).count()
        if not user.est_admin:
            from messagerie.models import Message
            messages_non_lus = (
                Message.objects.filter(conversation__user1=user, is_read=False)
                .exclude(sender=user).count()
                + Message.objects.filter(conversation__user2=user, is_read=False)
                .exclude(sender=user).count()
            )
        else:
            from administration.models import Report
            signalements_non_traites = Report.objects.filter(status=Report.Statut.NON_TRAITE).count()

    # Section active du menu admin, déduite de l'URL (évite de la passer dans chaque vue).
    section_admin = ""
    chemin = request.path
    if "/utilisateurs" in chemin:
        section_admin = "utilisateurs"
    elif "/signalements" in chemin:
        section_admin = "signalements"
    elif "/journal-audit" in chemin:
        section_admin = "audit"
    elif "/tableau-de-bord" in chemin:
        section_admin = "tableau_bord"

    return {
        "theme_actuel": theme,
        "notifications_non_lues": notifications_non_lues,
        "messages_non_lus": messages_non_lus,
        "signalements_non_traites": signalements_non_traites,
        "section": section_admin,
    }
