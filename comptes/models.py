from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone

from noyau.stockage import chemin_aleatoire


class UtilisateurManager(BaseUserManager):
    """Gestionnaire maison : pas de superuser Django classique, un seul rôle "administrateur"."""

    use_in_migrations = True

    def _creer_utilisateur(self, username, email, password, **extra):
        if not username:
            raise ValueError("Le nom d'utilisateur est obligatoire.")
        if not email:
            raise ValueError("L'e-mail est obligatoire.")
        email = self.normalize_email(email)
        utilisateur = self.model(username=username, email=email, **extra)
        utilisateur.set_password(password)
        utilisateur.save(using=self._db)
        return utilisateur

    def create_user(self, username, email=None, password=None, **extra):
        extra.setdefault("role", Utilisateur.Role.CLIENT)
        return self._creer_utilisateur(username, email, password, **extra)

    def create_superuser(self, username, email=None, password=None, **extra):
        # Utilisé uniquement par les commandes de gestion internes (ex. bootstrap du premier
        # administrateur) — jamais exposé via une interface django.contrib.admin (SEC-01).
        extra["role"] = Utilisateur.Role.ADMIN
        extra["is_staff"] = True
        extra["is_superuser"] = True
        return self._creer_utilisateur(username, email, password, **extra)


class Utilisateur(AbstractBaseUser, PermissionsMixin):
    """
    Table User du modèle de données (section 8).
    Remplace le User Django par défaut pour porter le rôle, le blocage et l'inactivation.
    """

    class Role(models.TextChoices):
        CLIENT = "client", "Client"
        ADMIN = "admin", "Administrateur"

    username = models.CharField("nom d'utilisateur", max_length=30, unique=True)
    email = models.EmailField("e-mail", unique=True)
    role = models.CharField("rôle", max_length=10, choices=Role.choices, default=Role.CLIENT)

    is_blocked = models.BooleanField("bloqué", default=False)
    is_active = models.BooleanField("actif", default=True)
    is_staff = models.BooleanField("accès zone interne", default=False)

    date_joined = models.DateTimeField("inscrit le", default=timezone.now)
    last_login = models.DateTimeField("dernière connexion", blank=True, null=True)
    derniere_activite = models.DateTimeField("dernière activité", blank=True, null=True)

    objects = UtilisateurManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email"]

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        ordering = ["-date_joined"]

    def __str__(self):
        return self.username

    @property
    def est_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def est_en_ligne(self):
        if not self.derniere_activite:
            return False
        return (timezone.now() - self.derniere_activite).total_seconds() < 300  # 5 min (CLI-MES-05)


class Profile(models.Model):
    """Table Profile (1-1 avec Utilisateur)."""

    user = models.OneToOneField(Utilisateur, on_delete=models.CASCADE, related_name="profil")
    bio = models.CharField("biographie", max_length=500, blank=True)
    city = models.CharField("ville", max_length=200, blank=True)
    job = models.CharField("profession", max_length=200, blank=True)
    interests = models.CharField("centres d'intérêt", max_length=200, blank=True)
    external_link = models.URLField("lien externe", max_length=200, blank=True)
    avatar_path = models.ImageField("photo de profil", upload_to=chemin_aleatoire("avatars"), blank=True, null=True)
    cover_path = models.ImageField("photo de couverture", upload_to=chemin_aleatoire("covers"), blank=True, null=True)

    class Meta:
        verbose_name = "profil"
        verbose_name_plural = "profils"

    def __str__(self):
        return f"Profil de {self.user.username}"


class LoginAttempt(models.Model):
    """Table LoginAttempt — base de l'anti force-brute SEC-04."""

    identifier = models.CharField("identifiant (username ou IP)", max_length=255, db_index=True)
    success = models.BooleanField("réussite")
    attempted_at = models.DateTimeField("tenté le", auto_now_add=True)

    class Meta:
        verbose_name = "tentative de connexion"
        verbose_name_plural = "tentatives de connexion"
        indexes = [models.Index(fields=["identifier", "attempted_at"])]

    def __str__(self):
        return f"{self.identifier} — {'OK' if self.success else 'échec'} ({self.attempted_at:%Y-%m-%d %H:%M})"
