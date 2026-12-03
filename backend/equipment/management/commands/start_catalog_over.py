from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from equipment.models import ToolAsset, ToolModel
from equipment.starter_catalog import start_catalog_over


class Command(BaseCommand):
    help = "Delete every tool and catalog model, and start every company on the starter categories."

    def add_arguments(self, parser):
        parser.add_argument("--delete-every-tool", action="store_true", required=True)

    def handle(self, *args, **options):
        if not (settings.DEBUG or settings.NELSON_ENVIRONMENT == "testing"):
            raise CommandError("Only runs locally or with NELSON_ENVIRONMENT=testing.")
        tools, models = ToolAsset.objects.count(), ToolModel.objects.count()
        start_catalog_over()
        self.stdout.write(
            f"Deleted {tools} tools and {models} models; every company has the starter categories."
        )
