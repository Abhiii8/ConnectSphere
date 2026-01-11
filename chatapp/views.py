from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import check_password
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import JsonResponse, HttpResponse, Http404, FileResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import os
import mimetypes
from .models import ChatRoom, Message, UserProfile, RoomMembership, MessageHide, Conversation, Participant, ChatMessage, FileShare, FileShareAccess, FileShareComment, Call, CallParticipant, CallLog, MessageRead
from .forms import FileUploadForm, MultipleFileUploadForm, FileShareCommentForm, FileSearchForm, UserRegistrationForm, UserProfileForm, UserSettingsForm, PasswordChangeForm
import json
from django.core.paginator import Paginator
from django.views.decorators.http import require_POST
from django.db.models import Q, Count
from zoneinfo import ZoneInfo
IST_TZ = ZoneInfo('Asia/Kolkata')
from django.utils.text import slugify


@user_passes_test(lambda u: u.is_active and u.is_staff)
def admin_dashboard(request):
    """Custom admin landing dashboard with quick links and stats."""
    # If somehow reached without proper access, route to custom admin login
    if not request.user.is_authenticated or not request.user.is_staff:
        return redirect(f"/admin/login/?next=/admin/")
    # Basic stats
    user_count = User.objects.count()
    convo_count = Conversation.objects.count()
    message_count = ChatMessage.objects.count()
    file_count = FileShare.objects.count()
    call_count = Call.objects.count()

    context = {
        'user_count': user_count,
        'convo_count': convo_count,
        'message_count': message_count,
        'file_count': file_count,
        'call_count': call_count,
    }
    return render(request, 'chatapp/admin_dashboard.html', context)

def admin_login(request):
    """Custom admin login - only staff can enter."""
    next_url = request.GET.get('next') or request.POST.get('next') or '/admin/'
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        user = authenticate(request, username=username, password=password)
        if user is not None:
            if user.is_active and user.is_staff:
                login(request, user)
                return redirect(next_url)
            messages.error(request, 'You do not have admin access (staff required).')
        else:
            messages.error(request, 'Invalid username or password.')
    # If already logged in staff, go straight to admin
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('/admin/')
    return render(request, 'chatapp/admin_login.html', { 'next': next_url })

@user_passes_test(lambda u: u.is_active and u.is_staff)
def admin_message_search(request):
    """Global message search embedded in custom admin, no default admin required."""
    # Collect filters
    query = request.GET.get('q', '').strip()
    message_type = request.GET.get('type', '').strip()
    sender = request.GET.get('sender', '').strip()
    date_from = request.GET.get('date_from', '').strip()
    date_to = request.GET.get('date_to', '').strip()

    # Base querysets
    legacy_qs = Message.objects.select_related('sender', 'room').all()
    new_qs = ChatMessage.objects.select_related('sender', 'conversation').all()

    # Apply filters
    if query:
        legacy_qs = legacy_qs.filter(content__icontains=query)
        new_qs = new_qs.filter(content__icontains=query)
    if message_type:
        legacy_qs = legacy_qs.filter(message_type=message_type)
        new_qs = new_qs.filter(message_type=message_type)
    if sender:
        legacy_qs = legacy_qs.filter(sender__username__icontains=sender)
        new_qs = new_qs.filter(sender__username__icontains=sender)
    if date_from:
        legacy_qs = legacy_qs.filter(created_at__date__gte=date_from)
        new_qs = new_qs.filter(created_at__date__gte=date_from)
    if date_to:
        legacy_qs = legacy_qs.filter(created_at__date__lte=date_to)
        new_qs = new_qs.filter(created_at__date__lte=date_to)

    # Normalize and combine
    all_msgs = []
    for m in legacy_qs:
        all_msgs.append({
            'sender': m.sender.username if m.sender_id else '—',
            'message_type': getattr(m, 'message_type', 'text'),
            'created_at': m.created_at,
            'room': m.room.name if getattr(m, 'room', None) else 'Legacy Room',
            'text': m.content or ''
        })
    for m in new_qs:
        room_name = m.conversation.title or m.conversation.slug if m.conversation_id else 'Conversation'
        all_msgs.append({
            'sender': m.sender.username if m.sender_id else '—',
            'message_type': getattr(m, 'message_type', 'text'),
            'created_at': m.created_at,
            'room': room_name,
            'text': m.content or ''
        })

    all_msgs.sort(key=lambda x: x['created_at'], reverse=True)

    paginator = Paginator(all_msgs, 25)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'chatapp/admin_message_search.html', {
        'page_obj': page_obj,
        'total': len(all_msgs),
        'q': query,
        'message_type': message_type,
        'sender': sender,
        'date_from': date_from,
        'date_to': date_to,
    })

@user_passes_test(lambda u: u.is_active and u.is_staff)
def admin_conversations(request):
    convos = Conversation.objects.select_related().order_by('-id')[:100]
    return render(request, 'chatapp/admin_conversations.html', { 'conversations': convos })

@user_passes_test(lambda u: u.is_active and u.is_staff)
def admin_messages(request):
    msgs = ChatMessage.objects.select_related('sender','conversation').order_by('-created_at')[:200]
    return render(request, 'chatapp/admin_messages.html', { 'messages': msgs })

@user_passes_test(lambda u: u.is_active and u.is_staff)
def admin_files(request):
    files = FileShare.objects.select_related('uploaded_by').order_by('-created_at')[:200]
    return render(request, 'chatapp/admin_files.html', { 'files': files })

@user_passes_test(lambda u: u.is_active and u.is_staff)
def admin_calls(request):
    calls = Call.objects.select_related('conversation').order_by('-started_at')[:200]
    return render(request, 'chatapp/admin_calls.html', { 'calls': calls })

def login_page(request):
	if request.method == 'POST':
		email_or_username = request.POST.get('email', '').strip()
		password = request.POST.get('password', '')

		username_to_auth = email_or_username
		# If an email was provided, try to resolve it to a username (normalize case)
		if '@' in email_or_username:
			email_value = email_or_username.lower()
			try:
				# Use filter().first() instead of get() to handle duplicates
				user_obj = User.objects.filter(email=email_value).first()
				if user_obj:
					username_to_auth = user_obj.username
				else:
					# Fall back to trying the value directly as username
					pass
			except Exception:
				# Fall back to trying the value directly as username
				pass
		else:
			# Try case-insensitive username resolution to support mixed-case input
			try:
				user_obj = User.objects.filter(username__iexact=email_or_username).first()
				if user_obj:
					username_to_auth = user_obj.username
				else:
					username_to_auth = email_or_username
			except Exception:
				username_to_auth = email_or_username

		user = authenticate(request, username=username_to_auth, password=password)
		if user is not None:
			login(request, user)
			return redirect('home')
		messages.error(request, 'Invalid credentials. Please try again.')

	return render(request, 'chatapp/login.html')


