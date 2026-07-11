from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path, include

urlpatterns = [
    # 🛠️ แก้จาก admin.site.split เป็น admin.site.urls
    path('admin/', admin.site.urls), 
    
    # เส้นทางเชื่อมไปแอป eggs
    path('', include('eggs.urls')), 
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
