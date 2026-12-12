from django.db import models
from django.contrib.auth.models import User

class Album(models.Model):
    CONVERSION_STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('queued', 'Dans la file de conversion'),
        ('converting', 'En cours de conversion'),
        ('completed', 'Converti'),
        ('error', 'Erreur'),
    ]
    
    # Nouveaux albums : la date de séance au format YYYY-MM-DD. Anciens albums : nom libre.
    name = models.CharField(max_length=255)
    # Date de la séance photographiée ; nulle pour les albums créés avant ce champ.
    session_date = models.DateField(null=True, blank=True)
    # Nul pour les albums créés avant l'ajout de la notion de propriétaire.
    owner = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='albums')
    # Dossier de l'album sur disque. Nouveaux albums : MEDIA_ROOT/albums/<id>.
    old_path = models.CharField(max_length=255, default="~/pics/old/") 
    new_path = models.CharField(max_length=255, null=True, blank=True)
    date = models.DateTimeField(auto_now_add=True)
    file_count = models.IntegerField(default=0)
    conversion_date = models.DateTimeField(null=True, blank=True)
    conversion_status = models.CharField(max_length=20, choices=CONVERSION_STATUS_CHOICES, default='pending')
    conversion_error = models.CharField(max_length=255, blank=True, default='')
    
    # Champs pour le suivi de progression
    conversion_progress = models.IntegerField(default=0)  # Pourcentage de progression (0-100)
    current_file_index = models.IntegerField(default=0)  # Index du fichier en cours
    current_file_name = models.CharField(max_length=255, blank=True)  # Nom du fichier en cours

    # Export Google Drive
    EXPORT_STATUS_CHOICES = [
        ('none', 'Non exporté'),
        ('queued', "Dans la file d'export"),
        ('exporting', 'Export en cours'),
        ('completed', 'Exporté'),
        ('error', "Erreur d'export"),
    ]
    export_status = models.CharField(max_length=20, choices=EXPORT_STATUS_CHOICES, default='none')
    export_progress = models.IntegerField(default=0)
    export_folder_url = models.URLField(max_length=255, blank=True, default='')
    export_error = models.CharField(max_length=255, blank=True, default='')
    # L'utilisateur a choisi « le dossier de l'année n'existe pas » : le worker peut le créer
    export_create_year = models.BooleanField(default=False)

    def __str__(self):
        return self.name

    @property
    def session_year(self):
        return str(self.session_date.year) if self.session_date else ''

class DriveFolder(models.Model):
    """Registre des dossiers Drive de l'export, partagé par toute la troupe.

    Avec le scope drive.file, un compte ne voit pas les dossiers créés par un autre :
    on garde leurs ID ici et on ne cherche jamais un dossier par son nom.
    `path` vaut « 2026 » (dossier d'année) ou « 2026/2026-02-14 » (dossier de séance).
    """
    path = models.CharField(max_length=64, unique=True)
    drive_id = models.CharField(max_length=128)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.path} → {self.drive_id}"

class GoogleAccount(models.Model):
    """Compte Google lié à un utilisateur, utilisé uniquement pour l'export Drive."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='google_account')
    google_email = models.CharField(max_length=254, blank=True)
    # Refresh token chiffré par Fernet (GOOGLE_TOKEN_ENCRYPTION_KEY) : jamais en clair en base.
    refresh_token_encrypted = models.TextField()
    linked_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} → {self.google_email}"

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    approved = models.BooleanField(default=False)
    # Liaison Google et export Drive : autorisation donnée à part par un administrateur
    google_allowed = models.BooleanField(default=False, verbose_name='Export Google Drive autorisé')

    def __str__(self):
        return f"{self.user.username} - {'Approuvé' if self.approved else 'En attente'}"