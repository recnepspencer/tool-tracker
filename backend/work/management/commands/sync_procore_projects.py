from django.core.management.base import BaseCommand

from work import procore, procore_client


class Command(BaseCommand):
    help = "Sync jobs with Procore projects for every company that set a Procore company ID."

    def handle(self, *args, **options):
        if not procore_client.configured():
            self.stdout.write("Procore is not configured on this server; nothing to sync.")
            return
        results = procore.sync_all()
        failed = [connection for connection in results if connection.last_error_code]
        # Company IDs and error codes only; messages could name a customer's Procore company.
        for connection in failed:
            self.stdout.write(f"{connection.company_id}: {connection.last_error_code}")
        self.stdout.write(f"Synced {len(results) - len(failed)} of {len(results)} companies.")
