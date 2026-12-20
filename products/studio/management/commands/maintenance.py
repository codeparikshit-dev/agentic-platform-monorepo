import time
from datetime import timedelta
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone
from studio.models import RateBucket

class Command(BaseCommand):
    help='Remove expired sessions and old rate-limit buckets; run daily.'
    def handle(self,*args,**options):
        call_command('clearsessions')
        count,_=RateBucket.objects.filter(window__lt=int(time.time())//60-1440).delete()
        self.stdout.write(f'Removed {count} expired rate buckets.')
