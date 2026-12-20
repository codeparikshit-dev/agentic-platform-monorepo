"""Exercise actual HTTP, secure cookies and CSRF with a disposable synthetic account."""
import http.cookiejar
import json
import secrets
import time
import urllib.parse
import urllib.request
import uuid
from html.parser import HTMLParser
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand,CommandError
from django.db import connection
from studio.models import Member,Product,Order,Task,Booking,Job,Application,Entry,Space,Slot
import os

class Inputs(HTMLParser):
    def __init__(self): super().__init__();self.tokens=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='input' and attrs.get('name')=='csrfmiddlewaretoken':self.tokens.append(attrs.get('value'))

class Command(BaseCommand):
    def add_arguments(self,parser):parser.add_argument('--base',default='https://parikshit-omni.duckdns.org')
    def handle(self,*args,**options):
        base=options['base'].rstrip('/')
        if base!='https://parikshit-omni.duckdns.org':raise CommandError('Only the configured deployment origin is allowed.')
        username='smoke-'+uuid.uuid4().hex[:12]
        password=secrets.token_urlsafe(30)
        os.environ['PRODUCT_ACCOUNT_PASSWORD']=password
        call_command('provision_studio',user=username,space='Synthetic HTTP verification')
        user=get_user_model().objects.get(username=username)
        member=Member.objects.get(user=user)
        jar=http.cookiejar.CookieJar();client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        checks=[];samples=[]
        def request(path,data=None):
            started=time.perf_counter()
            headers={'Referer':base+'/products/','Origin':base}
            req=urllib.request.Request(base+path,urllib.parse.urlencode(data).encode() if data is not None else None,headers)
            with client.open(req,timeout=20) as response:
                html=response.read().decode();status=response.status
            samples.append(round((time.perf_counter()-started)*1000,2))
            if status!=200:raise CommandError('Unexpected HTTP status')
            return html
        def token(html):
            parser=Inputs();parser.feed(html)
            if not parser.tokens:raise CommandError('Missing CSRF form token')
            return parser.tokens[0]
        def post(action,data,html):return request('/products/action/'+action+'/',dict(data,csrfmiddlewaretoken=token(html)))
        try:
            html=request('/products/login/')
            html=request('/products/login/',{'username':username,'password':password,'csrfmiddlewaretoken':token(html)})
            if 'Nexora' not in html:raise CommandError('Login failed')
            session=[c for c in jar if c.name=='studio_session']
            if not session or not session[0].secure:raise CommandError('Secure session cookie missing')
            checks.append('HTTPS login, secure session and CSRF')
            product=Product.objects.filter(space=member.space).first()
            html=post('cart',{'product':product.pk,'quantity':1},html)
            key=uuid.uuid4();html=post('checkout',{'key':key},html);html=post('checkout',{'key':key},html)
            if Order.objects.filter(user=user).count()!=1:raise CommandError('Checkout replay failed')
            product.refresh_from_db()
            if product.stock!=11:raise CommandError('Stock mismatch')
            checks.append('Sandbox checkout and receipt replay')
            html=request('/products/workspace/');html=post('task',{'title':'HTTP acceptance'},html)
            task=Task.objects.get(space=member.space,title='HTTP acceptance')
            html=post('move',{'task':task.pk,'version':1,'status':'done'},html)
            task.refresh_from_db()
            if task.status!='done':raise CommandError('Task transition failed')
            checks.append('Workspace task creation and transition')
            html=request('/products/booking/');slot=Slot.objects.filter(space=member.space).first()
            html=post('reserve',{'slot':slot.pk,'contact':'Synthetic visitor'},html)
            if Booking.objects.filter(space=member.space,cancelled=False).count()!=1:raise CommandError('Booking failed')
            checks.append('Appointment reservation')
            html=request('/products/jobs/');job=Job.objects.filter(space=member.space).first()
            html=post('apply',{'job':job.pk,'cover':'Synthetic test note'},html)
            if Application.objects.filter(user=user).count()!=1:raise CommandError('Application failed')
            checks.append('Application tracker')
            html=request('/products/finance/')
            html=post('entry',{'date':'2026-12-20','description':'Synthetic lunch','category':'Food','amount':'-25','key':uuid.uuid4()},html)
            if Entry.objects.filter(user=user).count()!=1:raise CommandError('Ledger write failed')
            checks.append('Personal ledger')
            with connection.cursor() as cursor:
                cursor.execute("SELECT has_table_privilege(current_user,c.oid,'SELECT') FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='billing' AND c.relname IN ('ledger','approvals')")
                permissions=cursor.fetchall()
                if len(permissions)!=2 or any(row[0] for row in permissions):raise CommandError('Missing or excessive billing boundary')
            checks.append('Runtime database role boundary')
            result={'checks':checks,'http_requests':len(samples),'roundtrip_ms':samples,'scope':'synthetic HTTPS workflows; no real payments or external messages'}
            self.stdout.write(json.dumps(result))
        finally:
            # Only the explicitly named synthetic workspace and its account are removed.
            Booking.objects.filter(space=member.space,user=user).delete()
            Application.objects.filter(space=member.space,user=user).delete()
            Space.objects.filter(pk=member.space_id,name='Synthetic HTTP verification').delete()
            user.delete()
            os.environ.pop('PRODUCT_ACCOUNT_PASSWORD',None)
