from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from ..forms import UserProfileForm
from ..models import UserProfile


@login_required
def profile(request):
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)

    if request.method == "POST":
        form = UserProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "个人资料已更新")
            return redirect("profile")
    else:
        form = UserProfileForm(instance=profile)

    return render(request, "app/profile.html", {"form": form})


@login_required
def settings_view(request):
    return render(request, "app/settings.html")