@login_required
def home(request):
	# Use new conversation model where possible
	convos = Conversation.objects.filter(participants__user=request.user).annotate(last_msg_id=Count('messages'))
	rooms_with_messages = []
	for c in convos.order_by('-updated_at'):
		last = c.messages.order_by('-id').first()
		# Unread count: messages not sent by user and without a read by this user
		unread = c.messages.exclude(sender=request.user).exclude(reads__user=request.user).count()
		class R: pass
		r = R()
		r.slug = c.slug
		if c.type == 'dm':
			other = Participant.objects.filter(conversation=c).exclude(user=request.user).select_related('user').first()
			r.display = (other.user.username if other else c.slug)
			# avatar
			if other and hasattr(other.user, 'profile') and other.user.profile.avatar:
				r.avatar_url = other.user.profile.avatar.url
			else:
				r.avatar_url = ''
		else:
			r.display = c.title or c.slug
		rooms_with_messages.append({
			'room': r,
			'last_message': type('LM', (), {'content': last.content if last else '', 'time_formatted': timezone.localtime(last.created_at, IST_TZ).strftime('%I:%M %p') if last else ''}) if last else None,
			'unread_count': unread,
		})
	profile, _ = UserProfile.objects.get_or_create(user=request.user)
	context = {'rooms': rooms_with_messages, 'profile': profile}
	return render(request, 'chatapp/home.html', context)


def signup(request):
	if request.method == 'POST':
		first_name = request.POST.get('firstName', '').strip()
		last_name = request.POST.get('lastName', '').strip()
		email = request.POST.get('email', '').strip().lower()
		password = request.POST.get('password', '')
		confirm = request.POST.get('confirm', '')
		terms = request.POST.get('terms')

		if not terms:
			messages.error(request, 'You must accept the Terms and Privacy Policy.')
			return render(request, 'chatapp/login.html')

		if password != confirm:
			messages.error(request, 'Passwords do not match.')
			return render(request, 'chatapp/login.html')

		if not email:
			messages.error(request, 'Email is required.')
			return render(request, 'chatapp/login.html')

		if User.objects.filter(email=email).exists():
			messages.error(request, 'An account with this email already exists.')
			return render(request, 'chatapp/login.html')

		base_username = email.split('@')[0] if '@' in email else email
		candidate = base_username or 'user'
		counter = 0
		while User.objects.filter(username=candidate).exists():
			counter += 1
			candidate = f"{base_username}{counter}"

		user = User.objects.create_user(
			username=candidate,
			email=email,
			password=password,
			first_name=first_name,
			last_name=last_name,
		)

		messages.success(request, 'Account created successfully! Please log in with your credentials.')
		return redirect('login')

	# Non-POST should show the same combined page
	return render(request, 'chatapp/login.html')


def logout_view(request):
	logout(request)
	return redirect('login')


@login_required
def chat_room(request, room_name):
	# Try new conversation by slug first; fallback to legacy ChatRoom name
	convo = Conversation.objects.filter(slug=room_name).first()
	if convo:
		# Ensure participant
		Participant.objects.get_or_create(conversation=convo, user=request.user)
		
		# Mark all messages as read when user enters the chat room
		unread_messages = convo.messages.exclude(sender=request.user).exclude(reads__user=request.user)
		for message in unread_messages:
			MessageRead.objects.get_or_create(message=message, user=request.user)
		# Compute room title: for DM show the other user's username
		if convo.type == 'dm':
			others = Participant.objects.filter(conversation=convo).exclude(user=request.user).select_related('user')
			room_title = (others.first().user.username if others.exists() else convo.slug)
			room_avatar = ''
			if others.exists() and hasattr(others.first().user, 'profile') and others.first().user.profile.avatar:
				room_avatar = others.first().user.profile.avatar.url
		else:
			room_title = convo.title or convo.slug
			room_avatar = ''
		# Messages
		msgs = ChatMessage.objects.filter(conversation=convo, deleted_for_all=False).select_related('file_attachment')
		# Map to legacy-like objects for template compatibility
		class M: pass
		messages_list = []
		for m in msgs:
			mm = M()
			mm.id = m.id
			mm.sender = m.sender
			mm.sender_id = m.sender_id
			mm.content = m.content
			mm.time_formatted = timezone.localtime(m.created_at, IST_TZ).strftime('%I:%M %p')
			mm.message_type = m.message_type
			mm.file_attachment = m.file_attachment
			mm.is_file_message = m.is_file_message
			mm.has_file = m.has_file
			messages_list.append(mm)
		# Sidebar rooms (conversations participant of)
		user_rooms = []
		for c in Conversation.objects.filter(participants__user=request.user).order_by('-updated_at'):
			class R: pass
			r = R()
			r.id = c.id
			r.slug = c.slug
			if c.type == 'dm':
				other = Participant.objects.filter(conversation=c).exclude(user=request.user).select_related('user').first()
				r.display = (other.user.username if other else c.slug)
				if other and hasattr(other.user, 'profile') and other.user.profile.avatar:
					r.avatar_url = other.user.profile.avatar.url
				else:
					r.avatar_url = ''
			else:
				r.display = c.title or c.slug
			lm = c.messages.order_by('-id').first()
			class LM: pass
			last = None
			if lm:
				last = LM(); last.content = lm.content; last.time_formatted = timezone.localtime(lm.created_at, IST_TZ).strftime('%I:%M %p')
			r.messages = type('obj', (), {'last': last})
			user_rooms.append(r)
		# Admin check
		is_admin = Participant.objects.filter(conversation=convo, user=request.user, is_admin=True).exists()
		is_owner = (convo.created_by_id == request.user.id if convo.created_by_id else False)
		context = {
			'room': type('obj', (), {'name': convo.slug, 'member_count': convo.participants.count(), 'is_private': convo.type=='dm'}),
			'room_title': room_title,
			'room_avatar': room_avatar,
			'messages': messages_list,
			'user_rooms': user_rooms,
			'is_admin': is_admin,
			'is_owner': is_owner,
			'is_group': (convo.type == 'group'),
			'conversation': convo,
		}
		return render(request, 'chatapp/chat_room.html', context)
	# Legacy path
	return legacy_chat_room(request, room_name)

