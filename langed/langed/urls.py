"""
URL configuration for langed project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static

from server.media import serve_media
from server.pages import spa_page


urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('mcp_server.urls')),
    path('api/', include('server.urls')),
    # Классы authenticate/callback задаются в settings (OIDC_AUTHENTICATE_CLASS, OIDC_CALLBACK_CLASS)
    path('oidc/', include('mozilla_django_oidc.urls')),
    # Загруженные файлы: из MEDIA_ROOT или через nginx из S3 (server/media.py)
    path('media/<path:path>', serve_media, name='media'),
]

# Catch-all для Vue Router — добавляется последним. Заголовок, описание и Open Graph страницы,
# 404 для несуществующих объектов и адресов — в server/pages.py
urlpatterns += [
    re_path(r'^(?!(?:admin|api|static|media|oidc|mcp)/).*$', spa_page, name='vue_app'),
]

# Для dev-режима: отдача статики Django
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

