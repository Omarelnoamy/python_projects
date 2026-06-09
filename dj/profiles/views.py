from django.shortcuts import render
from .models import Profile
from django.contrib.auth.decorators import login_required
from .forms import ProfileForm

# Create your views here.


@login_required
def profile_view(request):
    profile = Profile.objects.get(user=request.user)
    context = {
        'user': request.user, 
        'profile':  profile,
        'page_title': 'Profiles'
        }
    return render(request, 'profile/profile.html', context)

def edit_profile_view(request):
    profile = Profile.objects.get(user=request.user)
    form = ProfileForm(instance=profile)
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
        else:
            print(form.errors)
    else:
        form = ProfileForm(instance=profile)
    context = {
        'user': request.user, 
        'profile':  profile,
        'page_title': 'Edit Profile', 
        "form": form
        }
    return render(request, 'profile/edit.html', context)