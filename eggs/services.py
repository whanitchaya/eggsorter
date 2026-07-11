from shlex import quote

from django.core.paginator import Paginator
from django.db.models import Count, Q

from .constants import (
    BIG_EGG_MAX_SIZE,
    DASHBOARD_PAGE_SIZE,
    EGG_SIZE_REGISTER_ROWS,
    MODBUS_IMPORT_LIMIT,
    RECENT_BIG_EGG_LIMIT,
    RECENT_IMPORT_LIMIT,
)
from .forms import EggFilterForm
from .models import ChickenCoop, Egg, ImportBatch


def get_egg_dashboard_context(query_params, egg_form):
    filter_form = EggFilterForm(query_params or None)
    eggs = Egg.objects.select_related("coop").order_by("-created_at")

    if filter_form.is_valid():
        eggs = _filter_eggs(eggs, filter_form.cleaned_data)

    paginator = Paginator(eggs, DASHBOARD_PAGE_SIZE)
    egg_page = paginator.get_page(query_params.get("page"))
    big_eggs = (
        Egg.objects.select_related("coop")
        .filter(size__lte=BIG_EGG_MAX_SIZE)
        .order_by("-created_at")[:RECENT_BIG_EGG_LIMIT]
    )

    return {
        "all_eggs": egg_page,
        "page_obj": egg_page,
        "filter_form": filter_form,
        "egg_form": egg_form,
        "total_eggs": Egg.objects.count(),
        "filtered_egg_count": paginator.count,
        "big_eggs": big_eggs,
        "big_egg_count": Egg.objects.filter(size__lte=BIG_EGG_MAX_SIZE).count(),
        "coop_count": ChickenCoop.objects.count(),
        "size_summary": Egg.objects.values("size").annotate(total=Count("id")).order_by("size"),
        "recent_imports": ImportBatch.objects.all()[:RECENT_IMPORT_LIMIT],
    }


def get_modbus_context(form):
    settings = form.cleaned_data if form.is_valid() else {
        "port": "/dev/tty.usbserial-XXXX",
        "slave_id": 1,
        "start_register": 0,
        "count": 7,
        "baudrate": 9600,
        "parity": "N",
        "stopbits": "1",
        "interval": 2.0,
        "coop": None,
    }

    return {
        "form": form,
        "command": build_modbus_command(settings),
        "modbus_imports": ImportBatch.objects.filter(source_name__icontains="Modbus")[:MODBUS_IMPORT_LIMIT],
        "register_rows": EGG_SIZE_REGISTER_ROWS,
    }


def build_modbus_command(settings):
    parts = [
        "python manage.py import_eggs_from_modbus",
        f"--port {quote(str(settings['port']))}",
        f"--slave-id {settings['slave_id']}",
        f"--start-register {settings['start_register']}",
        f"--count {settings['count']}",
        f"--baudrate {settings['baudrate']}",
        f"--parity {quote(str(settings['parity']))}",
        f"--stopbits {settings['stopbits']}",
        f"--interval {settings['interval']}",
    ]
    coop = settings.get("coop")
    if coop:
        parts.append(f"--coop {quote(coop.name)}")
    separator = " " + "\\" + "\n  "
    return separator.join(parts)


def _filter_eggs(queryset, filters):
    search = filters.get("q")
    if search:
        queryset = queryset.filter(
            Q(code__icontains=search) |
            Q(coop__name__icontains=search)
        )

    size = filters.get("size")
    if size not in (None, ""):
        queryset = queryset.filter(size=size)

    coop = filters.get("coop")
    if coop:
        queryset = queryset.filter(coop=coop)

    return queryset
