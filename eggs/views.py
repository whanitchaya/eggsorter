from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render

from .forms import EggForm, ModbusSettingsForm, ProfileForm
from .models import Profile
from .services import (
    get_dashboard_chart_data,
    get_egg_dashboard_context,
    get_home_dashboard_context,
    get_modbus_context,
)


@login_required
def home_dashboard_view(request):
    return render(request, "home_dashboard.html", get_home_dashboard_context())


@login_required
def egg_report_view(request):
    if request.method == "POST":
        form = EggForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "บันทึกข้อมูลไข่ไก่เรียบร้อยแล้ว")
            return redirect("egg_report")
        messages.error(request, "บันทึกไม่สำเร็จ กรุณาตรวจสอบข้อมูลอีกครั้ง")
    else:
        form = EggForm()

    context = get_egg_dashboard_context(request.GET, form)
    return render(request, "egg_report.html", context)


@login_required
def egg_dashboard_chart_data_view(request):
    return JsonResponse(get_dashboard_chart_data(timeframe=request.GET.get("timeframe")))


def about_view(request):
    return render(request, "about.html")


@login_required
def modbus_view(request):
    form = ModbusSettingsForm(request.GET or None)
    return render(request, "eggs/modbus.html", get_modbus_context(form))


@login_required
def profile_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    return render(request, "eggs/profile.html", {"profile": profile})


@login_required
def edit_profile_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "อัปเดตโปรไฟล์เรียบร้อยแล้ว")
            return redirect("profile")
    else:
        form = ProfileForm(instance=profile)

    return render(request, "eggs/edit_profile.html", {"form": form})
