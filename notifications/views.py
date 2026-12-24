from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Notification


@login_required
def compteur_non_lues(request):
    """CLI-NOT-03 : interrogée toutes les 30 s par le JS pour un effet « temps réel »."""
    return JsonResponse({"non_lues": request.user.notifications.filter(is_read=False).count()})


@login_required
def centre_notifications(request):
    notifs = request.user.notifications.select_related("actor").all()[:100]
    return render(request, "notifications/centre.html", {"notifications": notifs})


@login_required
@require_POST
def marquer_lu(request, notification_id):
    notif = get_object_or_404(Notification, pk=notification_id, recipient=request.user)
    notif.is_read = True
    notif.save(update_fields=["is_read"])
    return redirect("notifications:centre")


@login_required
@require_POST
def tout_marquer_lu(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return redirect("notifications:centre")
