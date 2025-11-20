from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from accounts.models import User

User = get_user_model()


class Command(BaseCommand):
    help = 'Create a superuser for the inventory management system'

    def add_arguments(self, parser):
        parser.add_argument('--email', type=str, help='Email address')
        parser.add_argument('--first-name', type=str, help='First name')
        parser.add_argument('--last-name', type=str, help='Last name')
        parser.add_argument('--password', type=str, help='Password')

    def handle(self, *args, **options):
        email = options.get('email')
        first_name = options.get('first_name')
        last_name = options.get('last_name')
        password = options.get('password')

        if not email:
            email = input('Email: ')
        if not first_name:
            first_name = input('First name: ')
        if not last_name:
            last_name = input('Last name: ')
        if not password:
            password = input('Password: ')

        try:
            user = User.objects.create_user(
                email=email,
                first_name=first_name,
                last_name=last_name,
                password=password,
                role='super_admin',
                is_staff=True,
                is_superuser=True
            )
            self.stdout.write(
                self.style.SUCCESS(f'Successfully created superuser: {email}')
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error creating superuser: {e}')
            )