@login_required
def legacy_chat_room(request, room_name):
	room = get_object_or_404(ChatRoom, name=room_name)
	if not room.members.filter(id=request.user.id).exists():
		messages.error(request, 'You are not a member of this room.')
		return redirect('home')
	qs = Message.objects.filter(room=room)
	qs = qs.exclude(id__in=MessageHide.objects.filter(user=request.user).values('message_id'))
	messages_list = qs.order_by('created_at')
	user_rooms = ChatRoom.objects.filter(members=request.user).order_by('-updated_at')
	is_admin = RoomMembership.objects.filter(user=request.user, room=room, is_admin=True).exists()
	
	# Add file attachment properties to legacy messages
	class M: pass
	legacy_messages = []
	for m in messages_list:
		mm = M()
		mm.id = m.id
		mm.sender = m.sender
		mm.sender_id = m.sender_id
		mm.content = m.content
		mm.time_formatted = m.time_formatted
		mm.message_type = m.message_type
		mm.file_attachment = getattr(m, 'file_attachment', None)
		mm.is_file_message = m.message_type in ['file', 'image', 'video', 'audio']
		mm.has_file = mm.file_attachment is not None
		legacy_messages.append(mm)
	
	context = {'room': room,'messages': legacy_messages,'user_rooms': user_rooms,'is_admin': is_admin}
	return render(request, 'chatapp/chat_room.html', context)

@login_required
@require_POST
def hide_message(request, message_id):
	msg = get_object_or_404(Message, id=message_id)
	MessageHide.objects.get_or_create(message=msg, user=request.user)
	return JsonResponse({'ok': True})

@login_required
def api_room_messages(request, room_name):
	room = get_object_or_404(ChatRoom, name=room_name)
	if not room.members.filter(id=request.user.id).exists():
		return JsonResponse({'error': 'forbidden'}, status=403)
	before = request.GET.get('before')
	limit = int(request.GET.get('limit', '20'))
	qs = Message.objects.filter(room=room)
	qs = qs.exclude(id__in=MessageHide.objects.filter(user=request.user).values('message_id'))
	if before:
		qs = qs.filter(id__lt=before)
	msgs = list(qs.order_by('-id')[:limit])
	payload = [
		{
			'id': m.id,
			'content': m.content,
			'sender': m.sender.username,
			'sender_id': m.sender_id,
			'timestamp': m.time_formatted,
			'is_read': m.is_read,
		} for m in msgs
	]
	return JsonResponse({'messages': payload})

@login_required
def add_user_to_room(request, room_name):
	if request.method != 'POST':
		return redirect('chat_room', room_name=room_name)
	# Prefer Conversation
	convo = Conversation.objects.filter(slug=room_name).first()
	if convo:
		# Only owner (creator) can add members
		if convo.created_by_id != request.user.id:
			messages.error(request, 'Only the room owner can add members.')
			return redirect('chat_room', room_name=convo.slug)
		# Cap 30
		if convo.participants.count() >= 30:
			messages.error(request, 'Cannot add more members. Limit is 30.')
			return redirect('chat_room', room_name=convo.slug)
		username = (request.POST.get('username') or '').strip()
		user_to_add = User.objects.filter(username__iexact=username).first()
		if not user_to_add:
			messages.error(request, f'No user found with username "{username}".')
			return redirect('chat_room', room_name=convo.slug)
		Participant.objects.get_or_create(conversation=convo, user=user_to_add)
		messages.success(request, f'Added {user_to_add.username} to the conversation.')
		return redirect('chat_room', room_name=convo.slug)
	# Legacy
	room = get_object_or_404(ChatRoom, name=room_name)
	membership = RoomMembership.objects.filter(user=request.user, room=room, is_admin=True).first()
	if not membership:
		messages.error(request, 'Only room admins can add members.')
		return redirect('chat_room', room_name=room.name)
	if room.members.count() >= 30:
		messages.error(request, 'Cannot add more members. Limit is 30.')
		return redirect('chat_room', room_name=room.name)
	username = (request.POST.get('username') or '').strip()
	user_to_add = User.objects.filter(username__iexact=username).first()
	if not user_to_add:
		messages.error(request, f'No user found with username "{username}".')
		return redirect('chat_room', room_name=room.name)
	if room.members.filter(id=user_to_add.id).exists():
		messages.info(request, f'{user_to_add.username} is already a member.')
		return redirect('chat_room', room_name=room.name)
	RoomMembership.objects.create(user=user_to_add, room=room)
	messages.success(request, f'Added {user_to_add.username} to the room.')
	return redirect('chat_room', room_name=room.name)


@login_required
def create_room(request):
	if request.method == 'POST':
		name = request.POST.get('name', '').strip()
		description = request.POST.get('description', '').strip()
		is_private = request.POST.get('is_private') == 'on'
		
		if not name:
			messages.error(request, 'Room name is required.')
			return redirect('create_room')
		
		if ChatRoom.objects.filter(name=name).exists():
			messages.error(request, 'A room with this name already exists.')
			return redirect('create_room')
		
		room = ChatRoom.objects.create(
			name=name,
			description=description,
			created_by=request.user,
			is_private=is_private
		)
		
		# Add creator as admin member
		RoomMembership.objects.create(
			user=request.user,
			room=room,
			is_admin=True
		)
		
		messages.success(request, f'Room "{name}" created successfully!')
		return redirect('chat_room', room_name=room.name)
	
	return render(request, 'chatapp/create_room.html')


@login_required
def join_room(request):
	if request.method == 'POST':
		room_name = request.POST.get('room_name', '').strip()
		
		if not room_name:
			messages.error(request, 'Room name is required.')
			return redirect('join_room')
		
		try:
			room = ChatRoom.objects.get(name=room_name)
			# Enforce 30-member limit
			if room.members.count() >= 30:
				messages.error(request, 'This group is full (limit: 30 members).')
				return redirect('join_room')
			
			# Check if user is already a member
			if room.members.filter(id=request.user.id).exists():
				messages.info(request, 'You are already a member of this room.')
				return redirect('chat_room', room_name=room.name)
			
			# Add user to room
			RoomMembership.objects.create(
				user=request.user,
				room=room
			)
			
			messages.success(request, f'Successfully joined room "{room_name}"!')
			return redirect('chat_room', room_name=room.name)
			
		except ChatRoom.DoesNotExist:
			messages.error(request, 'Room not found.')
			return redirect('join_room')
	
	return render(request, 'chatapp/join_room.html')


