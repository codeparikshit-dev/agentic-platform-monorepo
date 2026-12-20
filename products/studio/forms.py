from django import forms

class AddCart(forms.Form):
    product = forms.IntegerField(min_value=1)
    quantity = forms.IntegerField(min_value=1,max_value=20)
class Checkout(forms.Form):
    key = forms.UUIDField()
class TaskForm(forms.Form):
    title = forms.CharField(max_length=160)
class MoveTask(forms.Form):
    task = forms.IntegerField(min_value=1)
    version = forms.IntegerField(min_value=1)
    status = forms.ChoiceField(choices=[('todo','To do'),('doing','In progress'),('done','Complete')])
class Chat(forms.Form):
    body = forms.CharField(max_length=1000)
class Upload(forms.Form):
    file = forms.FileField()
    def clean_file(self):
        file = self.cleaned_data['file']
        if file.size > 512*1024: raise forms.ValidationError('Maximum size is 512 KB.')
        try: file.read().decode('utf-8')
        except UnicodeDecodeError: raise forms.ValidationError('Only UTF-8 text documents are supported.')
        file.seek(0)
        return file
class Reserve(forms.Form):
    slot = forms.IntegerField(min_value=1)
    contact = forms.CharField(max_length=100)
class Cancel(forms.Form):
    booking = forms.IntegerField(min_value=1)
class LeadForm(forms.Form):
    name = forms.CharField(max_length=100)
    notes = forms.CharField(max_length=300,required=False)
class LeadStage(forms.Form):
    lead = forms.IntegerField(min_value=1)
    stage = forms.ChoiceField(choices=[('new','New'),('contacted','Contacted'),('booked','Booked')])
class Apply(forms.Form):
    job = forms.IntegerField(min_value=1)
    cover = forms.CharField(max_length=3000)
class ApplicationStage(forms.Form):
    application = forms.IntegerField(min_value=1)
    status = forms.ChoiceField(choices=[('applied','Applied'),('interview','Interview'),('offer','Offer'),('closed','Closed')])
class Money(forms.Form):
    date = forms.DateField()
    description = forms.CharField(max_length=140)
    category = forms.CharField(max_length=40)
    amount = forms.DecimalField(max_digits=12,decimal_places=2,min_value=-99999999,max_value=99999999)
    key = forms.UUIDField()
    def clean_amount(self):
        value = self.cleaned_data['amount']
        if not value: raise forms.ValidationError('Amount must not be zero.')
        return value
class BudgetForm(forms.Form):
    category = forms.CharField(max_length=40)
    amount = forms.DecimalField(max_digits=12,decimal_places=2,min_value=.01,max_value=99999999)
class ImportCSV(forms.Form):
    file = forms.FileField()
    def clean_file(self):
        file = self.cleaned_data['file']
        if file.size > 128*1024: raise forms.ValidationError('Maximum CSV size is 128 KB.')
        return file
