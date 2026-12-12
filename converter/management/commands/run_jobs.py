import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from converter.jobs import recover_interrupted_jobs, run_pending_jobs


class Command(BaseCommand):
    help = "Worker : traite les conversions et exports Drive en file d'attente (à lancer via systemd)"

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true',
                            help="Traite la file une fois puis s'arrête")
        parser.add_argument('--interval', type=float, default=2.0,
                            help="Secondes entre deux vérifications de la file (défaut : 2)")

    def handle(self, *args, **options):
        recovered = recover_interrupted_jobs()
        if recovered:
            self.stdout.write(self.style.WARNING(
                f"{recovered} conversion(s) interrompue(s) passée(s) en erreur (exports Drive compris)"))

        while True:
            close_old_connections()
            processed = run_pending_jobs()
            if processed:
                self.stdout.write(f"{processed} album(s) traité(s)")
            if options['once']:
                return
            time.sleep(options['interval'])
