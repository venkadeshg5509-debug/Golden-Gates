"""Create the Supabase Storage bucket used for property images.

Run: python manage.py create_storage_bucket
"""

from django.core.management.base import BaseCommand

from properties.storage import SupabaseStorage


class Command(BaseCommand):
    help = 'Create the Supabase Storage bucket for property images.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--public',
            type=str,
            choices=['true', 'false'],
            help='Make the bucket public (default: SUPABASE_STORAGE_PUBLIC).',
        )

    def handle(self, *args, **options):
        public = None
        if options['public']:
            public = options['public'] == 'true'
        storage = SupabaseStorage()
        created = storage.create_bucket(public=public)
        if created:
            self.stdout.write(
                self.style.SUCCESS(f'Bucket "{storage.bucket}" created.')
            )
        else:
            self.stdout.write(
                self.style.WARNING(f'Bucket "{storage.bucket}" already exists.')
            )
