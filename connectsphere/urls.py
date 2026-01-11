from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from chatapp.views import (
    user_management,
    system_stats,
    admin_dashboard,
    admin_login,
    admin_message_search,
    admin_conversations,
    admin_messages,
    admin_files,
    admin_calls,
)

urlpatterns = [
	# Custom admin dashboard (replaces default admin landing)
    path('admin/login/', admin_login, name='custom_admin_login'),
    path('admin/', admin_dashboard, name='custom_admin_dashboard'),
	# Keep existing custom admin tools paths under /admin/
	path('admin/users/', user_management, name='user_management'),
	path('admin/stats/', system_stats, name='system_stats'),
	path('admin/message-search/', admin_message_search, name='admin_message_search'),
	path('admin/conversations/', admin_conversations, name='admin_conversations'),
	path('admin/messages/', admin_messages, name='admin_messages'),
	path('admin/files/', admin_files, name='admin_files'),
	path('admin/calls/', admin_calls, name='admin_calls'),
	# Mount the default Django admin under /dj-admin/
	path('dj-admin/', admin.site.urls),
	path('', include('chatapp.urls')),
]

# Serve static and media files in development
if settings.DEBUG:
	urlpatterns += staticfiles_urlpatterns()
	urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


