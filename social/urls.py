from django.urls import path

from . import views

app_name = "social"

urlpatterns = [
    path("", views.fil_actualite, name="fil_actualite"),
    path("publier/", views.creer_publication, name="creer_publication"),
    path("publication/<int:post_id>/", views.detail_publication, name="detail_publication"),
    path("publication/<int:post_id>/modifier/", views.modifier_publication, name="modifier_publication"),
    path("publication/<int:post_id>/supprimer/", views.supprimer_publication, name="supprimer_publication"),
    path("publication/<int:post_id>/like/", views.basculer_like, name="basculer_like"),
    path("publication/<int:post_id>/commenter/", views.ajouter_commentaire, name="ajouter_commentaire"),
    path("image/<int:image_id>/telecharger/", views.telecharger_image, name="telecharger_image"),
    path("commentaire/<int:comment_id>/reponses/", views.charger_reponses, name="charger_reponses"),
    path("commentaire/<int:comment_id>/supprimer/", views.supprimer_commentaire, name="supprimer_commentaire"),
    path("abonnement/<str:username>/basculer/", views.basculer_abonnement, name="basculer_abonnement"),
    path("signaler/<str:cible_type>/<int:cible_id>/", views.signaler, name="signaler"),
    path("publication/<int:post_id>/republier/", views.basculer_republication, name="basculer_republication"),
    path("stories/publier/", views.creer_story, name="creer_story"),
    path("stories/<int:story_id>/vue/", views.marquer_story_vue, name="marquer_story_vue"),
]
