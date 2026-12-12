"""Migration 0018 : les comptes Google personnels sont révoqués puis supprimés."""
from unittest import mock

from cryptography.fernet import Fernet
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings

from converter import google_account

KEY = Fernet.generate_key().decode()


@override_settings(GOOGLE_TOKEN_ENCRYPTION_KEY=KEY)
class SharedAccountsMigrationTests(TransactionTestCase):
    before = [("converter", "0017_userprofile_google_allowed")]
    after = [("converter", "0018_shared_google_accounts")]

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        self.migrate(executor_leaf_nodes())
        super().tearDown()

    def test_personal_accounts_are_revoked_and_removed(self):
        apps = self.migrate(self.before)
        User = apps.get_model("auth", "User")
        GoogleAccount = apps.get_model("converter", "GoogleAccount")
        user = User.objects.create(username="alice")
        GoogleAccount.objects.create(user=user, google_email="alice@example.com",
                                     refresh_token_encrypted=google_account.encrypt_token("perso"))

        with mock.patch.object(google_account.requests, "post", return_value=mock.Mock(status_code=200)) as post:
            apps = self.migrate(self.after)

        post.assert_called_once_with(google_account.REVOKE_URL, data={"token": "perso"}, timeout=10)
        self.assertFalse(apps.get_model("converter", "GoogleAccount").objects.exists())


def executor_leaf_nodes():
    executor = MigrationExecutor(connection)
    return executor.loader.graph.leaf_nodes()
