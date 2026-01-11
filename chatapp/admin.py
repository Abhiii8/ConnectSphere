from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.utils.html import format_html
from django.urls import reverse, path
from django.utils.safestring import mark_safe
from django.db.models import Count, Q
from django.contrib import messages
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import render
from django.core.paginator import Paginator
from .models import UserProfile, ChatRoom, Message, RoomMembership, MessageReadStatus, TypingIndicator, Call, CallParticipant, CallLog, Conversation, Participant, FileShare, ChatMessage


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Profile'
    fields = ('avatar', 'bio', 'is_online', 'last_seen')


class CustomUserAdmin(UserAdmin):
    inlines = (UserProfileInline,)
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'get_is_online')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'date_joined', 'profile__is_online')
    
    def get_is_online(self, obj):
        return obj.profile.is_online if hasattr(obj, 'profile') else False
    get_is_online.boolean = True
    get_is_online.short_description = 'Online'


class RoomMembershipInline(admin.TabularInline):
    model = RoomMembership
    extra = 1
    fields = ('user', 'is_admin', 'joined_at')
    readonly_fields = ('joined_at',)


@admin.register(ChatRoom)
class ChatRoomAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'created_by', 'member_count', 'is_private', 'created_at')
    list_filter = ('is_private', 'created_at', 'created_by')
    search_fields = ('name', 'description', 'created_by__username')
    readonly_fields = ('created_at', 'updated_at')
    inlines = (RoomMembershipInline,)
    
    fieldsets = (
        ('Room Information', {
            'fields': ('name', 'description', 'is_private')
        }),
        ('Creator', {
            'fields': ('created_by',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('content_preview', 'sender', 'room', 'message_type', 'is_read', 'created_at')
    list_filter = ('message_type', 'is_read', 'created_at', 'room')
    search_fields = ('content', 'sender__username', 'room__name')
    readonly_fields = ('created_at', 'updated_at')
    date_hierarchy = 'created_at'
    
    def content_preview(self, obj):
        return obj.content[:50] + '...' if len(obj.content) > 50 else obj.content
    content_preview.short_description = 'Content Preview'


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'full_name', 'is_online', 'last_seen', 'created_at')
    list_filter = ('is_online', 'created_at')
    search_fields = ('user__username', 'user__email', 'user__first_name', 'user__last_name')
    readonly_fields = ('created_at', 'last_seen')
    
    fieldsets = (
        ('User Information', {
            'fields': ('user', 'avatar', 'bio')
        }),
        ('Status', {
            'fields': ('is_online', 'last_seen')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )


@admin.register(RoomMembership)
class RoomMembershipAdmin(admin.ModelAdmin):
    list_display = ('user', 'room', 'is_admin', 'joined_at')
    list_filter = ('is_admin', 'joined_at', 'room')
    search_fields = ('user__username', 'room__name')
    readonly_fields = ('joined_at',)


@admin.register(MessageReadStatus)
class MessageReadStatusAdmin(admin.ModelAdmin):
    list_display = ('message', 'user', 'read_at')
    list_filter = ('read_at',)
    search_fields = ('message__content', 'user__username')
    readonly_fields = ('read_at',)


@admin.register(TypingIndicator)
class TypingIndicatorAdmin(admin.ModelAdmin):
    list_display = ('user', 'room', 'is_typing', 'updated_at')
    list_filter = ('is_typing', 'updated_at', 'room')
    search_fields = ('user__username', 'room__name')
    readonly_fields = ('updated_at',)


# Unregister the default User admin and register our custom one
admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)

@admin.register(Call)
class CallAdmin(admin.ModelAdmin):
    list_display = ['call_id', 'caller', 'receiver', 'call_type', 'status', 'duration_display', 'started_at', 'ended_at']
    list_filter = ['call_type', 'status', 'started_at', 'ended_at']
    search_fields = ['call_id', 'caller__username', 'receiver__username', 'conversation__title', 'room__name']
    readonly_fields = ['call_id', 'started_at', 'duration_display']
    date_hierarchy = 'started_at'
    actions = ['mark_as_ended', 'export_call_data']
    
    def duration_display(self, obj):
        if obj.duration:
            total_seconds = int(obj.duration.total_seconds())
            hours, remainder = divmod(total_seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            if hours > 0:
                return f"{hours}h {minutes}m {seconds}s"
            elif minutes > 0:
                return f"{minutes}m {seconds}s"
            else:
                return f"{seconds}s"
        return "N/A"
    duration_display.short_description = 'Duration'
    
    def mark_as_ended(self, request, queryset):
        updated = queryset.update(status='ended')
        self.message_user(request, f'{updated} calls marked as ended.')
    mark_as_ended.short_description = "Mark selected calls as ended"
    
    def export_call_data(self, request, queryset):
        # This would export call data to CSV/Excel
        self.message_user(request, f'Exporting {queryset.count()} calls...')
    export_call_data.short_description = "Export call data"

@admin.register(CallParticipant)
class CallParticipantAdmin(admin.ModelAdmin):
    list_display = ['call', 'user', 'joined_at', 'is_connected']
    list_filter = ['is_connected', 'joined_at']
    search_fields = ['call__call_id', 'user__username']

@admin.register(CallLog)
class CallLogAdmin(admin.ModelAdmin):
    list_display = ['call', 'user', 'action', 'timestamp']
    list_filter = ['action', 'timestamp']
    search_fields = ['call__call_id', 'user__username']
    readonly_fields = ['timestamp']

@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ['title', 'type', 'created_by', 'participant_count', 'created_at']
    list_filter = ['type', 'created_at', 'created_by']
    search_fields = ['title', 'slug', 'created_by__username']
    readonly_fields = ['slug', 'created_at', 'updated_at']
    date_hierarchy = 'created_at'
    
    def participant_count(self, obj):
        return obj.participants.count()
    participant_count.short_description = 'Participants'

@admin.register(Participant)
class ParticipantAdmin(admin.ModelAdmin):
    list_display = ['user', 'conversation', 'is_admin', 'joined_at']
    list_filter = ['is_admin', 'joined_at', 'conversation__type']
    search_fields = ['user__username', 'conversation__title']

@admin.register(FileShare)
class FileShareAdmin(admin.ModelAdmin):
    list_display = ['original_filename', 'uploaded_by', 'file_type', 'file_size_human', 'download_count', 'created_at']
    list_filter = ['file_type', 'is_public', 'created_at', 'uploaded_by']
    search_fields = ['original_filename', 'uploaded_by__username', 'description']
    readonly_fields = ['file_size', 'download_count', 'created_at', 'updated_at']
    date_hierarchy = 'created_at'
    actions = ['make_public', 'make_private']
    
    def make_public(self, request, queryset):
        updated = queryset.update(is_public=True)
        self.message_user(request, f'{updated} files made public.')
    make_public.short_description = "Make selected files public"
    
    def make_private(self, request, queryset):
        updated = queryset.update(is_public=False)
        self.message_user(request, f'{updated} files made private.')
    make_private.short_description = "Make selected files private"

@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ['content_preview', 'sender', 'conversation', 'message_type', 'has_file', 'created_at']
    list_filter = ['message_type', 'created_at', 'conversation__type']
    search_fields = ['content', 'sender__username', 'conversation__title']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    
    def content_preview(self, obj):
        return obj.content[:50] + '...' if len(obj.content) > 50 else obj.content
    content_preview.short_description = 'Content Preview'


# Add custom admin view using a simpler approach
from django.contrib.admin import AdminSite
from django.urls import path
from django.db import models

# Create a dummy model for admin registration
class MessageSearchTool(models.Model):
    class Meta:
        app_label = 'chatapp'
        verbose_name = 'Message Search Tool'
        verbose_name_plural = 'Message Search Tools'
        managed = False  # Don't create database table

# Create a custom admin view class
class MessageSearchAdminView:
    def __init__(self, admin_site):
        self.admin_site = admin_site
    
    def message_search_view(self, request):
        """Search across all messages with filters"""
        query = request.GET.get('q', '').strip()
        message_type = request.GET.get('type', '')
        sender = request.GET.get('sender', '').strip()
        date_from = request.GET.get('date_from', '')
        date_to = request.GET.get('date_to', '')
        
        # Get all messages (legacy + new)
        legacy_messages = Message.objects.select_related('sender', 'room').all()
        new_messages = ChatMessage.objects.select_related('sender', 'conversation').all()
        
        # Apply filters
        if query:
            legacy_messages = legacy_messages.filter(content__icontains=query)
            new_messages = new_messages.filter(content__icontains=query)
        
        if message_type:
            legacy_messages = legacy_messages.filter(message_type=message_type)
            new_messages = new_messages.filter(message_type=message_type)
        
        if sender:
            legacy_messages = legacy_messages.filter(sender__username__icontains=sender)
            new_messages = new_messages.filter(sender__username__icontains=sender)
        
        if date_from:
            legacy_messages = legacy_messages.filter(created_at__date__gte=date_from)
            new_messages = new_messages.filter(created_at__date__gte=date_from)
        
        if date_to:
            legacy_messages = legacy_messages.filter(created_at__date__lte=date_to)
            new_messages = new_messages.filter(created_at__date__lte=date_to)
        
        # Combine and sort by date
        all_messages = []
        
        for msg in legacy_messages:
            all_messages.append({
                'id': f"legacy_{msg.id}",
                'content': msg.content,
                'sender': msg.sender.username,
                'sender_id': msg.sender.id,
                'message_type': msg.message_type,
                'created_at': msg.created_at,
                'room_name': msg.room.name if msg.room else 'Unknown',
                'room_type': 'Legacy Room',
                'is_legacy': True,
                'message_obj': msg
            })
        
        for msg in new_messages:
            all_messages.append({
                'id': f"new_{msg.id}",
                'content': msg.content,
                'sender': msg.sender.username,
                'sender_id': msg.sender.id,
                'message_type': msg.message_type,
                'created_at': msg.created_at,
                'room_name': msg.conversation.title or msg.conversation.slug if msg.conversation else 'Unknown',
                'room_type': 'Conversation',
                'is_legacy': False,
                'message_obj': msg
            })
        
        # Sort by date (newest first)
        all_messages.sort(key=lambda x: x['created_at'], reverse=True)
        
        # Pagination
        paginator = Paginator(all_messages, 25)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        # Get unique senders for filter dropdown
        all_senders = set()
        for msg in all_messages:
            all_senders.add(msg['sender'])
        all_senders = sorted(list(all_senders))
        
        context = {
            'title': 'Global Message Search',
            'page_obj': page_obj,
            'query': query,
            'message_type': message_type,
            'sender': sender,
            'date_from': date_from,
            'date_to': date_to,
            'all_senders': all_senders,
            'message_types': [
                ('', 'All Types'),
                ('text', 'Text'),
                ('file', 'File'),
                ('image', 'Image'),
                ('video', 'Video'),
                ('audio', 'Audio'),
                ('system', 'System'),
            ],
            'total_results': len(all_messages),
            'has_filters': any([query, message_type, sender, date_from, date_to])
        }
        
        return render(request, 'admin/message_search.html', context)

# Create admin class for MessageSearchTool
class MessageSearchToolAdmin(admin.ModelAdmin):
    """Admin for Message Search Tool"""
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False
    
    def changelist_view(self, request, extra_context=None):
        """Override changelist to redirect to our custom search view"""
        from django.http import HttpResponse
        from django.core.paginator import Paginator
        from .models import Message, ChatMessage
        
        # Get search parameters
        query = request.GET.get('q', '').strip()
        message_type = request.GET.get('type', '')
        sender = request.GET.get('sender', '').strip()
        date_from = request.GET.get('date_from', '')
        date_to = request.GET.get('date_to', '')
        
        # Get all messages (legacy + new)
        legacy_messages = Message.objects.select_related('sender', 'room').all()
        new_messages = ChatMessage.objects.select_related('sender', 'conversation').all()
        
        # Apply filters
        if query:
            legacy_messages = legacy_messages.filter(content__icontains=query)
            new_messages = new_messages.filter(content__icontains=query)
        
        if message_type:
            legacy_messages = legacy_messages.filter(message_type=message_type)
            new_messages = new_messages.filter(message_type=message_type)
        
        if sender:
            legacy_messages = legacy_messages.filter(sender__username__icontains=sender)
            new_messages = new_messages.filter(sender__username__icontains=sender)
        
        if date_from:
            legacy_messages = legacy_messages.filter(created_at__date__gte=date_from)
            new_messages = new_messages.filter(created_at__date__gte=date_from)
        
        if date_to:
            legacy_messages = legacy_messages.filter(created_at__date__lte=date_to)
            new_messages = new_messages.filter(created_at__date__lte=date_to)
        
        # Combine and sort by date
        all_messages = []
        
        for msg in legacy_messages:
            all_messages.append({
                'id': f"legacy_{msg.id}",
                'content': msg.content,
                'sender': msg.sender.username,
                'message_type': msg.message_type,
                'created_at': msg.created_at,
                'room_name': msg.room.name if msg.room else 'Unknown',
                'room_type': 'Legacy Room',
            })
        
        for msg in new_messages:
            all_messages.append({
                'id': f"new_{msg.id}",
                'content': msg.content,
                'sender': msg.sender.username,
                'message_type': msg.message_type,
                'created_at': msg.created_at,
                'room_name': msg.conversation.title or msg.conversation.slug if msg.conversation else 'Unknown',
                'room_type': 'Conversation',
            })
        
        # Sort by date (newest first)
        all_messages.sort(key=lambda x: x['created_at'], reverse=True)
        
        # Pagination
        paginator = Paginator(all_messages, 25)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        # Build results HTML
        results_html = ""
        if query or message_type or sender or date_from or date_to:
            results_html = f"""
            <div style="background: #e7f3ff; border: 1px solid #b3d9ff; padding: 1rem 1.5rem; border-radius: 8px; margin-bottom: 1.5rem;">
                <strong style="color: #007bff; font-size: 1rem;">Search Results:</strong> {len(all_messages)} message{'s' if len(all_messages) != 1 else ''} found
                {'for "' + query + '"' if query else ''}
            </div>
            """
            
            if page_obj:
                for message in page_obj:
                    results_html += f"""
                    <div style="background: #ffffff; border: 1px solid #dee2e6; border-radius: 8px; padding: 1.25rem; margin-bottom: 1rem; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; padding-bottom: 1rem; border-bottom: 1px solid #e9ecef;">
                            <div>
                                <span style="font-weight: 600; color: #212529; font-size: 1rem;">{message['sender']}</span>
                                <span style="padding: 0.25rem 0.5rem; border-radius: 4px; font-size: 0.75rem; text-transform: uppercase; font-weight: 500; margin-left: 0.5rem; background: #d4edda; color: #28a745;">{message['message_type']}</span>
                            </div>
                            <div style="font-size: 0.85rem; color: #6c757d;">
                                {message['created_at'].strftime('%b %d, %Y %H:%M')}
                            </div>
                        </div>
                        <div style="margin: 1rem 0; line-height: 1.6; color: #212529; font-size: 0.95rem;">
                            {message['content'][:200]}{'...' if len(message['content']) > 200 else ''}
                        </div>
                        <div style="font-size: 0.85rem; color: #6c757d; margin-top: 0.75rem;">
                            Room: {message['room_name']} ({message['room_type']})
                        </div>
                    </div>
                    """
                
                # Pagination
                if page_obj.has_other_pages:
                    pagination_html = '<div style="margin-top: 2rem; text-align: center; display: flex; justify-content: center; gap: 0.5rem;">'
                    
                    if page_obj.has_previous():
                        pagination_html += f'<a href="?q={query}&type={message_type}&sender={sender}&date_from={date_from}&date_to={date_to}&page=1" style="padding: 0.75rem 1rem; border: 1px solid #dee2e6; text-decoration: none; color: #212529; border-radius: 8px; background: #ffffff;">&laquo; First</a>'
                        pagination_html += f'<a href="?q={query}&type={message_type}&sender={sender}&date_from={date_from}&date_to={date_to}&page={page_obj.previous_page_number}" style="padding: 0.75rem 1rem; border: 1px solid #dee2e6; text-decoration: none; color: #212529; border-radius: 8px; background: #ffffff;">&lsaquo; Prev</a>'
                    
                    pagination_html += f'<span style="padding: 0.75rem 1rem; border: 1px solid #007bff; background: #007bff; color: white; border-radius: 8px;">Page {page_obj.number} of {page_obj.paginator.num_pages}</span>'
                    
                    if page_obj.has_next():
                        pagination_html += f'<a href="?q={query}&type={message_type}&sender={sender}&date_from={date_from}&date_to={date_to}&page={page_obj.next_page_number}" style="padding: 0.75rem 1rem; border: 1px solid #dee2e6; text-decoration: none; color: #212529; border-radius: 8px; background: #ffffff;">Next &rsaquo;</a>'
                        pagination_html += f'<a href="?q={query}&type={message_type}&sender={sender}&date_from={date_from}&date_to={date_to}&page={page_obj.paginator.num_pages}" style="padding: 0.75rem 1rem; border: 1px solid #dee2e6; text-decoration: none; color: #212529; border-radius: 8px; background: #ffffff;">Last &raquo;</a>'
                    
                    pagination_html += '</div>'
                    results_html += pagination_html
            else:
                results_html += '<div style="text-align: center; padding: 3rem; color: #adb5bd; font-style: italic;">No messages found matching your search criteria.</div>'
        
        # Create a completely custom response
        html = f"""
                <!DOCTYPE html>
                <html>
                <head>
                    <title>Global Message Search</title>
                    <style>
                        body {{ 
                            background: #ffffff !important; 
                            color: #000000 !important; 
                            font-family: Arial, sans-serif !important;
                            margin: 0 !important;
                            padding: 20px !important;
                        }}
                        .header {{
                            background: #ffffff !important;
                            padding: 2rem !important;
                            margin-bottom: 2rem !important;
                            border-bottom: 3px solid #007bff !important;
                            box-shadow: 0 2px 4px rgba(0,0,0,0.1) !important;
                        }}
                        .form {{
                            background: #ffffff !important;
                            padding: 2rem !important;
                            border-radius: 12px !important;
                            margin-bottom: 2rem !important;
                            border: 1px solid #dee2e6 !important;
                            box-shadow: 0 2px 4px rgba(0,0,0,0.1) !important;
                        }}
                        .form-grid {{
                            display: grid !important;
                            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)) !important;
                            gap: 1.5rem !important;
                            margin-bottom: 1.5rem !important;
                        }}
                        .form-group {{
                            display: flex !important;
                            flex-direction: column !important;
                        }}
                        .form-group label {{
                            font-weight: 500 !important;
                            margin-bottom: 0.5rem !important;
                            color: #212529 !important;
                            font-size: 0.9rem !important;
                        }}
                        .form-group input, .form-group select {{
                            background: #ffffff !important;
                            border: 1px solid #dee2e6 !important;
                            border-radius: 8px !important;
                            padding: 0.75rem 1rem !important;
                            color: #212529 !important;
                            font-size: 0.95rem !important;
                        }}
                        .btn {{
                            background: #007bff !important;
                            color: white !important;
                            border: 1px solid #007bff !important;
                            border-radius: 8px !important;
                            padding: 0.75rem 1.5rem !important;
                            font-weight: 500 !important;
                            font-size: 0.95rem !important;
                            cursor: pointer !important;
                        }}
                        .instructions {{
                            background: #e7f3ff !important;
                            border: 1px solid #b3d9ff !important;
                            padding: 1.5rem !important;
                            border-radius: 8px !important;
                            margin-bottom: 1.5rem !important;
                            color: #212529 !important;
                        }}
                    </style>
                </head>
                <body>
                    <div class="header">
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem;">
                            <div>
                                <h1>🔍 Global Message Search</h1>
                                <p>Search across all chat messages in the system with advanced filters</p>
                            </div>
                            <div>
                                <a href="/admin/" style="background: #6c757d; color: white; border: 1px solid #6c757d; border-radius: 8px; padding: 0.75rem 1.5rem; font-weight: 500; font-size: 0.95rem; text-decoration: none; display: inline-flex; align-items: center; gap: 0.5rem;">
                                    🏠 Go to Admin Panel
                                </a>
                            </div>
                        </div>
                    </div>
                    
                    <form method="get" class="form">
                        <div class="form-grid">
                            <div class="form-group">
                                <label for="id_q">Search Text</label>
                                <input type="text" name="q" id="id_q" value="{query}" placeholder="Enter message content to search...">
                            </div>
                            <div class="form-group">
                                <label for="id_type">Message Type</label>
                                <select name="type" id="id_type">
                                    <option value="" {'selected' if not message_type else ''}>All Types</option>
                                    <option value="text" {'selected' if message_type == 'text' else ''}>Text</option>
                                    <option value="file" {'selected' if message_type == 'file' else ''}>File</option>
                                    <option value="image" {'selected' if message_type == 'image' else ''}>Image</option>
                                    <option value="video" {'selected' if message_type == 'video' else ''}>Video</option>
                                    <option value="audio" {'selected' if message_type == 'audio' else ''}>Audio</option>
                                    <option value="system" {'selected' if message_type == 'system' else ''}>System</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label for="id_sender">Sender</label>
                                <input type="text" name="sender" id="id_sender" value="{sender}" placeholder="Username...">
                            </div>
                            <div class="form-group">
                                <label for="id_date_from">From Date</label>
                                <input type="date" name="date_from" id="id_date_from" value="{date_from}">
                            </div>
                            <div class="form-group">
                                <label for="id_date_to">To Date</label>
                                <input type="date" name="date_to" id="id_date_to" value="{date_to}">
                            </div>
                        </div>
                        <div style="text-align: center; margin-top: 1.5rem;">
                            <button type="submit" class="btn">🔍 Search Messages</button>
                            {'<a href="?" style="background: #ffffff; color: #6c757d; border: 1px solid #dee2e6; border-radius: 8px; padding: 0.75rem 1.5rem; font-weight: 500; font-size: 0.95rem; text-decoration: none; margin-left: 1rem;">Clear Filters</a>' if query or message_type or sender or date_from or date_to else ''}
                        </div>
                    </form>
                    
                    {results_html}
                    
                    <div class="instructions">
                        <strong>Instructions:</strong> Use the search form above to find messages across all chat rooms and conversations. You can search by content, message type, sender, or date range. The search supports partial matches and is case-insensitive.
                    </div>
                </body>
                </html>
        """
        return HttpResponse(html)
    
    def get_urls(self):
        """Add custom URLs for this admin"""
        urls = super().get_urls()
        custom_urls = [
            path('message-search/', self.admin_site.admin_view(MessageSearchAdminView(admin.site).message_search_view), name='message_search'),
        ]
        return custom_urls + urls

# Register the MessageSearchTool
admin.site.register(MessageSearchTool, MessageSearchToolAdmin)

# Add the custom view to admin URLs
def get_admin_urls():
    from django.urls import path
    search_view = MessageSearchAdminView(admin.site)
    return [
        path('message-search/', admin.site.admin_view(search_view.message_search_view), name='message_search'),
    ]

# Monkey patch the admin site to include our custom URLs
original_get_urls = admin.site.get_urls
def custom_get_urls():
    return get_admin_urls() + original_get_urls()
admin.site.get_urls = custom_get_urls

# Customize admin site
admin.site.site_header = "ConnectSphere Administration"
admin.site.site_title = "ConnectSphere Admin"
admin.site.index_title = "Welcome to ConnectSphere Administration"

# Add custom admin index template context
def custom_admin_index_context(request):
    """Add custom context to admin index"""
    from django.contrib.admin.views.main import ChangeList
    from django.contrib.admin.sites import AdminSite
    
    # Get the default context
    context = admin.site.each_context(request)
    
    # Add our custom tools
    context['custom_tools'] = [
        {
            'name': 'Global Message Search',
            'url': '/admin/message-search/',
            'description': 'Search across all chat messages with advanced filters'
        }
    ]
    
    return context

# Override the admin index view to include our custom context
original_index = admin.site.index

def custom_index(request, extra_context=None):
    extra_context = extra_context or {}
    extra_context.update(custom_admin_index_context(request))
    return original_index(request, extra_context)

admin.site.index = custom_index
