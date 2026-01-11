from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from collections import defaultdict


class Command(BaseCommand):
    help = 'Fix duplicate users with the same email address'

    def handle(self, *args, **options):
        # Find users with duplicate emails
        email_groups = defaultdict(list)
        
        for user in User.objects.all():
            if user.email:
                email_groups[user.email.lower()].append(user)
        
        duplicates_found = False
        
        for email, users in email_groups.items():
            if len(users) > 1:
                duplicates_found = True
                self.stdout.write(f'Found {len(users)} users with email: {email}')
                
                # Keep the first user (oldest by ID) and delete the rest
                users.sort(key=lambda x: x.id)
                keep_user = users[0]
                delete_users = users[1:]
                
                self.stdout.write(f'Keeping user: {keep_user.username} (ID: {keep_user.id})')
                
                for user in delete_users:
                    self.stdout.write(f'Deleting user: {user.username} (ID: {user.id})')
                    user.delete()
        
        if not duplicates_found:
            self.stdout.write(self.style.SUCCESS('No duplicate users found.'))
        else:
            self.stdout.write(self.style.SUCCESS('Duplicate users have been cleaned up.'))
