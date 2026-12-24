import csv

from django.contrib.auth import authenticate, login, logout
from django.core.paginator import Paginator
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from comptes.models import Utilisateur
from comptes.securite import enregistrer_tentative, est_bloque
from noyau.audit import journaliser
from social.models import Comment, Post

from .decorators import role_admin_requis, verifier_session_admin
from .models import Report


def _cellule_sure(valeur):
    """SEC-15 (bonus) : neutralise l'injection de formule CSV (=, +, -, @ en tête de cellule)."""
    texte = str(valeur)
    if texte[:1] in ("=", "+", "-", "@"):
        return "'" + texte
    return texte


@require_http_methods(["GET", "POST"])
def connexion_admin(request):
    """Page de connexion admin distincte de celle du client (ADM-ACC-02)."""
    if request.user.is_authenticated and request.user.est_admin:
        return redirect("administration:tableau_bord")

    erreurs = []
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        mot_de_passe = request.POST.get("password", "")

        if est_bloque(request, username):
            erreurs.append("Trop de tentatives échouées. Réessayez dans quelques minutes.")
        else:
            utilisateur = authenticate(request, username=username, password=mot_de_passe)
            # Message générique volontairement identique en cas d'échec ou de rôle incorrect.
            if utilisateur is None or not utilisateur.est_admin or utilisateur.is_blocked:
                enregistrer_tentative(request, username, succes=False)
                erreurs.append("Identifiants incorrects.")
            else:
                enregistrer_tentative(request, username, succes=True)
                login(request, utilisateur)
                request.session.cycle_key()
                request.session["admin_derniere_action"] = timezone.now().timestamp()
                journaliser(request, "connexion_admin")
                return redirect("administration:tableau_bord")

    return render(request, "administration/connexion.html", {"erreurs": erreurs})


@role_admin_requis
def deconnexion_admin(request):
    journaliser(request, "deconnexion_admin")
    logout(request)
    return redirect("administration:connexion")


@role_admin_requis
@verifier_session_admin
def tableau_bord(request):
    contexte = {
        "nb_utilisateurs": Utilisateur.objects.filter(role=Utilisateur.Role.CLIENT).count(),
        "nb_publications": Post.objects.filter(is_deleted=False).count(),
        "nb_commentaires": Comment.objects.filter(is_deleted=False).count(),
        "nb_signalements_non_traites": Report.objects.filter(status=Report.Statut.NON_TRAITE).count(),
    }
    from social.models import Like
    contexte["nb_likes"] = Like.objects.count()
    return render(request, "administration/tableau_bord.html", contexte)


@role_admin_requis
@verifier_session_admin
def liste_utilisateurs(request):
    terme = request.GET.get("q", "").strip()
    queryset = Utilisateur.objects.filter(role=Utilisateur.Role.CLIENT).order_by("-date_joined")
    if terme:
        queryset = queryset.filter(username__icontains=terme) | queryset.filter(email__icontains=terme)
    page = Paginator(queryset, 25).get_page(request.GET.get("page", 1))
    return render(request, "administration/utilisateurs.html", {"page": page, "terme": terme})


@role_admin_requis
@verifier_session_admin
def detail_utilisateur(request, user_id):
    utilisateur = get_object_or_404(Utilisateur, pk=user_id, role=Utilisateur.Role.CLIENT)
    publications = Post.objects.filter(author=utilisateur, is_deleted=False)[:20]
    signalements = Report.objects.filter(target_type="profile", target_id=utilisateur.pk)
    return render(
        request,
        "administration/detail_utilisateur.html",
        {"utilisateur_cible": utilisateur, "publications": publications, "signalements": signalements},
    )


@role_admin_requis
@verifier_session_admin
@require_POST
def basculer_blocage(request, user_id):
    utilisateur = get_object_or_404(Utilisateur, pk=user_id, role=Utilisateur.Role.CLIENT)
    utilisateur.is_blocked = not utilisateur.is_blocked
    utilisateur.save(update_fields=["is_blocked"])
    if utilisateur.is_blocked:
        from django.contrib.sessions.models import Session
        for session in Session.objects.filter(expire_date__gte=timezone.now()):
            data = session.get_decoded()
            if str(data.get("_auth_user_id")) == str(utilisateur.pk):
                session.delete()
    journaliser(request, "blocage" if utilisateur.is_blocked else "deblocage", target_type="user", target_id=utilisateur.pk)
    return redirect("administration:detail_utilisateur", user_id=utilisateur.pk)


