# Tasks

## 1. Modèle et admin

- [x] 1.1 `GoogleAccount` sans utilisateur, adresse unique, `is_primary` (un seul prioritaire), `Album.export_account` ; migration 0018 qui révoque puis supprime les comptes personnels. Vérif : test de migration (`test_migrations`), `makemigrations --check` propre.
- [x] 1.2 Admin « Comptes Google de la troupe » : bouton « Relier un compte Google », action « Rendre prioritaire », suppression avec révocation, pas d'ajout à la main. Vérif : tests admin ; page vue en dev.

## 2. Liaison

- [x] 2.1 Vues `google/connect/` et `google/callback/` réservées au staff, retour vers l'admin, premier compte prioritaire ; suppression de `google/disconnect/` et du bouton personnel. Vérif : tests, dont non-staff refusé et state invalide → 400.

## 3. Export

- [x] 3.1 Choix du compte dans la fenêtre d'export (prioritaire coché) ; export direct avec un seul compte et une année connue. Vérif : tests de template et de vue ; fenêtre vue en dev à 375 px.
- [x] 3.2 Bascule sur l'autre compte quand le Drive est plein, prioritaire d'abord ; compte utilisé affiché. Vérif : tests (bascule au premier fichier, en cours d'export, tous pleins).
- [x] 3.3 Token révoqué : message pour l'administrateur, compte conservé. Vérif : test.

## 4. Documentation et déploiement

- [x] 4.1 README : comptes de la troupe. Vérif : relecture.
- [x] 4.2 Déploiement : `migrate` (0018), redémarrage des deux services, liaison des 2 comptes dans l'admin, le bon prioritaire. Vérif : un export réel en prod.
- [x] 4.3 Vérifier que le second compte a le droit de modifier le dossier « Générale ». Vérif : un export réel avec ce compte.
