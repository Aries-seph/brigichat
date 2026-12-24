from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.files.uploadedfile import UploadedFile
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from noyau import validation
from noyau.throttle import limiter_debit
from social.models import Follow, Post, PostImage, Story

from .models import Profile, Utilisateur
from .securite import enregistrer_tentative, est_bloque


def accueil(request):
    if request.user.is_authenticated:
        return redirect("social:fil_actualite")
    return redirect("comptes:connexion")


@require_http_methods(["GET", "POST"])
@limiter_debit(cle="inscription", max_requetes=10, fenetre_secondes=600)
def inscription(request):
    if request.user.is_authenticated:
        return redirect("social:fil_actualite")

    erreurs = []
    valeurs = {"username": "", "email": ""}

    if request.method == "POST":
        valeurs["username"] = request.POST.get("username", "").strip()
        valeurs["email"] = request.POST.get("email", "").strip()
        mot_de_passe = request.POST.get("password", "")
        confirmation = request.POST.get("password_confirm", "")

        erreurs += validation.valider_nom_utilisateur(valeurs["username"])
        erreurs += validation.valider_email(valeurs["email"])
        erreurs += validation.valider_mot_de_passe(mot_de_passe)
        if mot_de_passe != confirmation:
            erreurs.append("Les deux mots de passe ne correspondent pas.")

        if not erreurs:
            if Utilisateur.objects.filter(username__iexact=valeurs["username"]).exists():
                erreurs.append("Ce nom d'utilisateur est déjà pris.")
            if Utilisateur.objects.filter(email__iexact=valeurs["email"]).exists():
                erreurs.append("Cet e-mail est déjà associé à un compte.")

        if not erreurs:
            try:
                utilisateur = Utilisateur.objects.create_user(
                    username=valeurs["username"], email=valeurs["email"], password=mot_de_passe
                )
                Profile.objects.create(user=utilisateur)
            except IntegrityError:
                erreurs.append("Ce nom d'utilisateur ou cet e-mail est déjà utilisé.")
            else:
                login(request, utilisateur)
                return redirect("social:fil_actualite")

    return render(request, "comptes/inscription.html", {"erreurs": erreurs, "valeurs": valeurs})


@require_http_methods(["GET", "POST"])
@limiter_debit(cle="connexion", max_requetes=20, fenetre_secondes=600)
def connexion(request):
    if request.user.is_authenticated:
        return redirect("social:fil_actualite")

    erreurs = []
    username = ""

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        mot_de_passe = request.POST.get("password", "")

        if est_bloque(request, username):
            erreurs.append(
                "Trop de tentatives échouées. Réessayez dans quelques minutes."
            )
        else:
            utilisateur = authenticate(request, username=username, password=mot_de_passe)
            if utilisateur is None:
                enregistrer_tentative(request, username, succes=False)
                # Message générique : ne révèle jamais si le compte existe (SEC-04).
                erreurs.append("Nom d'utilisateur ou mot de passe incorrect.")
            elif utilisateur.is_blocked or not utilisateur.is_active:
                enregistrer_tentative(request, username, succes=False)
                erreurs.append("Ce compte est désactivé ou bloqué. Contactez l'administration.")
            else:
                enregistrer_tentative(request, username, succes=True)
                login(request, utilisateur)
                request.session.cycle_key()  # SEC-07 : renouvellement de l'ID de session à la connexion
                return redirect("social:fil_actualite")

    return render(request, "comptes/connexion.html", {"erreurs": erreurs, "username": username})


@login_required
def deconnexion(request):
    logout(request)
    return redirect("comptes:connexion")