@login_required
def profile(request):
	profile, created = UserProfile.objects.get_or_create(user=request.user)
	
	if request.method == 'POST':
		# Handle username change
		new_username = request.POST.get('username', '').strip()
		if new_username and new_username != request.user.username:
			# Check if username is already taken
			if User.objects.filter(username=new_username).exists():
				messages.error(request, 'This username is already taken. Please choose another one.')
			else:
				request.user.username = new_username
				request.user.save()
				messages.success(request, 'Username updated successfully!')
		
		# Handle email change
		new_email = request.POST.get('email', '').strip()
		if new_email and new_email != request.user.email:
			# Check if email is already taken
			if User.objects.filter(email=new_email).exists():
				messages.error(request, 'This email is already taken. Please choose another one.')
			else:
				request.user.email = new_email
				request.user.save()
				messages.success(request, 'Email updated successfully!')
		
		# Handle bio update
		profile.bio = request.POST.get('bio', '')
		
		# Handle avatar upload
		if 'avatar' in request.FILES:
			profile.avatar = request.FILES['avatar']
		
		profile.save()
		if not new_username or new_username == request.user.username:
			if not new_email or new_email == request.user.email:
				messages.success(request, 'Profile updated successfully!')
		return redirect('profile')
	
	context = {
		'profile': profile,
	}
	return render(request, 'chatapp/profile.html', context)


@login_required
def create_group(request):
	if request.method == 'POST':
		name = (request.POST.get('name') or '').strip()
		if not name:
			messages.error(request, 'Group name is required.')
			return redirect('create_group')
		slug = slugify(name)[:150]
		if Conversation.objects.filter(slug=slug).exists():
			messages.error(request, 'A conversation with this slug already exists.')
			return redirect('create_group')
		convo = Conversation.objects.create(type='group', title=name, slug=slug, created_by=request.user)
		Participant.objects.create(conversation=convo, user=request.user, is_admin=True)
		messages.success(request, f'Group "{name}" created.')
		return redirect('chat_room', room_name=convo.slug)
	return render(request, 'chatapp/create_room.html')

@login_required
def join_group(request):
	if request.method == 'POST':
		slug = (request.POST.get('room_name') or '').strip()
		convo = Conversation.objects.filter(slug=slug).first()
		if not convo:
			messages.error(request, 'Conversation not found.')
			return redirect('join_group')
		Participant.objects.get_or_create(conversation=convo, user=request.user)
		messages.success(request, f'Joined {slug}.')
		return redirect('chat_room', room_name=convo.slug)
	return render(request, 'chatapp/join_room.html')

@login_required
def get_online_users(request, room_name):
	# If new conversation exists, use participants; else fall back to legacy room
	convo = Conversation.objects.filter(slug=room_name).first()
	if convo:
		users = User.objects.filter(conversations__conversation=convo).distinct()
		profiles = UserProfile.objects.filter(user__in=users, is_online=True).exclude(user=request.user)
		users_data = [{
			'username': p.user.username,
			'full_name': (p.user.first_name + ' ' + p.user.last_name).strip() or p.user.username,
			'last_seen': p.last_seen.isoformat(),
		} for p in profiles]
		return JsonResponse({'online_users': users_data})
	# Legacy
	room = get_object_or_404(ChatRoom, name=room_name)
	online_users = UserProfile.objects.filter(user__in=room.members.all(), is_online=True).exclude(user=request.user)
	users_data = []
	for profile in online_users:
		users_data.append({'username': profile.user.username, 'full_name': profile.full_name, 'last_seen': profile.last_seen.isoformat()})
	return JsonResponse({'online_users': users_data})


@login_required
def dm(request, username):
	# New-style: create/get a DM conversation between users
	other = User.objects.filter(username__iexact=username).first()
	if not other or other == request.user:
		messages.error(request, 'Invalid user.')
		return redirect('home')
	# Deterministic slug
	pair = sorted([request.user.username, other.username], key=lambda s: s.lower())
	slug = f"dm_{pair[0]}__{pair[1]}"
	convo, _ = Conversation.objects.get_or_create(slug=slug, defaults={'type': 'dm', 'title': slug, 'created_by': request.user})
	Participant.objects.get_or_create(conversation=convo, user=request.user, defaults={'is_admin': True})
	Participant.objects.get_or_create(conversation=convo, user=other)
	return redirect('chat_room', room_name=convo.slug)

@login_required
def clear_chat(request, room_name):
	room = get_object_or_404(ChatRoom, name=room_name)
	if request.method == 'POST':
		# Only admins can clear for everyone
		if RoomMembership.objects.filter(user=request.user, room=room, is_admin=True).exists():
			Message.objects.filter(room=room).delete()
			messages.success(request, 'Cleared all messages for everyone.')
		else:
			messages.error(request, 'Only admins can clear the chat for everyone.')
	return redirect('chat_room', room_name=room.name)

@login_required
def leave_room(request, room_name):
	room = get_object_or_404(ChatRoom, name=room_name)
	if request.method == 'POST':
		RoomMembership.objects.filter(user=request.user, room=room).delete()
		messages.success(request, f'You left {room.name}.')
		return redirect('home')
	return redirect('chat_room', room_name=room.name)

@login_required
def delete_room(request, room_name):
	room = get_object_or_404(ChatRoom, name=room_name)
	if request.method == 'POST':
		if RoomMembership.objects.filter(user=request.user, room=room, is_admin=True).exists():
			room.delete()
			messages.success(request, 'Room deleted.')
			return redirect('home')
		else:
			messages.error(request, 'Only admins can delete the room.')
	return redirect('chat_room', room_name=room.name)


# File Sharing Views

