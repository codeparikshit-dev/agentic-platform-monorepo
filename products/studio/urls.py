from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path
from . import views

urlpatterns = [path('products/',views.home,name='home'),path('products/health/',views.health),path('products/login/',auth.LoginView.as_view(template_name='login.html'),name='login'),path('products/logout/',auth.LogoutView.as_view(),name='logout'),path('products/account/password/',auth.PasswordChangeView.as_view(template_name='password.html'),name='password_change'),path('products/account/password/done/',auth.PasswordChangeDoneView.as_view(template_name='password_done.html'),name='password_change_done'),path('products/admin/',admin.site.urls),path('products/action/<str:name>/',views.action,name='action'),path('products/document/<int:pk>/',views.download,name='download'),path('products/export/',views.export,name='export'),path('products/<str:app>/',views.dashboard,name='dashboard')]
