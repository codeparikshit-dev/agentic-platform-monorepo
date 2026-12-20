import concurrent.futures
import uuid
from datetime import timedelta
from decimal import Decimal
from unittest import skipUnless
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection,connections,close_old_connections
from django.test import TestCase,TransactionTestCase,Client,override_settings
from django.utils import timezone
from .models import *
from . import services

TEST_SETTINGS=dict(SECURE_SSL_REDIRECT=False,STORAGES={'default':{'BACKEND':'django.core.files.storage.FileSystemStorage'},'staticfiles':{'BACKEND':'django.contrib.staticfiles.storage.StaticFilesStorage'}})

def setup_space(username='owner'):
    user=get_user_model().objects.create_user(username=username,password='a-private-test-password')
    space=Space.objects.create(name=username+' space')
    member=Member.objects.create(space=space,user=user,role='owner')
    return user,space,member

@override_settings(**TEST_SETTINGS)
class ProductTests(TestCase):
    def setUp(self):
        self.user,self.space,self.member=setup_space()
        self.other,self.foreign,self.foreign_member=setup_space('other')
        self.client.force_login(self.user)
        self.product=Product.objects.create(space=self.space,name='Radio',vendor='Studio',category='Audio',price=Decimal('25.00'),stock=2)
    def post(self,action,data): return self.client.post('/products/action/'+action+'/',data)
    def test_all_five_pages_and_security_headers(self):
        for app in ('commerce','workspace','booking','jobs','finance'):
            r=self.client.get('/products/'+app+'/')
            self.assertEqual(r.status_code,200)
            self.assertEqual(r['Cache-Control'],'private, no-store')
            self.assertEqual(r['X-Frame-Options'],'DENY')
            self.assertIn("form-action 'self'",r['Content-Security-Policy'])
    @override_settings(DEBUG=False, STORAGES={'default':{'BACKEND':'django.core.files.storage.FileSystemStorage'},'staticfiles':{'BACKEND':'whitenoise.storage.CompressedManifestStaticFilesStorage'}})
    def test_production_asset_manifest_renders_all_pages(self):
        for app in ('commerce','workspace','booking','jobs','finance'):
            response=self.client.get('/products/'+app+'/',secure=True)
            self.assertEqual(response.status_code,200)
        self.assertContains(self.client.get('/products/commerce/',secure=True),'object-1.')
    def test_anonymous_cannot_access_private_workflows(self):
        self.client.logout()
        for app in ('commerce','workspace','booking','jobs','finance'):
            self.assertEqual(self.client.get('/products/'+app+'/').status_code,302)
        self.assertEqual(self.post('cart',{'product':self.product.pk,'quantity':1}).status_code,302)
    def test_csrf_is_required(self):
        client=Client(enforce_csrf_checks=True); client.force_login(self.user)
        self.assertEqual(client.post('/products/action/task/',{'title':'bad'}).status_code,403)
    def test_viewer_cannot_write(self):
        self.member.role='viewer'; self.member.save()
        self.assertEqual(self.post('task',{'title':'No'}).status_code,403)
        self.assertFalse(Task.objects.exists())
    def test_cross_workspace_ids_rejected(self):
        p=Product.objects.create(space=self.foreign,name='Private',vendor='Other',category='Audio',price=1)
        self.assertEqual(self.post('cart',{'product':p.pk,'quantity':1}).status_code,404)
        self.assertNotContains(self.client.get('/products/commerce/'),'Private')
        task=Task.objects.create(space=self.foreign,title='Private task')
        self.assertEqual(self.post('move',{'task':task.pk,'version':1,'status':'done'}).status_code,404)
    def test_server_calculates_checkout_and_replays_receipt(self):
        self.post('cart',{'product':self.product.pk,'quantity':2,'price':'0.01'})
        key=uuid.uuid4()
        self.post('checkout',{'key':key,'total':'0.01'})
        self.post('checkout',{'key':key})
        order=Order.objects.get()
        self.assertEqual(order.total,Decimal('50'))
        self.product.refresh_from_db(); self.assertEqual(self.product.stock,0)
        self.assertEqual(Order.objects.count(),1)
    def test_insufficient_stock_rolls_back_whole_cart(self):
        other=Product.objects.create(space=self.space,name='Lamp',price=10,stock=0)
        CartLine.objects.create(space=self.space,user=self.user,product=self.product,quantity=1)
        CartLine.objects.create(space=self.space,user=self.user,product=other,quantity=1)
        with self.assertRaises(ValidationError): services.checkout(self.member,self.user,uuid.uuid4())
        self.product.refresh_from_db(); self.assertEqual(self.product.stock,2)
        self.assertEqual(CartLine.objects.count(),2)
        self.assertFalse(Order.objects.exists())
    def test_task_version_conflict(self):
        task=Task.objects.create(space=self.space,title='Review')
        self.post('move',{'task':task.pk,'version':1,'status':'doing'})
        self.post('move',{'task':task.pk,'version':1,'status':'done'})
        task.refresh_from_db(); self.assertEqual(task.status,'doing'); self.assertEqual(task.version,2)
    def test_message_html_escaped(self):
        self.post('message',{'body':'<script>alert(1)</script>'})
        r=self.client.get('/products/workspace/')
        self.assertContains(r,'&lt;script&gt;'); self.assertNotContains(r,'<script>alert')
    def test_document_is_private_attachment(self):
        self.post('upload',{'file':SimpleUploadedFile('note.txt',b'Private notes')})
        doc=Document.objects.get()
        r=self.client.get(f'/products/document/{doc.pk}/')
        self.assertEqual(r.content,b'Private notes'); self.assertIn('attachment',r['Content-Disposition'])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f'/products/document/{doc.pk}/').status_code,404)
    def test_binary_and_oversize_uploads_rejected(self):
        for contents in (b'\xff\x00',b'a'*(512*1024+1)):
            self.post('upload',{'file':SimpleUploadedFile('file.txt',contents)})
        self.assertFalse(Document.objects.exists())
    def test_reservation_cancellation_reopens_slot(self):
        slot=Slot.objects.create(space=self.space,service='Consultation',starts_at=timezone.now()+timedelta(days=1))
        self.post('reserve',{'slot':slot.pk,'contact':'Alex'})
        self.post('reserve',{'slot':slot.pk,'contact':'Alex again'})
        self.assertEqual(Booking.objects.count(),1)
        self.post('cancel',{'booking':Booking.objects.get().pk})
        self.post('reserve',{'slot':slot.pk,'contact':'Alex'})
        self.assertEqual(Booking.objects.filter(cancelled=False).count(),1)
    def test_past_or_foreign_slots_fail(self):
        slot=Slot.objects.create(space=self.space,service='Past',starts_at=timezone.now()-timedelta(days=1))
        self.post('reserve',{'slot':slot.pk,'contact':'Alex'})
        slot=Slot.objects.create(space=self.foreign,service='Private',starts_at=timezone.now()+timedelta(days=1))
        self.assertEqual(self.post('reserve',{'slot':slot.pk,'contact':'Alex'}).status_code,404)
        self.assertFalse(Booking.objects.exists())
    def test_application_idempotency_and_status(self):
        job=Job.objects.create(space=self.space,title='Engineer',company='Studio',location='Remote',description='Build')
        for _ in range(2): self.post('apply',{'job':job.pk,'cover':'My experience'})
        application=Application.objects.get()
        self.post('application-stage',{'application':application.pk,'status':'interview'})
        application.refresh_from_db(); self.assertEqual(application.status,'interview')
    def test_personal_finance_is_not_shared_with_team(self):
        teammate=get_user_model().objects.create_user(username='colleague')
        Member.objects.create(space=self.space,user=teammate,role='editor')
        Entry.objects.create(space=self.space,user=teammate,date=timezone.localdate(),description='Private salary',category='Salary',amount=100,fingerprint='private')
        self.assertNotContains(self.client.get('/products/finance/'),'Private salary')
        self.assertNotIn(b'Private salary',self.client.get('/products/export/').content)
    def test_money_replay_and_payload_change(self):
        data={'date':'2026-12-20','description':'Coffee','category':'Food','amount':'-40.50','key':str(uuid.uuid4())}
        self.post('entry',data); self.post('entry',data)
        self.post('entry',{**data,'amount':'-99'})
        self.assertEqual(Entry.objects.count(),1); self.assertEqual(Entry.objects.get().amount,Decimal('-40.50'))
    def test_csv_import_atomic_and_deduplicated(self):
        good=b'date,description,category,amount\n2026-12-20,Coffee,Food,-50\n'
        for _ in range(2): self.post('import',{'file':SimpleUploadedFile('bank.csv',good)})
        self.assertEqual(Entry.objects.count(),1)
        bad=good+b'2026-12-21,New,Food,-60\nno-date,Bad,Food,-80\n'
        self.post('import',{'file':SimpleUploadedFile('bank.csv',bad)})
        self.assertEqual(Entry.objects.count(),1)
    def test_csv_formula_neutralized(self):
        Entry.objects.create(space=self.space,user=self.user,date=timezone.localdate(),description='=1+1',category='@SUM(1)',amount=-10,fingerprint='x')
        r=self.client.get('/products/export/'); self.assertIn(b"'=1+1",r.content); self.assertIn(b"'@SUM",r.content)
    def test_rate_limit_login(self):
        self.client.logout()
        for _ in range(10): self.client.post('/products/login/',{'username':'missing','password':'bad'})
        r=self.client.post('/products/login/',{'username':'missing','password':'bad'})
        self.assertEqual(r.status_code,429); self.assertEqual(r['Retry-After'],'60')
    def test_get_cannot_mutate(self):
        self.assertEqual(self.client.get('/products/action/task/').status_code,405)
    def test_audit_records_actor(self):
        self.post('task',{'title':'Plan'})
        audit=Audit.objects.get(); self.assertEqual(audit.actor,self.user); self.assertEqual(audit.space,self.space)
    def test_password_change_requires_current_password_and_invalidates_other_sessions(self):
        other_session=Client(); other_session.force_login(self.user)
        data={'old_password':'wrong','new_password1':'updated-private-test-password','new_password2':'updated-private-test-password'}
        self.assertEqual(self.client.post('/products/account/password/',data).status_code,200)
        self.user.refresh_from_db();self.assertTrue(self.user.check_password('a-private-test-password'))
        data['old_password']='a-private-test-password'
        self.assertEqual(self.client.post('/products/account/password/',data).status_code,302)
        self.assertEqual(other_session.get('/products/commerce/').status_code,302)
        self.assertEqual(self.client.get('/products/commerce/').status_code,200)

