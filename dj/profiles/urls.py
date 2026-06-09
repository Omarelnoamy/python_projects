from django.urls import path
from .views import profile_view, edit_profile_view

app_name = 'profiles'

urlpatterns = [
    path('', profile_view, name='pro'),
    path('edit/', edit_profile_view, name='edit_pro'),
]
