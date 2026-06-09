from django.contrib import admin
from .models import Profile
@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'date_of_birth', 'gender') 
    search_fields = ('user__username', 'user__email')
    list_filter = ('gender',)  