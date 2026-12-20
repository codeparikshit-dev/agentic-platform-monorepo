import csv
import hashlib
import uuid
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction, connection
from django.db.models import Sum,Q
from django.http import Http404,HttpResponse,JsonResponse
from django.shortcuts import render,redirect,get_object_or_404
from django.views.decorators.http import require_POST,require_GET
from django.utils import timezone
from . import forms, services
from .models import *

PRODUCTS = {
 'commerce': ('Nexora','Objects with a point of view.','A considered collection. Independent makers. Everyday essentials.'),
 'workspace': ('Orbit','Good work, in good company.','A quieter place for your team to plan, share and move forward.'),
 'booking': ('BookFlow','Make room for what matters.','Appointments, people and the little details that make service feel personal.'),
 'jobs': ('HirePilot','Your next chapter starts here.','Discover thoughtful teams. Keep every application moving.'),
 'finance': ('LedgerMind','A little clarity goes a long way.','Know where your money goes. Make space for what comes next.')
}

def membership(request):
    return get_object_or_404(Member.objects.select_related('space'),user=request.user)

def home(request):
    return render(request,'home.html',{'products':PRODUCTS})

@require_GET
def health(request):
    with connection.cursor() as cursor: cursor.execute('SELECT 1')
    return JsonResponse({'status':'healthy','scope':'product-suite','payment_mode':'sandbox'})

@login_required
def dashboard(request,app):
    if app not in PRODUCTS: raise Http404
    member=membership(request)
    s=member.space
    q=request.GET.get('q','').strip()[:100]
    context=dict(app=app,brand=PRODUCTS[app][0],heading=PRODUCTS[app][1],intro=PRODUCTS[app][2],member=member,key=uuid.uuid4(),q=q,today=timezone.localdate(),products_nav=PRODUCTS)
    if app=='commerce':
        products=Product.objects.filter(space=s).order_by('pk')
        category=request.GET.get('category','')[:30]
        if q: products=products.filter(Q(name__icontains=q)|Q(vendor__icontains=q))
        if category: products=products.filter(category=category)
        cart=list(CartLine.objects.filter(space=s,user=request.user).select_related('product').order_by('pk'))
        context.update(items=Paginator(products,12).get_page(request.GET.get('page')),categories=Product.objects.filter(space=s).values_list('category',flat=True).distinct(),category=category,cart=cart,total=sum((x.total for x in cart),Decimal('0')),orders=Order.objects.filter(space=s,user=request.user).order_by('-pk')[:10])
    elif app=='workspace':
        tasks=Task.objects.filter(space=s).order_by('-pk')[:100]
        context.update(columns=[(key,label,[t for t in tasks if t.status==key]) for key,label in [('todo','To do'),('doing','In progress'),('done','Complete')]],chat=Message.objects.filter(space=s).select_related('author').order_by('-pk')[:40],documents=Document.objects.filter(space=s).defer('contents').order_by('-pk')[:30])
    elif app=='booking':
        active=Booking.objects.filter(space=s,cancelled=False).values_list('slot_id',flat=True)
        context.update(slots=Slot.objects.filter(space=s,starts_at__gt=timezone.now()).exclude(pk__in=active).order_by('starts_at')[:30],bookings=Booking.objects.filter(space=s,user=request.user).select_related('slot').order_by('-pk')[:20],leads=Lead.objects.filter(space=s).order_by('-pk')[:50])
    elif app=='jobs':
        jobs=Job.objects.filter(space=s).order_by('-pk')
        if q: jobs=jobs.filter(Q(title__icontains=q)|Q(location__icontains=q)|Q(company__icontains=q))
        context.update(jobs=Paginator(jobs,12).get_page(request.GET.get('page')),applications=Application.objects.filter(space=s,user=request.user).select_related('job').order_by('-pk')[:50])
    else:
        entries=Entry.objects.filter(space=s,user=request.user).order_by('-date','-pk')
        month=timezone.localdate().replace(day=1)
        monthly=entries.filter(date__gte=month,date__lte=timezone.localdate())
        income=monthly.filter(amount__gt=0).aggregate(t=Sum('amount'))['t'] or Decimal('0')
        spent=-(monthly.filter(amount__lt=0).aggregate(t=Sum('amount'))['t'] or Decimal('0'))
        budgets=[]
        for b in Budget.objects.filter(space=s,user=request.user):
            used=-(monthly.filter(category=b.category,amount__lt=0).aggregate(t=Sum('amount'))['t'] or Decimal('0'))
            budgets.append({'category':b.category,'amount':b.amount,'used':used,'percent':min(100,round(100*used/b.amount)),'over':used>b.amount})
        context.update(entries=Paginator(entries,20).get_page(request.GET.get('page')),income=income,spent=spent,balance=income-spent,budgets=budgets)
    return render(request,'dashboard.html',context)

ACTION_FORMS = {'cart':('commerce',forms.AddCart),'checkout':('commerce',forms.Checkout),'clear-cart':('commerce',forms.Checkout),'task':('workspace',forms.TaskForm),'move':('workspace',forms.MoveTask),'message':('workspace',forms.Chat),'upload':('workspace',forms.Upload),'reserve':('booking',forms.Reserve),'cancel':('booking',forms.Cancel),'lead':('booking',forms.LeadForm),'lead-stage':('booking',forms.LeadStage),'apply':('jobs',forms.Apply),'application-stage':('jobs',forms.ApplicationStage),'entry':('finance',forms.Money),'budget':('finance',forms.BudgetForm),'import':('finance',forms.ImportCSV)}

