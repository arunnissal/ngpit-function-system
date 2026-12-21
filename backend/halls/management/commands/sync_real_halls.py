from django.core.management.base import BaseCommand
from django.db import transaction
from halls.catalog import LEGACY_DUMMY_HALL_REPLACEMENTS, REAL_HALLS
from halls.models import SeminarHall


class Command(BaseCommand):
    help = 'Upsert real seminar halls and computer/language labs (Stock Qty > 10) and clean up unreferenced dummy halls.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--remap-legacy',
            action='store_true',
            help='Remap existing FunctionRequests pointing to legacy dummy halls onto real halls before deleting the dummy rows.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        updated_count = 0
        real_halls_by_name = {}

        for entry in REAL_HALLS:
            hall, created = SeminarHall.objects.update_or_create(
                hall_name=entry['hall_name'],
                defaults={
                    'capacity': entry['capacity'],
                    'location': entry['location'],
                    'facilities': entry['facilities'],
                },
            )
            real_halls_by_name[hall.hall_name] = hall
            if created:
                created_count += 1
            else:
                updated_count += 1

        removed_dummy = 0
        kept_referenced_dummy = 0
        remapped_requests = 0

        for dummy_name, replacement_name in LEGACY_DUMMY_HALL_REPLACEMENTS.items():
            dummy_qs = SeminarHall.objects.filter(hall_name=dummy_name)
            for dummy_hall in dummy_qs:
                ref_count = dummy_hall.functionrequest_set.count()
                if ref_count > 0:
                    if options.get('remap_legacy'):
                        replacement_hall = real_halls_by_name[replacement_name]
                        remapped_requests += dummy_hall.functionrequest_set.update(venue=replacement_hall)
                        dummy_hall.delete()
                        removed_dummy += 1
                    else:
                        kept_referenced_dummy += 1
                else:
                    dummy_hall.delete()
                    removed_dummy += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Synced {len(REAL_HALLS)} real venues (created={created_count}, updated={updated_count}, '
                f'removed_dummy={removed_dummy}, kept_referenced_dummy={kept_referenced_dummy}, '
                f'remapped_requests={remapped_requests}).'
            )
        )