@login_required
def upload_file(request, room_name=None):
	"""Upload a single file"""
	if request.method == 'POST':
		form = FileUploadForm(request.POST, request.FILES)
		if form.is_valid():
			file_share = form.save(commit=False)
			file_share.uploaded_by = request.user
			
			# Set file properties manually since we're using commit=False
			file = form.cleaned_data['file']
			file_share.original_filename = file.name
			file_share.file_size = file.size
			file_share.file_type = form._get_file_type(os.path.splitext(file.name)[1].lower())
			file_share.mime_type = mimetypes.guess_type(file.name)[0] or 'application/octet-stream'
			
			# Set sharing context
			if room_name:
				# Try conversation first, then legacy room
				conversation = Conversation.objects.filter(slug=room_name).first()
				if conversation:
					file_share.shared_in_conversation = conversation
				else:
					room = ChatRoom.objects.filter(name=room_name).first()
					if room:
						file_share.shared_in_room = room
			
			file_share.save()
			
			# Grant access to conversation/room members
			if file_share.shared_in_conversation:
				participants = Participant.objects.filter(conversation=file_share.shared_in_conversation)
				for participant in participants:
					FileShareAccess.objects.get_or_create(
						file_share=file_share,
						user=participant.user,
						granted_by=request.user
					)
				
				# Create a chat message for the file
				message_type = 'file'
				if file_share.is_image:
					message_type = 'image'
				elif file_share.is_video:
					message_type = 'video'
				elif file_share.is_audio:
					message_type = 'audio'
				
				ChatMessage.objects.create(
					conversation=file_share.shared_in_conversation,
					sender=request.user,
					content=f"📎 {file_share.original_filename}",
					message_type=message_type,
					file_attachment=file_share
				)
				
			elif file_share.shared_in_room:
				members = file_share.shared_in_room.members.all()
				for member in members:
					FileShareAccess.objects.get_or_create(
						file_share=file_share,
						user=member,
						granted_by=request.user
					)
			
			messages.success(request, f'File "{file_share.original_filename}" uploaded successfully!')
			
			if room_name:
				return redirect('chat_room', room_name=room_name)
			else:
				return redirect('file_list')
	else:
		form = FileUploadForm()
	
	context = {
		'form': form,
		'room_name': room_name,
		'is_upload': True
	}
	return render(request, 'chatapp/file_upload.html', context)


@login_required
def upload_multiple_files(request, room_name=None):
	"""Upload multiple files"""
	if request.method == 'POST':
		form = MultipleFileUploadForm(request.POST, request.FILES)
		if form.is_valid():
			files = form.cleaned_data['files']
			description = form.cleaned_data['description']
			
			# Determine sharing context
			conversation = None
			room = None
			if room_name:
				conversation = Conversation.objects.filter(slug=room_name).first()
				if not conversation:
					room = ChatRoom.objects.filter(name=room_name).first()
			
			uploaded_files = []
			for file in files:
				file_extension = os.path.splitext(file.name)[1].lower()
				file_share = FileShare.objects.create(
					file=file,
					original_filename=file.name,
					file_size=file.size,
					file_type=form._get_file_type(file_extension),
					mime_type=mimetypes.guess_type(file.name)[0] or 'application/octet-stream',
					uploaded_by=request.user,
					shared_in_conversation=conversation,
					shared_in_room=room,
					description=description
				)
				uploaded_files.append(file_share)
				
				# Grant access to conversation/room members
				if conversation:
					participants = Participant.objects.filter(conversation=conversation)
					for participant in participants:
						FileShareAccess.objects.get_or_create(
							file_share=file_share,
							user=participant.user,
							granted_by=request.user
						)
					
					# Create a chat message for the file
					message_type = 'file'
					if file_share.is_image:
						message_type = 'image'
					elif file_share.is_video:
						message_type = 'video'
					elif file_share.is_audio:
						message_type = 'audio'
					
					ChatMessage.objects.create(
						conversation=conversation,
						sender=request.user,
						content=f"📎 {file_share.original_filename}",
						message_type=message_type,
						file_attachment=file_share
					)
					
				elif room:
					members = room.members.all()
					for member in members:
						FileShareAccess.objects.get_or_create(
							file_share=file_share,
							user=member,
							granted_by=request.user
						)
			
			messages.success(request, f'Successfully uploaded {len(uploaded_files)} files!')
			
			if room_name:
				return redirect('chat_room', room_name=room_name)
			else:
				return redirect('file_list')
	else:
		form = MultipleFileUploadForm()
	
	context = {
		'form': form,
		'room_name': room_name,
		'is_multiple_upload': True
	}
	return render(request, 'chatapp/file_upload.html', context)


@login_required
def file_list(request):
	"""List all files accessible to the user"""
	search_form = FileSearchForm(request.GET)
	
	# Get files accessible to user
	files = FileShare.objects.filter(
		Q(uploaded_by=request.user) | 
		Q(access_list__user=request.user) |
		Q(is_public=True)
	).distinct()
	
	if search_form.is_valid():
		query = search_form.cleaned_data.get('query')
		file_type = search_form.cleaned_data.get('file_type')
		date_from = search_form.cleaned_data.get('date_from')
		date_to = search_form.cleaned_data.get('date_to')
		
		if query:
			files = files.filter(
				Q(original_filename__icontains=query) |
				Q(description__icontains=query)
			)
		
		if file_type:
			files = files.filter(file_type=file_type)
		
		if date_from:
			files = files.filter(created_at__date__gte=date_from)
		
		if date_to:
			files = files.filter(created_at__date__lte=date_to)
	
	# Pagination
	paginator = Paginator(files, 20)
	page_number = request.GET.get('page')
	files_page = paginator.get_page(page_number)
	
	context = {
		'files': files_page,
		'search_form': search_form,
		'total_files': files.count()
	}
	return render(request, 'chatapp/file_list.html', context)


@login_required
def file_detail(request, file_id):
	"""View file details and comments"""
	file_share = get_object_or_404(FileShare, id=file_id)
	
	# Check if user has access
	has_access = (
		file_share.uploaded_by == request.user or
		file_share.access_list.filter(user=request.user).exists() or
		file_share.is_public
	)
	
	if not has_access:
		raise Http404("File not found or access denied")
	
	# Handle comments
	if request.method == 'POST':
		comment_form = FileShareCommentForm(request.POST)
		if comment_form.is_valid():
			comment = comment_form.save(commit=False)
			comment.file_share = file_share
			comment.user = request.user
			comment.save()
			messages.success(request, 'Comment added successfully!')
			return redirect('file_detail', file_id=file_id)
	else:
		comment_form = FileShareCommentForm()
	
	# Get comments
	comments = file_share.comments.all()
	
	context = {
		'file_share': file_share,
		'comment_form': comment_form,
		'comments': comments,
		'can_edit': file_share.uploaded_by == request.user
	}
	return render(request, 'chatapp/file_detail.html', context)


