from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from comptes.models import Utilisateur
from noyau import validation
from noyau.throttle import limiter_debit

from .models import Conversation, Message


@login_required
def liste_conversations(request):
    conversations = (
        Conversation.objects.filter(Q(user1=request.user) | Q(user2=request.user))
        .select_related("user1", "user2", "user1__profil", "user2__profil")
        .order_by("-created_at")
    )
    lignes = []
    for c in conversations:
        if c.masquee_pour(request.user):
            continue
        dernier = c.messages.order_by("-sent_at").first()
        lignes.append(
            {
                "pk": c.pk,
                "autre": c.autre_participant(request.user),
                "dernier_texte": dernier.text if dernier else None,
            }
        )
    return render(request, "messagerie/liste.html", {"lignes": lignes})


@login_required
def conversation_detail(request, conversation_id):
    conversation = get_object_or_404(
        Conversation, pk=conversation_id
    )
    if request.user.pk not in (conversation.user1_id, conversation.user2_id):
        return HttpResponseForbidden("Accès refusé.")

    messages_qs = conversation.messages.select_related("sender").all()
    messages_qs.exclude(sender=request.user).filter(is_read=False).update(is_read=True)

    return render(
        request,
        "messagerie/conversation.html",
        {"conversation": conversation, "messages_liste": messages_qs, "autre": conversation.autre_participant(request.user)},
    )


@login_required
@require_POST
@limiter_debit(cle="message", max_requetes=60, fenetre_secondes=60)
def envoyer_message(request, conversation_id):
    conversation = get_object_or_404(Conversation, pk=conversation_id)
    if request.user.pk not in (conversation.user1_id, conversation.user2_id):
        return HttpResponseForbidden("Accès refusé.")

    texte = request.POST.get("text", "")
    erreurs = validation.valider_texte(texte, champ="Le message", max_longueur=1000)
    if erreurs:
        return JsonResponse({"erreurs": erreurs}, status=400)

    message = Message.objects.create(conversation=conversation, sender=request.user, text=texte.strip())
    return JsonResponse(
        {"id": message.pk, "auteur": message.sender.username, "texte": message.text,
         "heure": message.sent_at.strftime("%H:%M")}
    )


@login_required
def demarrer_conversation(request, username):
    autre = get_object_or_404(Utilisateur, username=username)
    if autre.pk == request.user.pk:
        return HttpResponseForbidden("Impossible de discuter avec soi-même.")

    u1, u2 = sorted([request.user, autre], key=lambda u: u.pk)
    conversation, _ = Conversation.objects.get_or_create(user1=u1, user2=u2)
    return redirect("messagerie:conversation", conversation_id=conversation.pk)