@login_required
def profil(request, username):
    utilisateur = get_object_or_404(Utilisateur, username=username, is_active=True)
    onglet = request.GET.get("onglet", "publications")

    deja_abonne = Follow.objects.filter(follower=request.user, followed=utilisateur).exists()
    nb_abonnes = Follow.objects.filter(followed=utilisateur).count()
    nb_abonnements = Follow.objects.filter(follower=utilisateur).count()

    publications = Post.objects.filter(author=utilisateur, is_deleted=False) if onglet == "publications" else None
    stories = (
        Story.objects.filter(author=utilisateur, expires_at__gt=timezone.now())
        if onglet == "stories" else None
    )
    photos = (
        PostImage.objects.filter(post__author=utilisateur, post__is_deleted=False).select_related("post")
        if onglet == "photos" else None
    )

    # Conserve l'état "aimé"/"republié" affiché pour l'utilisateur courant, y compris
    # depuis l'onglet Publications d'un profil (corrige la perte de coloration du like).
    ids_aimes, ids_republies = set(), set()
    if publications is not None:
        from social.models import Like, Repost
        ids_publications = list(publications.values_list("pk", flat=True))
        ids_aimes = set(Like.objects.filter(user=request.user, post_id__in=ids_publications).values_list("post_id", flat=True))
        ids_republies = set(Repost.objects.filter(user=request.user, original_post_id__in=ids_publications).values_list("original_post_id", flat=True))

    contexte = {
        "profil_utilisateur": utilisateur,
        "onglet": onglet,
        "deja_abonne": deja_abonne,
        "nb_abonnes": nb_abonnes,
        "nb_abonnements": nb_abonnements,
        "nb_publications": Post.objects.filter(author=utilisateur, is_deleted=False).count(),
        "publications": publications,
        "stories": stories,
        "photos": photos,
        "ids_aimes": ids_aimes,
        "ids_republies": ids_republies,
        "est_mon_profil": utilisateur == request.user,
    }
    return render(request, "comptes/profil.html", contexte)


@login_required
@require_http_methods(["GET", "POST"])
def edition_profil(request):
    profil_obj = request.user.profil
    erreurs = []

    if request.method == "POST":
        bio = request.POST.get("bio", "")
        city = request.POST.get("city", "")
        job = request.POST.get("job", "")
        interests = request.POST.get("interests", "")
        external_link = request.POST.get("external_link", "")

        erreurs += validation.valider_texte(bio, champ="La biographie", max_longueur=500, obligatoire=False)
        erreurs += validation.valider_texte(city, champ="La ville", max_longueur=200, obligatoire=False)
        erreurs += validation.valider_texte(job, champ="La profession", max_longueur=200, obligatoire=False)
        erreurs += validation.valider_texte(interests, champ="Les centres d'intérêt", max_longueur=200, obligatoire=False)
        erreurs += validation.valider_texte(external_link, champ="Le lien externe", max_longueur=200, obligatoire=False)

        avatar = request.FILES.get("avatar_path")
        if isinstance(avatar, UploadedFile):
            from django.conf import settings as dj_settings
            erreurs += validation.valider_image_televersee(avatar, max_octets=dj_settings.MAX_IMAGE_SIZE_BYTES)

        if not erreurs:
            profil_obj.bio = bio
            profil_obj.city = city
            profil_obj.job = job
            profil_obj.interests = interests
            profil_obj.external_link = external_link
            if avatar:
                profil_obj.avatar_path = avatar
            profil_obj.save()
            return redirect("comptes:profil", username=request.user.username)

    return render(request, "comptes/edition_profil.html", {"profil_obj": profil_obj, "erreurs": erreurs})


@login_required
def suggestions_recherche(request):
    """Prévisualisation sous la barre de recherche : les comptes réellement suivis par
    l'utilisateur quand le champ est vide, sinon une recherche par préfixe/contenu."""
    from django.http import JsonResponse

    terme = request.GET.get("q", "").strip()
    if terme:
        resultats = Utilisateur.objects.filter(username__icontains=terme, is_active=True).exclude(pk=request.user.pk)[:8]
    else:
        resultats = Utilisateur.objects.filter(abonnes__follower=request.user, is_active=True).order_by("username")[:8]

    donnees = [
        {
            "username": u.username,
            "avatar": u.profil.avatar_path.url if getattr(u, "profil", None) and u.profil.avatar_path else "",
        }
        for u in resultats
    ]
    return JsonResponse({"resultats": donnees})


@login_required
def recherche_utilisateurs(request):
    terme = request.GET.get("q", "").strip()
    resultats = []
    if terme:
        resultats = Utilisateur.objects.filter(username__icontains=terme, is_active=True).exclude(pk=request.user.pk)[:30]
    return render(request, "comptes/recherche.html", {"terme": terme, "resultats": resultats})


@login_required
def abonnes_abonnements(request, username, type_liste):
    utilisateur = get_object_or_404(Utilisateur, username=username)
    if type_liste == "abonnes":
        # Utilisateurs qui suivent `utilisateur`.
        liste = Utilisateur.objects.filter(abonnements__followed=utilisateur)
    else:
        # Utilisateurs que `utilisateur` suit.
        liste = Utilisateur.objects.filter(abonnes__follower=utilisateur)
    return render(
        request,
        "comptes/liste_relations.html",
        {"profil_utilisateur": utilisateur, "type_liste": type_liste, "liste": liste},
    )