@login_required
def download_file(request, file_id):
	"""Download a file"""
	file_share = get_object_or_404(FileShare, id=file_id)
	
	# Check if user has access
	has_access = (
		file_share.uploaded_by == request.user or
		file_share.access_list.filter(user=request.user).exists() or
		file_share.is_public
	)
	
	if not has_access:
		raise Http404("File not found or access denied")
	
	# Increment download count
	file_share.increment_download_count()
	
	# Serve file
	response = FileResponse(
		file_share.file,
		as_attachment=True,
		filename=file_share.original_filename
	)
	return response


@login_required
def delete_file(request, file_id):
	"""Delete a file (only by uploader)"""
	file_share = get_object_or_404(FileShare, id=file_id)
	
	if file_share.uploaded_by != request.user:
		messages.error(request, 'You can only delete files you uploaded.')
		return redirect('file_detail', file_id=file_id)
	
	if request.method == 'POST':
		# Delete the physical file
		if file_share.file and default_storage.exists(file_share.file.name):
			default_storage.delete(file_share.file.name)
		
		# Delete the database record
		file_share.delete()
		messages.success(request, 'File deleted successfully!')
		return redirect('file_list')
	
	context = {'file_share': file_share}
	return render(request, 'chatapp/file_delete_confirm.html', context)


@login_required
def room_files(request, room_name):
	"""List files shared in a specific room/conversation"""
	# Try conversation first, then legacy room
	conversation = Conversation.objects.filter(slug=room_name).first()
	room = None
	
	if conversation:
		# Check if user is participant
		if not Participant.objects.filter(conversation=conversation, user=request.user).exists():
			messages.error(request, 'You are not a member of this conversation.')
			return redirect('home')
		
		files = FileShare.objects.filter(shared_in_conversation=conversation)
		room_title = conversation.title or conversation.slug
	else:
		room = ChatRoom.objects.filter(name=room_name).first()
		if not room:
			messages.error(request, 'Room not found.')
			return redirect('home')
		
		# Check if user is member
		if not room.members.filter(id=request.user.id).exists():
			messages.error(request, 'You are not a member of this room.')
			return redirect('home')
		
		files = FileShare.objects.filter(shared_in_room=room)
		room_title = room.name
	
	# Pagination
	paginator = Paginator(files, 20)
	page_number = request.GET.get('page')
	files_page = paginator.get_page(page_number)
	
	context = {
		'files': files_page,
		'room_name': room_name,
		'room_title': room_title,
		'is_conversation': conversation is not None
	}
	return render(request, 'chatapp/room_files.html', context)


@login_required
@require_POST
def add_file_comment(request, file_id):
	"""Add a comment to a file (AJAX)"""
	file_share = get_object_or_404(FileShare, id=file_id)
	
	# Check if user has access
	has_access = (
		file_share.uploaded_by == request.user or
		file_share.access_list.filter(user=request.user).exists() or
		file_share.is_public
	)
	
	if not has_access:
		return JsonResponse({'error': 'Access denied'}, status=403)
	
	comment_text = request.POST.get('comment', '').strip()
	if not comment_text:
		return JsonResponse({'error': 'Comment cannot be empty'}, status=400)
	
	comment = FileShareComment.objects.create(
		file_share=file_share,
		user=request.user,
		comment=comment_text
	)
	
	return JsonResponse({
		'success': True,
		'comment': {
			'id': comment.id,
			'comment': comment.comment,
			'user': comment.user.username,
			'created_at': comment.created_at.isoformat()
		}
	})


@login_required
@require_POST
def upload_file_to_chat(request, room_name):
	"""Upload file directly to chat (AJAX)"""
	# Try conversation first, then legacy room
	conversation = Conversation.objects.filter(slug=room_name).first()
	room = None
	
	if conversation:
		# Check if user is participant
		if not Participant.objects.filter(conversation=conversation, user=request.user).exists():
			return JsonResponse({'error': 'You are not a member of this conversation.'}, status=403)
	else:
		room = ChatRoom.objects.filter(name=room_name).first()
		if not room:
			return JsonResponse({'error': 'Room not found.'}, status=404)
		
		# Check if user is member
		if not room.members.filter(id=request.user.id).exists():
			return JsonResponse({'error': 'You are not a member of this room.'}, status=403)
	
	if 'file' not in request.FILES:
		return JsonResponse({'error': 'No file provided'}, status=400)
	
	file = request.FILES['file']
	
	# Validate file
	file_extension = os.path.splitext(file.name)[1].lower()
	file_type = 'other'
	for ft, extensions in settings.ALLOWED_FILE_EXTENSIONS.items():
		if file_extension in extensions:
			file_type = ft
			break
	
	# Check file size
	max_size = settings.MAX_FILE_SIZES.get(file_type, 10 * 1024 * 1024)
	if file.size > max_size:
		size_mb = max_size / (1024 * 1024)
		return JsonResponse({'error': f'File size too large. Maximum size for {file_type} files is {size_mb:.1f}MB.'}, status=400)
	
	# Create FileShare
	file_share = FileShare.objects.create(
		file=file,
		original_filename=file.name,
		file_size=file.size,
		file_type=file_type,
		mime_type=mimetypes.guess_type(file.name)[0] or 'application/octet-stream',
		uploaded_by=request.user,
		shared_in_conversation=conversation,
		shared_in_room=room
	)
	
	# Grant access to conversation/room members
	if conversation:
		participants = Participant.objects.filter(conversation=conversation)
		for participant in participants:
			FileShareAccess.objects.get_or_create(
				file_share=file_share,
				user=participant.user,
				granted_by=request.user
			)
		
		# Create a chat message for the file
		message_type = 'file'
		if file_share.is_image:
			message_type = 'image'
		elif file_share.is_video:
			message_type = 'video'
		elif file_share.is_audio:
			message_type = 'audio'
		
		chat_message = ChatMessage.objects.create(
			conversation=conversation,
			sender=request.user,
			content=f"📎 {file_share.original_filename}",
			message_type=message_type,
			file_attachment=file_share
		)
		
	elif room:
		members = room.members.all()
		for member in members:
			FileShareAccess.objects.get_or_create(
				file_share=file_share,
				user=member,
				granted_by=request.user
			)
	
		return JsonResponse({
			'success': True,
			'file': {
				'id': file_share.id,
				'filename': file_share.original_filename,
				'file_type': file_share.file_type,
				'file_size': file_share.file_size_human,
				'file_url': file_share.file.url,
				'download_url': f'/files/{file_share.id}/download/',
				'message_type': message_type if conversation else 'file'
			}
		})


