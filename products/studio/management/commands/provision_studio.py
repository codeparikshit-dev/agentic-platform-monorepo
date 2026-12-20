import os
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand,CommandError
from django.db import transaction
from django.utils import timezone
from studio.models import Space,Member,Product,Task,Job,Slot

class Command(BaseCommand):
    help='Provision an isolated synthetic workspace. Reads PRODUCT_ACCOUNT_PASSWORD from the environment; never prints it.'
    def add_arguments(self,parser):
        parser.add_argument('--user',required=True)
        parser.add_argument('--space',default='Personal studio')
    @transaction.atomic
    def handle(self,*args,**options):
        User=get_user_model()
        if User.objects.filter(username=options['user']).exists(): raise CommandError('Account already exists; no password or data changed.')
        password=os.environ.get('PRODUCT_ACCOUNT_PASSWORD','')
        user=User(username=options['user'])
        validate_password(password,user)
        user.set_password(password); user.save()
        space=Space.objects.create(name=options['space'])
        Member.objects.create(space=space,user=user,role='owner')
        items=[('Radio One','Audio','Forma Works','Warm sound. A familiar dial. A new favorite corner.',2490,1),('Mushroom lamp','Lighting','Still Studio','A soft glow for slower evenings.',1850,2),('Sunday mug','Objects','Clay & Co.','A generous curve. A small everyday ritual.',650,3),('Slow clock','Objects','Minute Studio','Keep time without rushing through it.',1200,4),('Field headphones','Audio','Forma Works','A little quiet, wherever you are.',3200,5),('Good Things journal','Objects','Paper Practice','Room for ideas that have not found their shape.',420,6)]
        Product.objects.bulk_create([Product(space=space,name=n,category=c,vendor=v,description=d,price=p,artwork=a,stock=12) for n,c,v,d,p,a in items])
        for title,status in [('Explore the new collection','todo'),('Plan next week’s launch','doing'),('Write the studio principles','done')]: Task.objects.create(space=space,title=title,status=status)
        for title,company,location,description in [('Product Engineer','Fieldwork','Remote','Build accessible interfaces and reliable services with a small, thoughtful team.'),('Platform Engineer','Common Ground','Bengaluru','Help teams ship safely. Work on observability, deployment systems and developer experience.'),('Product Designer','Still Studio','Hybrid','Bring clarity to complex workflows through research, systems thinking and careful interaction design.')]: Job.objects.create(space=space,title=title,company=company,location=location,description=description)
        tomorrow=(timezone.now()+timedelta(days=1)).replace(hour=10,minute=0,second=0,microsecond=0)
        for day in range(7):
            for hour in (0,2,4): Slot.objects.create(space=space,service='Studio consultation (30 min)',starts_at=tomorrow+timedelta(days=day,hours=hour))
        self.stdout.write('Created account and isolated synthetic workspace. No external messages or payments sent.')