@skipUnless(connection.vendor=='postgresql','Requires separate PostgreSQL sessions')
class ContentionTests(TransactionTestCase):
    def test_stock_cannot_be_oversold(self):
        user,space,member=setup_space('buyer')
        product=Product.objects.create(space=space,name='Last radio',price=25,stock=1)
        users=[]
        for n in range(12):
            u=get_user_model().objects.create_user(username=f'buyer-{n}')
            m=Member.objects.create(space=space,user=u,role='editor')
            CartLine.objects.create(space=space,user=u,product=product,quantity=1)
            users.append((u.pk,m.pk))
        def buy(pair):
            close_old_connections()
            try:
                u=get_user_model().objects.get(pk=pair[0]);m=Member.objects.get(pk=pair[1])
                try: services.checkout(m,u,uuid.uuid4()); return 'confirmed'
                except ValidationError: return 'rejected'
            finally: connections.close_all()
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool: result=list(pool.map(buy,users))
        self.assertEqual(result.count('confirmed'),1);self.assertEqual(result.count('rejected'),11)
        product.refresh_from_db(); self.assertEqual(product.stock,0)
    def test_only_one_reservation_wins(self):
        user,space,member=setup_space('booking')
        slot=Slot.objects.create(space=space,service='One slot',starts_at=timezone.now()+timedelta(days=1))
        def book(n):
            close_old_connections()
            try:
                u=get_user_model().objects.get(pk=user.pk); m=Member.objects.get(pk=member.pk)
                try: services.reserve(m,u,slot.pk,f'Person {n}');return 'confirmed'
                except ValidationError:return 'rejected'
            finally:connections.close_all()
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool: result=list(pool.map(book,range(12)))
        self.assertEqual(result.count('confirmed'),1);self.assertEqual(result.count('rejected'),11)
