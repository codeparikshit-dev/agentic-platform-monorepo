import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

class Space(models.Model):
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.name

class Member(models.Model):
    space = models.ForeignKey(Space, on_delete=models.CASCADE)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=10, choices=[('owner','Owner'),('editor','Editor'),('viewer','Viewer')], default='viewer')

class Scoped(models.Model):
    space = models.ForeignKey(Space, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: abstract = True

class Audit(Scoped):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=60)
    object_id = models.CharField(max_length=100, blank=True)

class RateBucket(models.Model):
    key = models.CharField(max_length=100, primary_key=True)
    window = models.BigIntegerField()
    count = models.PositiveIntegerField(default=0)

class Product(Scoped):
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=30)
    vendor = models.CharField(max_length=80)
    description = models.TextField(max_length=1000)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=10)
    artwork = models.PositiveSmallIntegerField(default=1)
    @property
    def artwork_file(self): return f'object-{self.artwork if 1 <= self.artwork <= 6 else 1}.svg'
    class Meta: constraints = [models.CheckConstraint(condition=Q(price__gte=0), name='product_price_positive')]

class CartLine(Scoped):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField(default=1)
    class Meta: constraints = [models.UniqueConstraint(fields=['user','product'], name='cart_unique'), models.CheckConstraint(condition=Q(quantity__gte=1)&Q(quantity__lte=20), name='cart_quantity_range')]
    @property
    def total(self): return self.product.price * self.quantity

class Order(Scoped):
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    key = models.UUIDField()
    total = models.DecimalField(max_digits=12, decimal_places=2)
    state = models.CharField(max_length=20, default='sandbox_confirmed')
    lines = models.JSONField()
    class Meta: constraints = [models.UniqueConstraint(fields=['user','key'], name='order_idempotency')]

class Task(Scoped):
    title = models.CharField(max_length=160)
    status = models.CharField(max_length=12, choices=[('todo','To do'),('doing','In progress'),('done','Complete')], default='todo')
    version = models.PositiveIntegerField(default=1)

class Message(Scoped):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.TextField(max_length=1000)

class Document(Scoped):
    title = models.CharField(max_length=100)
    contents = models.BinaryField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

class Slot(Scoped):
    service = models.CharField(max_length=80)
    starts_at = models.DateTimeField()
    class Meta: constraints = [models.UniqueConstraint(fields=['space','service','starts_at'], name='slot_unique')]

class Booking(Scoped):
    slot = models.ForeignKey(Slot, on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    contact = models.CharField(max_length=100)
    cancelled = models.BooleanField(default=False)
    class Meta: constraints = [models.UniqueConstraint(fields=['slot'], condition=Q(cancelled=False), name='one_active_booking')]

class Lead(Scoped):
    name = models.CharField(max_length=100)
    stage = models.CharField(max_length=12, choices=[('new','New'),('contacted','Contacted'),('booked','Booked')], default='new')
    notes = models.CharField(max_length=300, blank=True)

class Job(Scoped):
    title = models.CharField(max_length=100)
    company = models.CharField(max_length=100)
    location = models.CharField(max_length=80)
    kind = models.CharField(max_length=20, default='Full time')
    description = models.TextField(max_length=3000)

class Application(Scoped):
    job = models.ForeignKey(Job, on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    cover = models.TextField(max_length=3000)
    status = models.CharField(max_length=20, default='applied')
    class Meta: constraints = [models.UniqueConstraint(fields=['user','job'], name='one_application')]

class Entry(Scoped):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    date = models.DateField()
    description = models.CharField(max_length=140)
    category = models.CharField(max_length=40)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    fingerprint = models.CharField(max_length=64)
    class Meta: constraints = [models.UniqueConstraint(fields=['user','fingerprint'], name='entry_dedup'), models.CheckConstraint(condition=~Q(amount=0), name='entry_nonzero')]

class Budget(Scoped):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    category = models.CharField(max_length=40)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    class Meta: constraints = [models.UniqueConstraint(fields=['user','category'], name='budget_unique'), models.CheckConstraint(condition=Q(amount__gt=0), name='budget_positive')]
