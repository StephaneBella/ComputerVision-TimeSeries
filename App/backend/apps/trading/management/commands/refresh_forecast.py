"""
Tâche planifiable (Planificateur de tâches Windows / cron), par ex. chaque jour de bourse à 23h00 :
    python manage.py refresh_forecast
Renouvelle la prévision NVIDIA si le cycle courant a atteint ses 20 séances (ou toujours avec --force).

Repartir d'une date précise (ex. fin de la période testée dans le notebook) :
    python manage.py refresh_forecast --origin 2026-11-27
"""
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.trading.models import ForecastCycle
from apps.trading.services import get_current_cycle, realized_prices


class Command(BaseCommand):
    help = "Vérifie le cycle de prévision NVIDIA et le renouvelle s'il est arrivé à échéance."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Émettre une nouvelle prévision immédiatement.")
        parser.add_argument("--origin", help="Date d'origine AAAA-MM-JJ : clôture le cycle en cours et émet une "
                                             "prévision des 20 séances suivant cette date.")

    def handle(self, *args, **options):
        origin = None
        if options["origin"]:
            try:
                origin = date.fromisoformat(options["origin"])
            except ValueError:
                raise CommandError("--origin doit être au format AAAA-MM-JJ (ex. 2026-11-27).")
        manual = options["force"] or origin is not None
        trigger = ForecastCycle.Trigger.MANUAL if manual else ForecastCycle.Trigger.SCHEDULED
        cycle, series, refreshed = get_current_cycle(force=manual, trigger=trigger, origin=origin)
        elapsed = len(realized_prices(series, cycle))
        state = "nouvelle prévision émise" if refreshed else "cycle en cours conservé"
        self.stdout.write(self.style.SUCCESS(
            f"[{cycle.ticker}] {state} — origine {cycle.origin_date} ({cycle.origin_price:.2f} $), "
            f"{elapsed}/{cycle.horizon} séances écoulées, "
            f"cible J+{cycle.horizon} : {cycle.predictions[-1]['price']:.2f} $ le {cycle.predictions[-1]['date']}."
        ))
