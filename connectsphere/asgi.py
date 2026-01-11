import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
import django
from django.conf import settings
from django.contrib.staticfiles.handlers import ASGIStaticFilesHandler

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'connectsphere.settings')
# Ensure Django apps are loaded before importing routing/consumers
django.setup()
import chatapp.routing

base_application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": AuthMiddlewareStack(
        URLRouter(
            chatapp.routing.websocket_urlpatterns
        )
    ),
})

# Serve static files in development (Daphne does not do this automatically)
application = ASGIStaticFilesHandler(base_application) if settings.DEBUG else base_application
