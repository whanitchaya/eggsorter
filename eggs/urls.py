from django.urls import path
from django.contrib.auth import views as auth_views  # 🆕 อิมพอร์ตระบบ Auth ของ Django เข้ามา
from eggs import views

urlpatterns = [
    # 🆕 1. เปลี่ยนหน้าแรก (ค่าว่าง) ให้เป็นหน้าล็อกอินแทน
    path('', auth_views.LoginView.as_view(
        template_name='registration/login.html',
        redirect_authenticated_user=True,
    ), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    
    # 2. ย้ายหน้าโปรไฟล์ไปไว้ที่ลิงก์ /profile/ แทน
    path('profile/', views.profile_view, name='profile'),
    
    # เส้นทางเดิมอื่น ๆ 
    path('profile/edit/', views.edit_profile_view, name='edit_profile'),
    path('about/', views.about_view, name='about'),
    path('home/', views.home_dashboard_view, name='home_dashboard'),
    path('eggs/', views.egg_report_view, name='egg_report'),
    path('eggs/chart-data/', views.egg_dashboard_chart_data_view, name='egg_dashboard_chart_data'),
    path('modbus/', views.modbus_view, name='modbus'),
]
