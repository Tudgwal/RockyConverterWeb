from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

# Register your models here.
from .models import Album, UserProfile

class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Profil utilisateur'

class UserAdmin(BaseUserAdmin):
    inlines = (UserProfileInline,)
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'get_approved', 'get_google_allowed')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'userprofile__approved', 'userprofile__google_allowed')

    def get_approved(self, obj):
        return hasattr(obj, 'userprofile') and obj.userprofile.approved
    get_approved.boolean = True
    get_approved.short_description = 'Approuvé'

    def get_google_allowed(self, obj):
        return hasattr(obj, 'userprofile') and obj.userprofile.google_allowed
    get_google_allowed.boolean = True
    get_google_allowed.short_description = 'Export Drive'

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'approved', 'google_allowed')
    list_filter = ('approved', 'google_allowed')
    actions = ['approve_users', 'disapprove_users', 'allow_google', 'disallow_google']

    def approve_users(self, request, queryset):
        queryset.update(approved=True)
        self.message_user(request, f"{queryset.count()} utilisateur(s) approuvé(s).")
    approve_users.short_description = "Approuver les utilisateurs sélectionnés"

    def disapprove_users(self, request, queryset):
        queryset.update(approved=False)
        self.message_user(request, f"{queryset.count()} utilisateur(s) désapprouvé(s).")
    disapprove_users.short_description = "Désapprouver les utilisateurs sélectionnés"

    def allow_google(self, request, queryset):
        queryset.update(google_allowed=True)
        self.message_user(request, f"Export Google Drive autorisé pour {queryset.count()} utilisateur(s).")
    allow_google.short_description = "Autoriser l'export Google Drive"

    def disallow_google(self, request, queryset):
        queryset.update(google_allowed=False)
        self.message_user(request, f"Export Google Drive retiré pour {queryset.count()} utilisateur(s).")
    disallow_google.short_description = "Retirer l'export Google Drive"

# Re-register UserAdmin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)
admin.site.register(Album)
