import hashlib
import time
from django.db import transaction
from django.http import HttpResponse
from .models import RateBucket

class Guard:
    def __init__(self, get_response): self.get_response = get_response
    def __call__(self, request):
        if request.method == 'POST':
            # The trusted proxy overwrites X-Real-IP; it must not append client input.
            identity = str(request.user.pk) if request.user.is_authenticated else request.META.get('HTTP_X_REAL_IP', request.META.get('REMOTE_ADDR','unknown'))
            key = hashlib.sha256((identity + ':' + request.path).encode()).hexdigest()
            limit = 10 if request.path.endswith(('/login/','/account/password/')) else 60
            with transaction.atomic():
                RateBucket.objects.get_or_create(key=key, defaults={'window': int(time.time())//60})
                bucket = RateBucket.objects.select_for_update().get(pk=key)
                window = int(time.time())//60
                bucket.count = bucket.count + 1 if bucket.window == window else 1
                bucket.window = window
                bucket.save()
                denied = bucket.count > limit
            if denied:
                response = HttpResponse('Too many requests. Please wait one minute.', status=429)
                response['Retry-After'] = '60'
                return response
        response = self.get_response(request)
        response['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; media-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'"
        response['Referrer-Policy'] = 'same-origin'
        response['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        if not request.path.startswith('/products/static/'):
            response['Cache-Control'] = 'private, no-store'
        return response
