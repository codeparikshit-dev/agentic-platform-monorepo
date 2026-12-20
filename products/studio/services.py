import csv
import hashlib
import io
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from .models import *
from .forms import Money

@transaction.atomic
def checkout(member, user, key):
    # Serialize a user's cart across checkout and cart edits. Lock products in PK order.
    Member.objects.select_for_update().get(pk=member.pk)
    existing = Order.objects.filter(user=user,key=key).first()
    if existing: return existing
    cart = list(CartLine.objects.filter(space=member.space,user=user).order_by('product_id'))
    if not cart: raise ValidationError('Your bag is empty.')
    products = {p.pk:p for p in Product.objects.select_for_update().filter(space=member.space,pk__in=[c.product_id for c in cart]).order_by('pk')}
    lines=[]
    total=Decimal('0')
    for line in cart:
        p=products[line.product_id]
        if p.stock < line.quantity: raise ValidationError(f'{p.name} has insufficient stock. Your bag has been kept.')
        p.stock -= line.quantity
        p.save(update_fields=['stock'])
        total += p.price * line.quantity
        lines.append({'name':p.name,'quantity':line.quantity,'price':str(p.price)})
    order=Order.objects.create(space=member.space,user=user,key=key,total=total,lines=lines)
    CartLine.objects.filter(user=user,space=member.space).delete()
    return order

@transaction.atomic
def reserve(member,user,slot_id,contact):
    slot=get_object_or_404(Slot.objects.select_for_update(),pk=slot_id,space=member.space)
    if slot.starts_at <= timezone.now(): raise ValidationError('This appointment is in the past.')
    if Booking.objects.filter(slot=slot,cancelled=False).exists(): raise ValidationError('That time has just been reserved. Choose another slot.')
    return Booking.objects.create(space=member.space,user=user,slot=slot,contact=contact)

@transaction.atomic
def import_entries(member,user,file):
    try: rows=list(csv.DictReader(io.StringIO(file.read().decode('utf-8-sig'))))
    except (UnicodeDecodeError,csv.Error): raise ValidationError('Upload a UTF-8 CSV with date, description, category and amount columns.')
    if not rows or len(rows)>200: raise ValidationError('Import between 1 and 200 rows at a time.')
    parsed=[]
    for i,row in enumerate(rows,2):
        form=Money({**row,'key':'00000000-0000-0000-0000-000000000000'})
        if not form.is_valid(): raise ValidationError(f'CSV row {i}: {form.errors.as_text()}')
        data=form.cleaned_data
        data.pop('key')
        canonical='|'.join(str(data[k]) for k in ('date','description','category','amount'))
        parsed.append((data,hashlib.sha256(canonical.encode()).hexdigest()))
    count=0
    for data,fingerprint in parsed:
        _,created=Entry.objects.get_or_create(space=member.space,user=user,fingerprint=fingerprint,defaults=data)
        count+=created
    return count
