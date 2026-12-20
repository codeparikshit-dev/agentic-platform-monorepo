from django.contrib import admin
from .models import Space,Member,Product,Job,Slot,Audit

for model in (Space,Member,Product,Job,Slot): admin.site.register(model)
@admin.register(Audit)
class AuditAdmin(admin.ModelAdmin):
    list_display=('created_at','space','actor','action','object_id')
    def has_add_permission(self,request): return False
    def has_change_permission(self,request,obj=None): return False
    def has_delete_permission(self,request,obj=None): return False
