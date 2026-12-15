"""Create demo accounts for local development. Credentials come from the environment
(see .env.example); nothing is created when DEMO_PASSWORD is not set."""
import os

from django.core.management.base import BaseCommand

from accounts.models import Role, User

DEMO_USERS = [
    {"email": "admin@iqama.test", "first_name": "Amina", "last_name": "Admin", "role": Role.ADMIN, "is_staff": True},
    {"email": "student@iqama.test", "first_name": "Sami", "last_name": "Student", "role": Role.STUDENT,
     "student_number": "202600001", "residence": "Résidence A", "room": "B-214"},
    {"email": "student2@iqama.test", "first_name": "Lina", "last_name": "Benali", "role": Role.STUDENT,
     "student_number": "202600002", "residence": "Résidence A", "room": "C-105"},
    {"email": "employer@iqama.test", "first_name": "Karim", "last_name": "Haddad", "role": Role.EMPLOYER,
     "company_name": "Café Central"},
]


class Command(BaseCommand):
    help = "Create demo accounts (admin, two students, one local business)."

    def handle(self, *args, **options):
        password = os.environ.get("DEMO_PASSWORD")
        if not password:
            self.stdout.write(self.style.WARNING("DEMO_PASSWORD not set: no demo account created."))
            return
        for data in DEMO_USERS:
            if User.objects.filter(email=data["email"]).exists():
                continue
            User.objects.create_user(password=password, **data)
            self.stdout.write(f"created {data['email']} ({data['role']})")
