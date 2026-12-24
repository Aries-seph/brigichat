from django.urls import path

from . import views

app_name = "comptes"

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("inscription/", views.inscription, name="inscription"),
    path("connexion/", views.connexion, name="connexion"),
    path("deconnexion/", views.deconnexion, name="deconnexion"),
    path("recherche/", views.recherche_utilisateurs, name="recherche"),
    path("recherche/suggestions/", views.suggestions_recherche, name="suggestions_recherche"),
    path("profil/moi/modifier/", views.edition_profil, name="edition_profil"),
    path("profil/<str:username>/", views.profil, name="profil"),
    path("profil/<str:username>/<str:type_liste>/", views.abonnes_abonnements, name="relations"),
]