# Call Views

@login_required
def initiate_call(request):
	"""Initiate a voice or video call"""
	if request.method == 'POST':
		try:
			call_type = request.POST.get('call_type', 'voice')
			receiver_username = request.POST.get('receiver_username', '').strip()
			room_name = request.POST.get('room_name', '').strip()
			
			print(f"Call initiation request: type={call_type}, receiver={receiver_username}, room={room_name}")
			print(f"User: {request.user.username}, User ID: {request.user.id}")
			
			if not receiver_username and not room_name:
				print("Error: No receiver or room specified")
				return JsonResponse({'error': 'Either receiver or room must be specified'}, status=400)
			
			# Generate unique call ID
			import uuid
			call_id = str(uuid.uuid4())
			print(f"Generated call ID: {call_id}")
			
			# Create call object
			call = Call.objects.create(
				call_id=call_id,
				caller=request.user,
				call_type=call_type,
				status='initiated'
			)
			print(f"Call object created: {call}")
		
			# Set receiver or room
			if receiver_username:
				try:
					receiver = User.objects.get(username=receiver_username)
					call.receiver = receiver
					call.save()
					print(f"Call assigned to receiver: {receiver.username}")
				except User.DoesNotExist:
					print(f"Error: Receiver {receiver_username} not found")
					return JsonResponse({'error': 'Receiver not found'}, status=404)
			elif room_name:
				# Try conversation first, then legacy room
				conversation = Conversation.objects.filter(slug=room_name).first()
				if conversation:
					call.conversation = conversation
					call.save()
					print(f"Call assigned to conversation: {conversation.slug}")
				else:
					room = ChatRoom.objects.filter(name=room_name).first()
					if room:
						call.room = room
						call.save()
						print(f"Call assigned to room: {room.name}")
					else:
						print(f"Error: Room {room_name} not found")
						return JsonResponse({'error': 'Room not found'}, status=404)
			
			# Add caller as participant
			CallParticipant.objects.create(
				call=call,
				user=request.user,
				is_connected=True
			)
			print(f"Caller added as participant for call {call_id}")
			
			# Create call log
			CallLog.objects.create(
				call=call,
				user=request.user,
				action='initiated',
				metadata={'call_type': call_type}
			)
			print(f"Call log created for call {call_id}")
			
			print(f"Call initiation successful: {call_id}")
			
			# Send call offer to other participants via WebSocket
			from channels.layers import get_channel_layer
			from asgiref.sync import async_to_sync
			
			channel_layer = get_channel_layer()
			
			# Get room participants
			room_participants = []
			if call.conversation:
				from .models import Participant
				conversation_participants = Participant.objects.filter(conversation=call.conversation)
				room_participants = [p.user for p in conversation_participants]
			elif call.room:
				from .models import RoomMembership
				room_members = RoomMembership.objects.filter(room=call.room)
				room_participants = [m.user for m in room_members]
			
			# Send call offer to all participants except caller
			print(f"Sending call offers to {len(room_participants)} participants")
			for participant in room_participants:
				if participant.id != request.user.id:
					print(f"Sending call offer to {participant.username} (ID: {participant.id})")
					async_to_sync(channel_layer.group_send)(
						f'calls_{participant.id}',
						{
							'type': 'call_offer_received',
							'call_id': call_id,
							'caller': request.user.username,
							'call_type': call_type,
							'caller_id': request.user.id
						}
					)
			print(f"Call offers sent successfully")
			
			return JsonResponse({
				'success': True,
				'call_id': call_id,
				'call_type': call_type
			})
			
		except Exception as e:
			print(f"Error in call initiation: {str(e)}")
			import traceback
			traceback.print_exc()
			return JsonResponse({'error': f'Call initiation failed: {str(e)}'}, status=500)
	
	return JsonResponse({'error': 'Method not allowed'}, status=405)


@login_required
def test_call_endpoint(request):
	"""Test endpoint to verify call system is working"""
	return JsonResponse({
		'success': True,
		'message': 'Call system is working!',
		'user': request.user.username
	})


@login_required
def answer_call(request, call_id):
	"""Answer an incoming call"""
	if request.method == 'POST':
		try:
			call = Call.objects.get(call_id=call_id)
			
			# Check if user is the receiver or in the room
			can_answer = False
			if call.receiver and call.receiver == request.user:
				can_answer = True
			elif call.conversation and Participant.objects.filter(conversation=call.conversation, user=request.user).exists():
				can_answer = True
			elif call.room and call.room.members.filter(id=request.user.id).exists():
				can_answer = True
			
			if not can_answer:
				return JsonResponse({'error': 'You cannot answer this call'}, status=403)
			
			# Update call status
			call.status = 'active'
			call.save()
			
			# Create participant record
			CallParticipant.objects.get_or_create(
				call=call,
				user=request.user,
				defaults={'is_connected': True}
			)
			
			# Create call log
			CallLog.objects.create(
				call=call,
				user=request.user,
				action='answered'
			)
			
			return JsonResponse({'success': True})
			
		except Call.DoesNotExist:
			return JsonResponse({'error': 'Call not found'}, status=404)
	
	return JsonResponse({'error': 'Method not allowed'}, status=405)


@login_required
def decline_call(request, call_id):
	"""Decline an incoming call"""
	if request.method == 'POST':
		try:
			call = Call.objects.get(call_id=call_id)
			
			# Check if user is the receiver or in the room
			can_decline = False
			if call.receiver and call.receiver == request.user:
				can_decline = True
			elif call.conversation and Participant.objects.filter(conversation=call.conversation, user=request.user).exists():
				can_decline = True
			elif call.room and call.room.members.filter(id=request.user.id).exists():
				can_decline = True
			
			if not can_decline:
				return JsonResponse({'error': 'You cannot decline this call'}, status=403)
			
			# Update call status
			call.status = 'declined'
			call.ended_at = timezone.now()
			call.save()
			
			# Create call log
			CallLog.objects.create(
				call=call,
				user=request.user,
				action='declined'
			)
			
			return JsonResponse({'success': True})
			
		except Call.DoesNotExist:
			return JsonResponse({'error': 'Call not found'}, status=404)
	
	return JsonResponse({'error': 'Method not allowed'}, status=405)


