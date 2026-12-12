from django.contrib import admin, messages
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

# Register your models here.
from . import google_account
from .models import Album, GoogleAccount, UserProfile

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

@admin.register(GoogleAccount)
class GoogleAccountAdmin(admin.ModelAdmin):
    """Comptes Google de la troupe : reliés par le bouton « Relier un compte Google » (flux OAuth)."""
    list_display = ('google_email', 'is_primary', 'linked_at')
    fields = ('google_email', 'is_primary', 'linked_at')
    readonly_fields = ('google_email', 'is_primary', 'linked_at')
    actions = ['make_primary']
    change_list_template = 'admin/converter/googleaccount/change_list.html'

    def has_add_permission(self, request):
        return False

    @admin.action(description='Rendre prioritaire')
    def make_primary(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(request, 'Sélectionnez un seul compte.', level=messages.ERROR)
            return
        account = queryset.get()
        account.make_primary()
        self.message_user(request, f'{account.google_email} est maintenant le compte prioritaire.')

    def delete_model(self, request, obj):
        self._delete_accounts(request, [obj])

    def delete_queryset(self, request, queryset):
        self._delete_accounts(request, list(queryset))

    def _delete_accounts(self, request, accounts):
        for account in accounts:
            if not google_account.revoke(account):
                self.message_user(request, f'Révocation impossible pour {account.google_email} : retirez l\'accès '
                                           'dans ce compte Google (myaccount.google.com/connections).',
                                  level=messages.WARNING)
            was_primary = account.is_primary
            account.delete()
            if was_primary:
                # Un autre compte reprend la priorité
                remaining = GoogleAccount.objects.order_by('google_email').first()
                if remaining:
                    remaining.make_primary()

# Re-register UserAdmin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)
admin.site.register(Album)
