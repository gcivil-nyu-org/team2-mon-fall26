from django.core.management.base import BaseCommand, CommandError

from places.importing import import_places
from places.models import PointOfInterest


class Command(BaseCommand):
    help = "Import named cafes, libraries, bookstores, galleries and museums from Overpass JSON."

    def add_arguments(self, parser):
        parser.add_argument(
            "path", help="Path to an Overpass JSON snapshot (out center)."
        )
        parser.add_argument(
            "--acquired-at", help="ISO 8601 acquisition time with timezone."
        )
        parser.add_argument(
            "--if-empty", action="store_true", help="Skip a populated catalog."
        )

    def handle(self, *args, **options):
        if options["if_empty"] and PointOfInterest.objects.exists():
            self.stdout.write("Place catalog already contains data; import skipped.")
            return
        try:
            created, updated = import_places(options["path"], options["acquired_at"])
        except (OSError, ValueError) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(
            self.style.SUCCESS(f"Places: {created} created, {updated} updated.")
        )