@login_required
@require_POST
def action(request,name):
    if name not in ACTION_FORMS: raise Http404
    app,Form=ACTION_FORMS[name]
    member=membership(request)
    if member.role not in ('owner','editor'): raise PermissionDenied('Read-only member')
    form=Form(request.POST,request.FILES)
    if not form.is_valid():
        messages.error(request,form.errors.as_text())
        return redirect('dashboard',app=app)
    data=form.cleaned_data
    s=member.space
    try:
        with transaction.atomic():
            # Per-member serialization prevents duplicate local edits and quota races.
            Member.objects.select_for_update().get(pk=member.pk)
            if Audit.objects.filter(space=s).count()>=100000: raise ValidationError('Workspace capacity reached. Contact your operator.')
            obj=None
            if name=='cart':
                product=get_object_or_404(Product,space=s,pk=data['product'])
                if data['quantity']>product.stock: raise ValidationError('Not enough stock for that quantity.')
                obj,_=CartLine.objects.update_or_create(space=s,user=request.user,product=product,defaults={'quantity':data['quantity']})
            elif name=='clear-cart': CartLine.objects.filter(space=s,user=request.user).delete()
            elif name=='checkout': obj=services.checkout(member,request.user,data['key'])
            elif name=='task': obj=Task.objects.create(space=s,**data)
            elif name=='move':
                obj=get_object_or_404(Task.objects.select_for_update(),space=s,pk=data['task'])
                if obj.version!=data['version']: raise ValidationError('This task changed in another tab. Refresh before moving it.')
                obj.status=data['status']; obj.version+=1; obj.save()
            elif name=='message': obj=Message.objects.create(space=s,author=request.user,**data)
            elif name=='upload':
                if Document.objects.filter(space=s).count()>=50: raise ValidationError('Document quota reached (50 files).')
                file=data['file']; obj=Document.objects.create(space=s,author=request.user,title=file.name[:100],contents=file.read())
            elif name=='reserve': obj=services.reserve(member,request.user,data['slot'],data['contact'])
            elif name=='cancel':
                obj=get_object_or_404(Booking.objects.select_for_update(),space=s,user=request.user,pk=data['booking'])
                obj.cancelled=True; obj.save(update_fields=['cancelled'])
            elif name=='lead': obj=Lead.objects.create(space=s,**data)
            elif name=='lead-stage':
                obj=get_object_or_404(Lead,space=s,pk=data['lead']); obj.stage=data['stage']; obj.save(update_fields=['stage'])
            elif name=='apply':
                job=get_object_or_404(Job,space=s,pk=data['job'])
                obj,created=Application.objects.get_or_create(space=s,user=request.user,job=job,defaults={'cover':data['cover']})
                if not created: raise ValidationError('You already applied to this role.')
            elif name=='application-stage':
                obj=get_object_or_404(Application,space=s,user=request.user,pk=data['application']); obj.status=data['status']; obj.save(update_fields=['status'])
            elif name=='entry':
                fingerprint=hashlib.sha256(str(data.pop('key')).encode()).hexdigest()
                obj,created=Entry.objects.get_or_create(space=s,user=request.user,fingerprint=fingerprint,defaults=data)
                if not created and any(getattr(obj,k)!=v for k,v in data.items()): raise ValidationError('This submission key was already used for different data.')
            elif name=='budget':
                obj,_=Budget.objects.update_or_create(space=s,user=request.user,category=data['category'],defaults={'amount':data['amount']})
            elif name=='import':
                count=services.import_entries(member,request.user,data['file'])
                messages.info(request,f'{count} new transactions imported; identical rows skipped.')
            Audit.objects.create(space=s,actor=request.user,action=name,object_id=str(obj.pk) if obj else '')
        messages.success(request,'Saved. Sandbox checkout never charges real money.' if name=='checkout' else 'Saved successfully.')
    except ValidationError as exc: messages.error(request,' '.join(exc.messages))
    except IntegrityError: messages.error(request,'That action conflicts with an existing record. Refresh and try again.')
    return redirect('dashboard',app=app)

@login_required
@require_GET
def download(request,pk):
    doc=get_object_or_404(Document,space=membership(request).space,pk=pk)
    response=HttpResponse(bytes(doc.contents),content_type='text/plain; charset=utf-8')
    response['Content-Disposition']=f'attachment; filename="document-{doc.pk}.txt"'
    return response

@login_required
@require_GET
def export(request):
    s=membership(request).space
    response=HttpResponse(content_type='text/csv')
    response['Content-Disposition']='attachment; filename="transactions.csv"'
    writer=csv.writer(response); writer.writerow(['date','description','category','amount'])
    def safe(value):
        value=str(value)
        return "'"+value if value.lstrip().startswith(('=','+','-','@','\t','\r')) else value
    for entry in Entry.objects.filter(space=s,user=request.user).order_by('date')[:10000]:
        writer.writerow([entry.date,safe(entry.description),safe(entry.category),str(entry.amount)])
    return response
