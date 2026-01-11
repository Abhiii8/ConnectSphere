from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r'ws/chat/(?P<room_name>[-\w]+)/$', consumers.MessagingConsumer.as_asgi()),
    re_path(r'ws/calls/$', consumers.CallConsumer.as_asgi()),
    re_path(r'ws/home/$', consumers.HomeConsumer.as_asgi()),
]
