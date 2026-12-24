from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import models
from django.http import FileResponse, JsonResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from comptes.models import Utilisateur
from noyau import validation
from noyau.throttle import limiter_debit
from notifications.services import notifier
from administration.models import Report

from .models import Comment, Follow, Like, Post, PostImage, Repost, Story, StoryView


MAX_IMAGES_PAR_PUBLICATION = 4


@login_required
def fil_actualite(request):
    onglet = request.GET.get("onglet", "tous")
    queryset = Post.objects.filter(is_deleted=False).select_related("author", "author__profil").prefetch_related("images")

    if onglet == "abonnements":
        ids_suivis = Follow.objects.filter(follower=request.user).values_list("followed_id", flat=True)
        queryset = queryset.filter(author_id__in=ids_suivis)

    paginator = Paginator(queryset, 10)  # CLI-PUB-02 : paginé par 10
    page = paginator.get_page(request.GET.get("page", 1))

    ids_page = [p.pk for p in page.object_list]
    ids_aimes = set(Like.objects.filter(user=request.user, post_id__in=ids_page).values_list("post_id", flat=True))
    ids_republies = set(
        Repost.objects.filter(user=request.user, original_post_id__in=ids_page).values_list("original_post_id", flat=True)
    )

    # Barre de stories (CLI-STO-02) : celles des personnes suivies + les siennes, non expirées.
    ids_suivis_pour_stories = Follow.objects.filter(follower=request.user).values_list("followed_id", flat=True)
    stories_actives = (
        Story.objects.filter(expires_at__gt=timezone.now())
        .filter(models.Q(author_id__in=ids_suivis_pour_stories) | models.Q(author=request.user))
        .select_related("author", "author__profil")
        .order_by("author_id", "-created_at")
    )
    # Une bulle par auteur (la plus récente), avec indicateur « déjà vue ».
    bulles_stories = {}
    ids_vues = set(StoryView.objects.filter(viewer=request.user).values_list("story_id", flat=True))
    for story in stories_actives:
        bulle = bulles_stories.setdefault(
            story.author_id, {"auteur": story.author, "stories": [], "toutes_vues": True}
        )
        bulle["stories"].append(story)
        if story.pk not in ids_vues:
            bulle["toutes_vues"] = False

    return render(
        request,
        "social/fil_actualite.html",
        {
            "page": page, "onglet": onglet, "ids_aimes": ids_aimes, "ids_republies": ids_republies,
            "bulles_stories": list(bulles_stories.values()),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
@limiter_debit(cle="publication", max_requetes=20, fenetre_secondes=600)
def creer_publication(request):
    erreurs = []
    texte = ""

    if request.method == "POST":
        texte = request.POST.get("text", "")
        allow_download = request.POST.get("allow_download") == "on"
        allow_repost = request.POST.get("allow_repost") == "on"
        images = request.FILES.getlist("images")

        erreurs += validation.valider_texte(texte, champ="Le texte", max_longueur=2000, obligatoire=False)

        if not texte.strip() and not images:
            erreurs.append("Une publication entièrement vide n'est pas autorisée.")

        if len(images) > MAX_IMAGES_PAR_PUBLICATION:
            erreurs.append(f"Vous ne pouvez joindre que {MAX_IMAGES_PAR_PUBLICATION} images au maximum.")

        taille_cumulee = sum(img.size for img in images)
        from django.conf import settings as dj_settings
        if taille_cumulee > dj_settings.MAX_CUMULATIVE_POST_IMAGES_BYTES:
            erreurs.append("La taille cumulée des images dépasse 8 Mo.")

        for image in images:
            erreurs += validation.valider_image_televersee(image, max_octets=dj_settings.MAX_IMAGE_SIZE_BYTES)

        if not erreurs:
            post = Post.objects.create(
                author=request.user, text=texte.strip(), allow_download=allow_download, allow_repost=allow_repost
            )
            for ordre, image in enumerate(images[:MAX_IMAGES_PAR_PUBLICATION]):
                PostImage.objects.create(post=post, path=image, order=ordre)
            return redirect("social:fil_actualite")

    return render(request, "social/creer_publication.html", {"erreurs": erreurs, "texte": texte})


@login_required
def detail_publication(request, post_id):
    post = get_object_or_404(Post.objects.select_related("author"), pk=post_id, is_deleted=False)
    # Affichage initial : seuls les commentaires de premier niveau (CLI-COM-03).
    commentaires_racine = post.comments.filter(parent__isnull=True).select_related("author").order_by("created_at")
    ids_aimes = {post.pk} if Like.objects.filter(user=request.user, post=post).exists() else set()
    ids_republies = {post.pk} if Repost.objects.filter(user=request.user, original_post=post).exists() else set()
    return render(
        request,
        "social/detail_publication.html",
        {"post": post, "commentaires": commentaires_racine, "ids_aimes": ids_aimes, "ids_republies": ids_republies},
    )


@login_required
@require_http_methods(["GET", "POST"])
def modifier_publication(request, post_id):
    post = get_object_or_404(Post, pk=post_id, is_deleted=False)
    if post.author_id != request.user.pk:
        return HttpResponseForbidden("Vous ne pouvez modifier que vos propres publications.")

    erreurs = []
    if request.method == "POST":
        texte = request.POST.get("text", "")
        erreurs += validation.valider_texte(texte, champ="Le texte", max_longueur=2000, obligatoire=False)
        if not texte.strip() and not post.images.exists():
            erreurs.append("Une publication entièrement vide n'est pas autorisée.")
        if not erreurs:
            post.text = texte.strip()
            post.updated_at = timezone.now()
            post.save(update_fields=["text", "updated_at"])
            return redirect("social:detail_publication", post_id=post.pk)

    return render(request, "social/modifier_publication.html", {"post": post, "erreurs": erreurs})


@login_required
@require_POST
def supprimer_publication(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author_id != request.user.pk and not request.user.est_admin:
        return HttpResponseForbidden("Action non autorisée.")
    post.is_deleted = True
    post.save(update_fields=["is_deleted"])
    return redirect("social:fil_actualite")


@login_required
@require_POST
@limiter_debit(cle="like", max_requetes=60, fenetre_secondes=60)
def basculer_like(request, post_id):
    post = get_object_or_404(Post, pk=post_id, is_deleted=False)
    like, cree = Like.objects.get_or_create(user=request.user, post=post)
    if not cree:
        like.delete()
        aime = False
    else:
        aime = True
        notifier(
            destinataire=post.author, type_notification="like", acteur=request.user,
            cible_type="post", cible_id=post.pk,
        )
    return JsonResponse({"aime": aime, "nb_likes": post.nb_likes, "coeur_actif": post.coeur_actif})


@login_required
@require_POST
@limiter_debit(cle="commentaire", max_requetes=30, fenetre_secondes=60)
def ajouter_commentaire(request, post_id):
    post = get_object_or_404(Post, pk=post_id, is_deleted=False)
    texte = request.POST.get("text", "")
    parent_id = request.POST.get("parent_id")

    if post.nb_commentaires >= 500:
        return JsonResponse({"erreurs": ["Limite de 500 commentaires atteinte pour cette publication."]}, status=400)

    erreurs = validation.valider_texte(texte, champ="Le commentaire", max_longueur=1000)
    if erreurs:
        return JsonResponse({"erreurs": erreurs}, status=400)

    parent = None
    if parent_id:
        parent = get_object_or_404(Comment, pk=parent_id, post=post)

    commentaire = Comment.objects.create(post=post, author=request.user, parent=parent, text=texte.strip())

    cible = parent.author if parent else post.author
    notifier(
        destinataire=cible,
        type_notification="reply" if parent else "comment",
        acteur=request.user, cible_type="comment", cible_id=commentaire.pk,
    )

    return JsonResponse(
        {
            "id": commentaire.pk,
            "auteur": commentaire.author.username,
            "texte": commentaire.text,
            "parent_id": parent.pk if parent else None,
            "date": commentaire.created_at.strftime("%d/%m/%Y %H:%M"),
        }
    )


@login_required
def telecharger_image(request, image_id):
    """SEC-14 : le serveur, pas seulement l'interface, refuse le téléchargement non autorisé."""
    image = get_object_or_404(PostImage, pk=image_id, post__is_deleted=False)
    if not image.post.allow_download:
        return HttpResponseForbidden("Le publieur n'autorise pas le téléchargement de cette image.")
    return FileResponse(image.path.open("rb"), as_attachment=True, filename=image.path.name.rsplit("/", 1)[-1])


@login_required
def charger_reponses(request, comment_id):
    parent = get_object_or_404(Comment, pk=comment_id)
    reponses = parent.reponses.all()
    donnees = [
        {
            "id": r.pk,
            "auteur": r.author.username,
            "texte": r.texte_affiche,
            "nb_reponses": r.nb_reponses_directes,
            "date": r.created_at.strftime("%d/%m/%Y %H:%M"),
        }
        for r in reponses
    ]
    return JsonResponse({"reponses": donnees})


@login_required
@require_POST
def supprimer_commentaire(request, comment_id):
    commentaire = get_object_or_404(Comment, pk=comment_id)
    if commentaire.author_id != request.user.pk and not request.user.est_admin:
        return HttpResponseForbidden("Action non autorisée.")
    post_id = commentaire.post_id
    if commentaire.reponses.exists():
        commentaire.is_deleted = True  # CLI-COM-08 : conserve l'arbre, texte remplacé
        commentaire.save(update_fields=["is_deleted"])
    else:
        commentaire.delete()
    return redirect("social:detail_publication", post_id=post_id)


@login_required
@require_POST
def basculer_abonnement(request, username):
    cible = get_object_or_404(Utilisateur, username=username)
    if cible.pk == request.user.pk:
        return HttpResponseForbidden("Impossible de s'abonner à soi-même.")

    abonnement, cree = Follow.objects.get_or_create(follower=request.user, followed=cible)
    if not cree:
        abonnement.delete()
        abonne = False
    else:
        abonne = True
        notifier(
            destinataire=cible, type_notification="follow", acteur=request.user,
            cible_type="profile", cible_id=cible.pk,
        )
    nb_abonnes = Follow.objects.filter(followed=cible).count()
    return JsonResponse({"abonne": abonne, "nb_abonnes": nb_abonnes})


@login_required
@require_POST
@limiter_debit(cle="repost", max_requetes=30, fenetre_secondes=60)
def basculer_republication(request, post_id):
    """CLI-PUB-06 (bonus) : republier/annuler la republication d'une publication."""
    post = get_object_or_404(Post, pk=post_id, is_deleted=False)
    if not post.allow_repost:
        return HttpResponseForbidden("L'auteur n'autorise pas la republication de ce contenu.")

    repost = Repost.objects.filter(user=request.user, original_post=post).first()
    if repost:
        repost.delete()
        republie = False
    else:
        Repost.objects.create(user=request.user, original_post=post)
        republie = True
        notifier(
            destinataire=post.author, type_notification="repost", acteur=request.user,
            cible_type="post", cible_id=post.pk,
        )
    return JsonResponse({"republie": republie, "nb_republications": post.nb_republications})


@login_required
@require_http_methods(["GET", "POST"])
@limiter_debit(cle="story", max_requetes=20, fenetre_secondes=600)
def creer_story(request):
    """CLI-STO-01 : version L3 simplifiée (grille sur le profil, expiration 24h)."""
    erreurs = []
    if request.method == "POST":
        image = request.FILES.get("image_path")
        legende = request.POST.get("caption", "")

        erreurs += validation.valider_texte(legende, champ="La légende", max_longueur=200, obligatoire=False)
        if image is None:
            erreurs.append("Une image est obligatoire pour publier une story.")
        else:
            from django.conf import settings as dj_settings
            erreurs += validation.valider_image_televersee(image, max_octets=dj_settings.MAX_IMAGE_SIZE_BYTES)

        if not erreurs:
            Story.objects.create(author=request.user, image_path=image, caption=legende.strip())
            return redirect("social:fil_actualite")

    return render(request, "social/creer_story.html", {"erreurs": erreurs})


@login_required
@require_POST
def marquer_story_vue(request, story_id):
    story = get_object_or_404(Story, pk=story_id)
    if story.author_id != request.user.pk:
        StoryView.objects.get_or_create(story=story, viewer=request.user)
    return JsonResponse({"ok": True})


@login_required
@require_http_methods(["GET", "POST"])
def signaler(request, cible_type, cible_id):
    """CLI-SIG-01 à 04 : signalement d'une publication, d'un commentaire ou d'un profil."""
    if cible_type not in ("post", "comment", "profile"):
        return HttpResponseForbidden("Type de contenu invalide.")

    erreurs = []
    if request.method == "POST":
        motif = request.POST.get("reason")
        detail = request.POST.get("detail", "")

        erreurs += validation.valider_choix(motif, champ="Le motif", choix_valides=Report.Motif.values)
        erreurs += validation.valider_texte(detail, champ="La précision", max_longueur=500, obligatoire=False)

        if Report.objects.filter(reporter=request.user, target_type=cible_type, target_id=cible_id).exists():
            erreurs.append("Vous avez déjà signalé ce contenu.")

        if not erreurs:
            Report.objects.create(
                reporter=request.user, target_type=cible_type, target_id=cible_id,
                reason=motif, detail=detail.strip(),
            )
            return redirect("social:fil_actualite")

    return render(
        request,
        "social/signaler.html",
        {"erreurs": erreurs, "cible_type": cible_type, "cible_id": cible_id, "motifs": Report.Motif.choices},
    )
