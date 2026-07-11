from shlex import quote
from math import ceil
from pathlib import Path

from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.db.models.functions import TruncMinute
from django.utils import timezone

from .constants import (
    DASHBOARD_PAGE_SIZE,
    EGG_SIZE_CHOICES,
    EGG_SIZE_REGISTER_ROWS,
    MODBUS_IMPORT_LIMIT,
    RECENT_IMPORT_LIMIT,
)
from .data_flow import (
    DEFAULT_CHART_TIMEFRAME,
    DEFAULT_DATA_FLOW_LOG,
    EGG_COUNT_COLUMNS,
    build_sd_card_dashboard,
    normalize_chart_timeframe,
)
from .forms import EggFilterForm
from .models import ChickenCoop, Egg, ImportBatch


def get_egg_dashboard_context(query_params, egg_form):
    filter_form = EggFilterForm(query_params or None)
    eggs = Egg.objects.select_related("coop").order_by("-created_at")
    chart_timeframe = normalize_chart_timeframe(query_params.get("chart_timeframe"))

    if filter_form.is_valid():
        eggs = _filter_eggs(eggs, filter_form.cleaned_data)

    paginator = Paginator(eggs, DASHBOARD_PAGE_SIZE)
    egg_page = paginator.get_page(query_params.get("page"))
    size_summary = get_size_summary()
    sd_card_dashboard = get_sd_card_dashboard(chart_timeframe)
    sd_card_latest = sd_card_dashboard["latest"]

    return {
        "all_eggs": egg_page,
        "page_obj": egg_page,
        "filter_form": filter_form,
        "egg_form": egg_form,
        "total_eggs": Egg.objects.count(),
        "display_total_eggs": sd_card_latest.total_eggs if sd_card_latest else Egg.objects.count(),
        "filtered_egg_count": paginator.count,
        "coop_count": ChickenCoop.objects.count(),
        "size_summary": size_summary,
        "display_size_summary": sd_card_dashboard["sizeSummary"] or size_summary,
        "sd_card_dashboard": sd_card_dashboard,
        "chart_timeframe": chart_timeframe,
        "chart_timeframe_options": get_chart_timeframe_options(),
        "dashboard_chart_data": get_dashboard_chart_data(size_summary, sd_card_dashboard, chart_timeframe),
        "recent_imports": ImportBatch.objects.all()[:RECENT_IMPORT_LIMIT],
    }


def get_size_summary():
    labels_by_size = dict(EGG_SIZE_CHOICES)
    rows = Egg.objects.values("size").annotate(total=Count("id")).order_by("size")
    return [
        {
            "size": row["size"],
            "label": labels_by_size.get(row["size"], f"เบอร์ {row['size']}"),
            "total": row["total"],
        }
        for row in rows
    ]


def get_dashboard_chart_data(size_summary=None, sd_card_dashboard=None, timeframe=DEFAULT_CHART_TIMEFRAME):
    timeframe = normalize_chart_timeframe(timeframe)
    sd_card_dashboard = sd_card_dashboard if sd_card_dashboard is not None else get_sd_card_dashboard(timeframe)
    if sd_card_dashboard["latest"]:
        return sd_card_dashboard["chartData"]

    size_summary = size_summary if size_summary is not None else get_size_summary()
    return {
        "sizeDistribution": [
            {
                "label": f"เบอร์ {item['size']}",
                "value": item["total"],
            }
            for item in size_summary
        ],
        "timeline": get_egg_timeline(),
    }


def get_egg_timeline():
    rows = (
        Egg.objects.annotate(period=TruncMinute("created_at"))
        .values("period")
        .annotate(total=Count("id"))
        .order_by("-period")[:12]
    )
    timeline = []
    for row in reversed(list(rows)):
        period = row["period"]
        timeline.append({
            "label": timezone.localtime(period).strftime("%H:%M") if period else "-",
            "value": row["total"],
        })
    return timeline


def get_sd_card_dashboard(timeframe=DEFAULT_CHART_TIMEFRAME):
    log_path = getattr(settings, "DATA_FLOW_LOG_PATH", settings.BASE_DIR / DEFAULT_DATA_FLOW_LOG)
    return build_sd_card_dashboard(Path(log_path), timeframe=timeframe)


def get_home_dashboard_context():
    sd_card_dashboard = get_sd_card_dashboard()
    latest = sd_card_dashboard["latest"]
    return {
        "latest_record": latest,
        "home_rows": build_home_dashboard_rows(latest),
        "home_totals": build_home_dashboard_totals(latest),
    }


def build_home_dashboard_rows(record):
    if not record:
        return [
            {
                "size": label,
                "count": 0,
                "tray_count": "0",
                "average_weight": "0",
                "total_weight": "0",
                "percent": "0",
            }
            for _, label in EGG_COUNT_COLUMNS
        ]

    total_eggs = record.total_eggs or 0
    rows = []
    for count_item, weight_item in zip(record.counts, record.weights):
        count = count_item["value"]
        average_weight = float(weight_item["value"])
        total_weight = count * average_weight / 1000
        percent = (count / total_eggs * 100) if total_eggs else 0
        rows.append({
            "size": count_item["label"],
            "count": count,
            "tray_count": _format_tray_count(count),
            "average_weight": _format_dashboard_number(average_weight),
            "total_weight": _format_dashboard_number(total_weight),
            "percent": _format_dashboard_number(percent),
        })
    return rows


def build_home_dashboard_totals(record):
    if not record:
        return {
            "total_eggs": 0,
            "total_trays": "0",
            "total_kg": "0",
        }

    return {
        "total_eggs": record.total_eggs,
        "total_trays": _format_tray_count(record.total_eggs),
        "total_kg": _format_dashboard_number(float(record.total_kg)),
    }


def _format_tray_count(egg_count):
    return str(ceil(egg_count / 30)) if egg_count else "0"


def _format_dashboard_number(value):
    if value == int(value):
        return str(int(value))
    return f"{value:.1f}"


def get_chart_timeframe_options():
    return [
        {"value": "week", "label": "สัปดาห์", "unit": "วัน"},
        {"value": "month", "label": "เดือน", "unit": "วัน"},
        {"value": "year", "label": "ปี", "unit": "เดือน"},
    ]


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
