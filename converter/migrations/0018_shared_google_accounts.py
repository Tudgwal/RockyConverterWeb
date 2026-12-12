from django.db import migrations, models
import django.db.models.deletion


def remove_personal_accounts(apps, schema_editor):
    """Les comptes Google personnels disparaissent : on tente de révoquer leur token, puis on les supprime.
    Révocation au mieux : l'accès reste retirable dans le compte Google (myaccount.google.com/connections)."""
    from converter import google_account

    GoogleAccount = apps.get_model('converter', 'GoogleAccount')
    for account in GoogleAccount.objects.all():
        google_account.revoke(account)
    GoogleAccount.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('converter', '0017_userprofile_google_allowed'),
    ]

    operations = [
        migrations.RunPython(remove_personal_accounts, migrations.RunPython.noop),
        migrations.RemoveField(model_name='googleaccount', name='user'),
        migrations.AlterField(
            model_name='googleaccount',
            name='google_email',
            field=models.CharField(max_length=254, unique=True, verbose_name='Adresse Google'),
        ),
        migrations.AlterField(
            model_name='googleaccount',
            name='linked_at',
            field=models.DateTimeField(auto_now=True, verbose_name='Relié le'),
        ),
        migrations.AddField(
            model_name='googleaccount',
            name='is_primary',
            field=models.BooleanField(default=False, verbose_name='Prioritaire'),
        ),
        migrations.AlterModelOptions(
            name='googleaccount',
            options={'ordering': ['-is_primary', 'google_email'], 'verbose_name': 'Compte Google de la troupe',
                     'verbose_name_plural': 'Comptes Google de la troupe'},
        ),
        migrations.AddConstraint(
            model_name='googleaccount',
            constraint=models.UniqueConstraint(condition=models.Q(is_primary=True), fields=('is_primary',),
                                               name='single_primary_google_account'),
        ),
        migrations.AddField(
            model_name='album',
            name='export_account',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name='+', to='converter.googleaccount'),
        ),
    ]