@login_required
def end_call(request, call_id):
	"""End an active call"""
	if request.method == 'POST':
		try:
			call = Call.objects.get(call_id=call_id)
			
			# Check if user is a participant
			if not CallParticipant.objects.filter(call=call, user=request.user).exists():
				return JsonResponse({'error': 'You are not a participant in this call'}, status=403)
			
			# Update call status
			call.status = 'ended'
			call.ended_at = timezone.now()
			call.save()
			
			# Update participant status
			participant = CallParticipant.objects.get(call=call, user=request.user)
			participant.left_at = timezone.now()
			participant.is_connected = False
			participant.save()
			
			# Create call log
			CallLog.objects.create(
				call=call,
				user=request.user,
				action='ended'
			)
			
			return JsonResponse({'success': True})
			
		except Call.DoesNotExist:
			return JsonResponse({'error': 'Call not found'}, status=404)
	
	return JsonResponse({'error': 'Method not allowed'}, status=405)


@login_required
def call_room(request, call_id):
	"""Call room interface"""
	try:
		call = Call.objects.get(call_id=call_id)
		
		# Check if user is the caller or a participant
		is_caller = call.caller == request.user
		is_participant = CallParticipant.objects.filter(call=call, user=request.user).exists()
		
		if not is_caller and not is_participant:
			messages.error(request, 'You are not authorized to access this call')
			return redirect('home')
		
		# Get other participants
		other_participants = CallParticipant.objects.filter(call=call).exclude(user=request.user)
		
		context = {
			'call': call,
			'other_participants': other_participants,
			'is_video_call': call.call_type == 'video'
		}
		
		return render(request, 'chatapp/call_room.html', context)
		
	except Call.DoesNotExist:
		messages.error(request, 'Call not found')
		return redirect('home')


@login_required
def call_history(request):
	"""View call history"""
	calls = Call.objects.filter(
		Q(caller=request.user) | Q(receiver=request.user) | Q(participants__user=request.user)
	).distinct().order_by('-started_at')
	
	# Pagination
	paginator = Paginator(calls, 20)
	page_number = request.GET.get('page')
	calls_page = paginator.get_page(page_number)
	
	context = {
		'calls': calls_page
	}
	
	return render(request, 'chatapp/call_history.html', context)


# User Registration and Profile Management Views
def register(request):
	"""User registration view"""
	if request.method == 'POST':
		form = UserRegistrationForm(request.POST)
		if form.is_valid():
			user = form.save()
			username = form.cleaned_data.get('username')
			messages.success(request, f'Account created for {username}! You can now log in.')
			return redirect('login')
	else:
		form = UserRegistrationForm()
	
	return render(request, 'chatapp/register.html', {'form': form})


@login_required
def change_password(request):
	"""Change password view"""
	if request.method == 'POST':
		form = PasswordChangeForm(request.POST)
		if form.is_valid():
			old_password = form.cleaned_data['old_password']
			new_password = form.cleaned_data['new_password1']
			
			# Check old password
			if check_password(old_password, request.user.password):
				request.user.set_password(new_password)
				request.user.save()
				messages.success(request, 'Password changed successfully!')
				return redirect('profile')
			else:
				form.add_error('old_password', 'Current password is incorrect.')
	else:
		form = PasswordChangeForm()
	
	return render(request, 'chatapp/change_password.html', {'form': form})


@login_required
def user_management(request):
	"""Admin view for user management"""
	if not request.user.is_staff:
		messages.error(request, 'Access denied. Admin privileges required.')
		return redirect('home')

	# Handle role changes
	if request.method == 'POST':
		action = request.POST.get('action', '')
		target_id = request.POST.get('user_id')
		if target_id:
			try:
				target = User.objects.get(pk=target_id)
				if action == 'make_staff':
					target.is_staff = True
					target.save(update_fields=['is_staff'])
					messages.success(request, f"@{target.username} is now Staff.")
				elif action == 'make_superuser':
					target.is_staff = True
					target.is_superuser = True
					target.save(update_fields=['is_staff', 'is_superuser'])
					messages.success(request, f"@{target.username} is now Superuser.")
				elif action == 'remove_staff':
					# Prevent locking yourself out
					if target == request.user and target.is_superuser:
						messages.error(request, 'You cannot remove your own staff role while superuser.')
					else:
						target.is_staff = False
						target.save(update_fields=['is_staff'])
						messages.success(request, f"Staff role removed from @{target.username}.")
				elif action == 'remove_superuser':
					if target == request.user:
						messages.error(request, 'You cannot remove your own superuser role.')
					else:
						target.is_superuser = False
						target.save(update_fields=['is_superuser'])
						messages.success(request, f"Superuser role removed from @{target.username}.")
			except User.DoesNotExist:
				messages.error(request, 'User not found.')
		return redirect('user_management')

	users = User.objects.all().order_by('-date_joined')
	search_query = request.GET.get('search', '')
	
	if search_query:
		users = users.filter(
			Q(username__icontains=search_query) |
			Q(first_name__icontains=search_query) |
			Q(last_name__icontains=search_query) |
			Q(email__icontains=search_query)
		)
	
	# Pagination
	paginator = Paginator(users, 20)
	page_number = request.GET.get('page')
	users_page = paginator.get_page(page_number)
	
	context = {
		'users': users_page,
		'search_query': search_query
	}
	
	return render(request, 'chatapp/user_management.html', context)


@login_required
def system_stats(request):
	"""System statistics view for admin"""
	if not request.user.is_staff:
		messages.error(request, 'Access denied. Admin privileges required.')
		return redirect('home')
	
	# Get statistics
	total_users = User.objects.count()
	active_users = UserProfile.objects.filter(is_online=True).count()
	total_rooms = ChatRoom.objects.count()
	total_messages = Message.objects.count() + ChatMessage.objects.count()
	total_calls = Call.objects.count()
	total_files = FileShare.objects.count()
	
	# Recent activity
	recent_messages = ChatMessage.objects.order_by('-created_at')[:10]
	recent_calls = Call.objects.order_by('-started_at')[:10]
	recent_files = FileShare.objects.order_by('-created_at')[:10]
	
	context = {
		'total_users': total_users,
		'active_users': active_users,
		'total_rooms': total_rooms,
		'total_messages': total_messages,
		'total_calls': total_calls,
		'total_files': total_files,
		'recent_messages': recent_messages,
		'recent_calls': recent_calls,
		'recent_files': recent_files
	}
	
	return render(request, 'chatapp/system_stats.html', context)