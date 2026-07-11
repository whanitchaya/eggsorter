from django import template
from django.urls import reverse
from django.utils.safestring import mark_safe

register = template.Library()


def _svg(content):
    return mark_safe(f'<svg class="dashboard-sidebar-icon-svg" viewBox="0 0 24 24" fill="none" aria-hidden="true">{content}</svg>')


NAV_ITEMS = [
    {
        "label": "หน้าแรก",
        "route": "home_dashboard",
        "active_routes": ["home_dashboard"],
        "aria_label": "ไปที่หน้าแรก",
        "icon": _svg(
            '<path d="M4 11.5L12 5L20 11.5V20H15V14H9V20H4V11.5Z" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>'
        ),
    },
    {
        "label": "ข้อมูลการคัดแยก",
        "route": "egg_report",
        "active_routes": ["egg_report"],
        "aria_label": "เปิดข้อมูลการคัดแยก",
        "icon": _svg(
            '<path d="M5 19V5M10 19V9M15 19V7M20 19V12" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'
        ),
    },
    {
        "label": "การเชื่อมต่อ",
        "route": "modbus",
        "active_routes": ["modbus"],
        "aria_label": "เปิดการเชื่อมต่อ",
        "icon": _svg(
            '<path d="M7 8H17M7 12H17M9 4H15M9 20H15M6 4H18V20H6V4Z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        ),
    },
]

UTILITY_ITEMS = [
    {
        "label": "โปรไฟล์",
        "route": "profile",
        "active_routes": ["profile", "edit_profile"],
        "aria_label": "เปิดโปรไฟล์",
        "icon": _svg(
            '<path d="M12 12A4 4 0 1 0 12 4A4 4 0 0 0 12 12ZM4 20C5.5 16.8 8.2 15 12 15C15.8 15 18.5 16.8 20 20" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        ),
    },
]


def _resolved_route_name(request):
    match = getattr(request, "resolver_match", None)
    return getattr(match, "url_name", None)


@register.inclusion_tag("includes/dashboard_sidebar.html", takes_context=True)
def dashboard_sidebar(context, page_title="", page_description=""):
    request = context.get("request")
    current_route = _resolved_route_name(request)

    def _build_items(source):
        items = []
        for item in source:
            nav_item = dict(item)
            nav_item["url"] = reverse(nav_item["route"])
            nav_item["is_active"] = current_route in nav_item["active_routes"]
            items.append(nav_item)
        return items

    return {
        "page_title": page_title,
        "page_description": page_description,
        "nav_items": _build_items(NAV_ITEMS),
        "utility_items": _build_items(UTILITY_ITEMS),
        "logout_url": reverse("logout"),
    }
