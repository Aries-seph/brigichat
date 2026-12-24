from django.urls import path

from . import views

app_name = "administration"

urlpatterns = [
    path("", views.connexion_admin, name="connexion"),
    path("deconnexion/", views.deconnexion_admin, name="deconnexion"),
    path("tableau-de-bord/", views.tableau_bord, name="tableau_bord"),
    path("utilisateurs/", views.liste_utilisateurs, name="utilisateurs"),
    path("utilisateurs/<int:user_id>/", views.detail_utilisateur, name="detail_utilisateur"),
    path("utilisateurs/<int:user_id>/blocage/", views.basculer_blocage, name="basculer_blocage"),
    path("utilisateurs/<int:user_id>/desactivation/", views.basculer_desactivation, name="basculer_desactivation"),
    path("utilisateurs/<int:user_id>/supprimer/", views.supprimer_utilisateur, name="supprimer_utilisateur"),
    path("utilisateurs/<int:user_id>/promouvoir/", views.promouvoir_utilisateur, name="promouvoir_utilisateur"),
    path("signalements/", views.liste_signalements, name="signalements"),
    path("signalements/<int:report_id>/traiter/", views.traiter_signalement, name="traiter_signalement"),
    path("moderation/<str:content_type>/<int:content_id>/supprimer/", views.moderer_suppression, name="moderer_suppression"),
    path("exports/utilisateurs.csv", views.export_utilisateurs_csv, name="export_utilisateurs"),
    path("exports/publications.csv", views.export_publications_csv, name="export_publications"),
    path("journal-audit/", views.journal_audit, name="journal_audit"),
]
