from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "TravelDash · управление турагентством"
admin.site.site_title = "TravelDash"
admin.site.index_title = "Каталог, пользователи и заявки"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("agency.urls")),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
