from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create or update a local development admin user."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="admin", help="Admin username")
        parser.add_argument("--password", default="admin", help="Admin password")
        parser.add_argument(
            "--update-existing",
            action="store_true",
            help="Reset password and permissions when the user already exists.",
        )
        parser.add_argument(
            "--allow-production",
            action="store_true",
            help="Allow creating this user when DEBUG=False. Avoid this for real production.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["allow_production"]:
            self.stdout.write(self.style.WARNING(
                "Skipped dev admin creation because DEBUG=False."
            ))
            return

        username = options["username"]
        password = options["password"]
        User = get_user_model()
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "is_staff": True,
                "is_superuser": True,
            },
        )

        if created or options["update_existing"]:
            user.set_password(password)
            user.is_staff = True
            user.is_superuser = True
            user.save(update_fields=["password", "is_staff", "is_superuser"])

        action = "Created" if created else "Ready"
        self.stdout.write(self.style.SUCCESS(
            f"{action} dev admin user: username={username}, password={password}"
        ))
