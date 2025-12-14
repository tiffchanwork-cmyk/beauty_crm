from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from core.views import (
    booking_view, 
    booking_confirm_view, 
    customer_list_view, 
    customer_detail_view,
    pos_view,
    dashboard_view # 新增這個
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', booking_view, name='booking'),
    path('confirm/', booking_confirm_view, name='booking_confirm'),
    path('customers/', customer_list_view, name='customer_list'),
    path('customers/<int:customer_id>/', customer_detail_view, name='customer_detail'),
    path('pos/', pos_view, name='pos'),
    
    # 新增儀表板路徑
    path('dashboard/', dashboard_view, name='dashboard'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)