@role_admin_requis
@verifier_session_admin
@require_POST
def basculer_desactivation(request, user_id):
    utilisateur = get_object_or_404(Utilisateur, pk=user_id, role=Utilisateur.Role.CLIENT)
    utilisateur.is_active = not utilisateur.is_active
    utilisateur.save(update_fields=["is_active"])
    journaliser(request, "desactivation" if not utilisateur.is_active else "reactivation", target_type="user", target_id=utilisateur.pk)
    return redirect("administration:detail_utilisateur", user_id=utilisateur.pk)


@role_admin_requis
@verifier_session_admin
@require_POST
def supprimer_utilisateur(request, user_id):
    utilisateur = get_object_or_404(Utilisateur, pk=user_id, role=Utilisateur.Role.CLIENT)
    journaliser(request, "suppression_compte", target_type="user", target_id=utilisateur.pk)
    utilisateur.delete()
    return redirect("administration:utilisateurs")


@role_admin_requis
@verifier_session_admin
@require_POST
def promouvoir_utilisateur(request, user_id):
    utilisateur = get_object_or_404(Utilisateur, pk=user_id, role=Utilisateur.Role.CLIENT)
    utilisateur.role = Utilisateur.Role.ADMIN
    utilisateur.is_staff = True
    utilisateur.save(update_fields=["role", "is_staff"])
    journaliser(request, "promotion_admin", target_type="user", target_id=utilisateur.pk)
    return redirect("administration:utilisateurs")


@role_admin_requis
@verifier_session_admin
def liste_signalements(request):
    statut = request.GET.get("statut", Report.Statut.NON_TRAITE)
    queryset = Report.objects.select_related("reporter").all()
    if statut != "tous":
        queryset = queryset.filter(status=statut)
    page = Paginator(queryset, 25).get_page(request.GET.get("page", 1))
    return render(request, "administration/signalements.html", {"page": page, "statut": statut})


@role_admin_requis
@verifier_session_admin
@require_POST
def traiter_signalement(request, report_id):
    signalement = get_object_or_404(Report, pk=report_id)
    nouveau_statut = request.POST.get("statut")
    if nouveau_statut not in (Report.Statut.TRAITE, Report.Statut.REJETE):
        return HttpResponseForbidden("Statut invalide.")
    signalement.status = nouveau_statut
    signalement.note_admin = request.POST.get("note", "")[:500]
    signalement.handled_by = request.user
    signalement.handled_at = timezone.now()
    signalement.save()
    journaliser(request, "traitement_signalement", target_type="report", target_id=signalement.pk)
    return redirect("administration:signalements")


@role_admin_requis
@verifier_session_admin
@require_POST
def moderer_suppression(request, content_type, content_id):
    if content_type == "post":
        Post.objects.filter(pk=content_id).update(is_deleted=True)
    elif content_type == "comment":
        Comment.objects.filter(pk=content_id).update(is_deleted=True)
    else:
        return HttpResponseForbidden("Type de contenu invalide.")
    journaliser(request, "moderation_suppression", target_type=content_type, target_id=content_id)
    return redirect("administration:signalements")


@role_admin_requis
@verifier_session_admin
def export_utilisateurs_csv(request):
    journaliser(request, "export_utilisateurs")
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = "attachment; filename=utilisateurs.csv"
    writer = csv.writer(response)
    writer.writerow(["id", "username", "email", "date_joined", "is_blocked", "is_active"])
    for u in Utilisateur.objects.filter(role=Utilisateur.Role.CLIENT):
        writer.writerow([u.pk, _cellule_sure(u.username), _cellule_sure(u.email), u.date_joined, u.is_blocked, u.is_active])
    return response


@role_admin_requis
@verifier_session_admin
def export_publications_csv(request):
    journaliser(request, "export_publications")
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = "attachment; filename=publications.csv"
    writer = csv.writer(response)
    writer.writerow(["id", "auteur", "created_at", "nb_likes", "nb_commentaires"])
    for p in Post.objects.filter(is_deleted=False):
        writer.writerow([p.pk, _cellule_sure(p.author.username), p.created_at, p.nb_likes, p.nb_commentaires])
    return response


@role_admin_requis
@verifier_session_admin
def journal_audit(request):
    from noyau.models import AuditLog
    page = Paginator(AuditLog.objects.select_related("actor").all(), 50).get_page(request.GET.get("page", 1))
    return render(request, "administration/journal_audit.html", {"page": page})
