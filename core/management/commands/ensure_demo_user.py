from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create or refresh the public demo account from DEMO_USERNAME and DEMO_PASSWORD."

    def handle(self, *args, **options):
        if not (settings.DEMO_USERNAME and settings.DEMO_PASSWORD):
            self.stdout.write("DEMO_USERNAME / DEMO_PASSWORD not set: no demo account.")
            return

        user, created = get_user_model().objects.get_or_create(
            username=settings.DEMO_USERNAME, defaults={"first_name": "Visitante"}
        )
        # Reset the password every time, in case a visitor changed it, and keep it out of the admin.
        user.set_password(settings.DEMO_PASSWORD)
        user.is_active = True
        user.is_staff = False
        user.is_superuser = False
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Demo account {'created' if created else 'refreshed'}: {user.username}"))
