from django.db import migrations, models


def allow_already_linked(apps, schema_editor):
    """Les utilisateurs qui ont déjà lié leur compte Google gardent l'accès."""
    UserProfile = apps.get_model('converter', 'UserProfile')
    GoogleAccount = apps.get_model('converter', 'GoogleAccount')
    linked = GoogleAccount.objects.values_list('user_id', flat=True)
    UserProfile.objects.filter(user_id__in=list(linked)).update(google_allowed=True)


class Migration(migrations.Migration):

    dependencies = [
        ('converter', '0016_drive_export'),
    ]

    operations = [
        migrations.AddField(
            model_name='userprofile',
            name='google_allowed',
            field=models.BooleanField(default=False, verbose_name='Export Google Drive autorisé'),
        ),
        migrations.RunPython(allow_already_linked, migrations.RunPython.noop),
    ]
