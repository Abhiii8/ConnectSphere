from django.urls import path
from .views import (
	login_page, home, signup, logout_view, 
	chat_room, create_group, join_group, profile, get_online_users, dm, add_user_to_room,
	clear_chat, leave_room, delete_room, hide_message, api_room_messages,
	upload_file, upload_multiple_files, file_list, file_detail, download_file, 
	delete_file, room_files, add_file_comment, upload_file_to_chat,
	initiate_call, answer_call, decline_call, end_call, call_room, call_history, test_call_endpoint,
	register, change_password
)
from .api_views import (
	api_login, api_rooms, api_room_messages, api_user_profile, 
	api_call_history, api_online_users, api_system_stats
)

urlpatterns = [
	path('', login_page, name='login'),
	path('home/', home, name='home'),
	path('signup/', signup, name='signup'),
	path('logout/', logout_view, name='logout'),
	path('chat/<str:room_name>/', chat_room, name='chat_room'),
	path('chat/<str:room_name>/add-user/', add_user_to_room, name='add_user_to_room'),
	path('chat/<str:room_name>/clear/', clear_chat, name='clear_chat'),
	path('chat/<str:room_name>/leave/', leave_room, name='leave_room'),
	path('chat/<str:room_name>/delete/', delete_room, name='delete_room'),
	path('api/rooms/<str:room_name>/messages/', api_room_messages, name='api_room_messages'),
	path('api/messages/<int:message_id>/hide/', hide_message, name='hide_message'),
	# New conversation routes
	path('create-group/', create_group, name='create_group'),
	path('join-group/', join_group, name='join_group'),
	path('profile/', profile, name='profile'),
	path('api/online-users/<str:room_name>/', get_online_users, name='online_users'),
	path('dm/<str:username>/', dm, name='dm'),
	# File sharing URLs
	path('files/', file_list, name='file_list'),
	path('files/upload/', upload_file, name='upload_file'),
	path('files/upload-multiple/', upload_multiple_files, name='upload_multiple_files'),
	path('files/<int:file_id>/', file_detail, name='file_detail'),
	path('files/<int:file_id>/download/', download_file, name='download_file'),
	path('files/<int:file_id>/delete/', delete_file, name='delete_file'),
	path('files/<int:file_id>/comment/', add_file_comment, name='add_file_comment'),
	# Room-specific file sharing
	path('chat/<str:room_name>/files/', room_files, name='room_files'),
	path('chat/<str:room_name>/upload/', upload_file, name='upload_file_to_room'),
	path('chat/<str:room_name>/upload-multiple/', upload_multiple_files, name='upload_multiple_files_to_room'),
	path('chat/<str:room_name>/upload-file/', upload_file_to_chat, name='upload_file_to_chat'),
	# Call URLs
	path('calls/initiate/', initiate_call, name='initiate_call'),
	path('calls/test/', test_call_endpoint, name='test_call'),
	path('calls/<str:call_id>/answer/', answer_call, name='answer_call'),
	path('calls/<str:call_id>/decline/', decline_call, name='decline_call'),
	path('calls/<str:call_id>/end/', end_call, name='end_call'),
	path('calls/<str:call_id>/room/', call_room, name='call_room'),
	path('calls/history/', call_history, name='call_history'),
	# User Management URLs
	path('register/', register, name='register'),
	path('profile/change-password/', change_password, name='change_password'),
	# API URLs
	path('api/login/', api_login, name='api_login'),
	path('api/rooms/', api_rooms, name='api_rooms'),
	path('api/rooms/<int:room_id>/messages/', api_room_messages, name='api_room_messages'),
	path('api/users/<int:user_id>/profile/', api_user_profile, name='api_user_profile'),
	path('api/users/<int:user_id>/calls/', api_call_history, name='api_call_history'),
	path('api/online-users/', api_online_users, name='api_online_users'),
	path('api/stats/', api_system_stats, name='api_system_stats'),
]


