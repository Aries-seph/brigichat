from django.urls import path

from . import views

app_name = "messagerie"

urlpatterns = [
    path("", views.liste_conversations, name="liste"),
    path("avec/<str:username>/", views.demarrer_conversation, name="demarrer"),
    path("<int:conversation_id>/", views.conversation_detail, name="conversation"),
    path("<int:conversation_id>/envoyer/", views.envoyer_message, name="envoyer"),
]
