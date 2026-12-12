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

    def __str__(self):
        return self.name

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
    
    def __str__(self):
        return f"{self.user.username} - {'Approuvé' if self.approved else 'En attente'}"