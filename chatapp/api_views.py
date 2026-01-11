"""
REST API endpoints for ConnectSphere
"""
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q
import json
from .models import ChatRoom, Message, ChatMessage, Call, UserProfile


@csrf_exempt
@require_http_methods(["POST"])
def api_login(request):
    """API endpoint for user login"""
    try:
        data = json.loads(request.body)
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return JsonResponse({'error': 'Username and password required'}, status=400)
        
        user = User.objects.get(username=username)
        if user.check_password(password):
            return JsonResponse({
                'success': True,
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name
                }
            })
        else:
            return JsonResponse({'error': 'Invalid credentials'}, status=401)
    except User.DoesNotExist:
        return JsonResponse({'error': 'User not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_http_methods(["GET"])
def api_rooms(request):
    """API endpoint to get all chat rooms"""
    try:
        rooms = ChatRoom.objects.all().values('id', 'name', 'description', 'created_at')
        return JsonResponse({'rooms': list(rooms)})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_http_methods(["GET"])
def api_room_messages(request, room_id):
    """API endpoint to get messages for a specific room"""
    try:
        room = ChatRoom.objects.get(id=room_id)
        messages = Message.objects.filter(room=room).values(
            'id', 'content', 'sender__username', 'created_at', 'message_type'
        ).order_by('created_at')
        return JsonResponse({'messages': list(messages)})
    except ChatRoom.DoesNotExist:
        return JsonResponse({'error': 'Room not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_http_methods(["GET"])
def api_user_profile(request, user_id):
    """API endpoint to get user profile"""
    try:
        user = User.objects.get(id=user_id)
        profile = user.profile
        return JsonResponse({
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'avatar': profile.avatar.url if profile.avatar else None,
                'bio': profile.bio,
                'is_online': profile.is_online,
                'last_seen': profile.last_seen.isoformat()
            }
        })
    except User.DoesNotExist:
        return JsonResponse({'error': 'User not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_http_methods(["GET"])
def api_call_history(request, user_id):
    """API endpoint to get call history for a user"""
    try:
        user = User.objects.get(id=user_id)
        calls = Call.objects.filter(
            Q(caller=user) | Q(receiver=user)
        ).values(
            'id', 'call_id', 'caller__username', 'receiver__username', 
            'call_type', 'status', 'started_at', 'ended_at'
        ).order_by('-started_at')
        return JsonResponse({'calls': list(calls)})
    except User.DoesNotExist:
        return JsonResponse({'error': 'User not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_http_methods(["GET"])
def api_online_users(request):
    """API endpoint to get online users"""
    try:
        online_users = UserProfile.objects.filter(is_online=True).values(
            'user__id', 'user__username', 'user__first_name', 'user__last_name',
            'avatar', 'last_seen'
        )
        return JsonResponse({'online_users': list(online_users)})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_http_methods(["GET"])
def api_system_stats(request):
    """API endpoint to get system statistics"""
    try:
        stats = {
            'total_users': User.objects.count(),
            'online_users': UserProfile.objects.filter(is_online=True).count(),
            'total_rooms': ChatRoom.objects.count(),
            'total_messages': Message.objects.count() + ChatMessage.objects.count(),
            'total_calls': Call.objects.count()
        }
        return JsonResponse({'stats': stats})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
