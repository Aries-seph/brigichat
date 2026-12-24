from django.urls import path

from . import views

app_name = "notifications"

urlpatterns = [
    path("", views.centre_notifications, name="centre"),
    path("compteur/", views.compteur_non_lues, name="compteur"),
    path("<int:notification_id>/lu/", views.marquer_lu, name="marquer_lu"),
    path("tout-marquer-lu/", views.tout_marquer_lu, name="tout_marquer_lu"),
]
