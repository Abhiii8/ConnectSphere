from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.text import slugify
import os
from django.core.validators import FileExtensionValidator


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    bio = models.TextField(max_length=500, blank=True)
    is_online = models.BooleanField(default=False)
    last_seen = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.user.username}'s Profile"
    
    @property
    def full_name(self):
        return f"{self.user.first_name} {self.user.last_name}".strip() or self.user.username


class ChatRoom(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(max_length=500, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_rooms')
    members = models.ManyToManyField(User, related_name='chat_rooms', through='RoomMembership')
    is_private = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-updated_at']
    
    def __str__(self):
        return self.name
    
    @property
    def member_count(self):
        return self.members.count()


class RoomMembership(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE)
    joined_at = models.DateTimeField(auto_now_add=True)
    is_admin = models.BooleanField(default=False)
    
    class Meta:
        unique_together = ['user', 'room']


class Message(models.Model):
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    content = models.TextField()
    message_type = models.CharField(
        max_length=20,
        choices=[
            ('text', 'Text'),
            ('image', 'Image'),
            ('file', 'File'),
            ('system', 'System'),
        ],
        default='text'
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['created_at']
    
    def __str__(self):
        return f"{self.sender.username}: {self.content[:50]}..."
    
    @property
    def time_formatted(self):
        now = timezone.now()
        if self.created_at.date() == now.date():
            return self.created_at.strftime('%H:%M')
        else:
            return self.created_at.strftime('%m/%d %H:%M')


class MessageReadStatus(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='read_status')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    read_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['message', 'user']


class TypingIndicator(models.Model):
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='typing_indicators')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_typing = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['room', 'user']


class MessageHide(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='hidden_by')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    hidden_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['message', 'user']


class Conversation(models.Model):
    TYPE_CHOICES = (
        ('dm', 'Direct Message'),
        ('group', 'Group'),
    )
    type = models.CharField(max_length=10, choices=TYPE_CHOICES, default='dm')
    title = models.CharField(max_length=120, blank=True)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_conversations')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=['slug'])]
        ordering = ['-updated_at']

    def save(self, *args, **kwargs):
        if not self.slug:
            base = self.title or f"{self.type}-{timezone.now().timestamp()}"
            self.slug = slugify(base)[:150]
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.title or self.slug

class Participant(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='participants')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='conversations')
    is_admin = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['conversation', 'user']


class FileShare(models.Model):
    FILE_TYPE_CHOICES = [
        ('image', 'Image'),
        ('video', 'Video'),
        ('audio', 'Audio'),
        ('document', 'Document'),
        ('archive', 'Archive'),
        ('other', 'Other'),
    ]
    
    # File details
    file = models.FileField(upload_to='shared_files/%Y/%m/%d/')
    original_filename = models.CharField(max_length=255)
    file_size = models.BigIntegerField()  # Size in bytes
    file_type = models.CharField(max_length=20, choices=FILE_TYPE_CHOICES)
    mime_type = models.CharField(max_length=100)
    
    # Sharing details
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='shared_files')
    shared_in_conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='shared_files', null=True, blank=True)
    shared_in_room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='shared_files', null=True, blank=True)
    
    # Message reference (if shared as part of a message)
    message = models.ForeignKey('ChatMessage', on_delete=models.CASCADE, related_name='attached_files', null=True, blank=True)
    legacy_message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='attached_files', null=True, blank=True)
    
    # Metadata
    description = models.TextField(blank=True, null=True)
    is_public = models.BooleanField(default=False)  # For public file sharing
    download_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['uploaded_by', 'created_at']),
            models.Index(fields=['file_type']),
            models.Index(fields=['shared_in_conversation']),
            models.Index(fields=['shared_in_room']),
        ]
    
    def __str__(self):
        return f"{self.original_filename} by {self.uploaded_by.username}"
    
    @property
    def file_size_human(self):
        """Return human readable file size"""
        size = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} PB"
    
    @property
    def file_extension(self):
        """Return file extension"""
        return os.path.splitext(self.original_filename)[1].lower()
    
    @property
    def is_image(self):
        """Check if file is an image"""
        return self.file_type == 'image'
    
    @property
    def is_video(self):
        """Check if file is a video"""
        return self.file_type == 'video'
    
    @property
    def is_audio(self):
        """Check if file is an audio file"""
        return self.file_type == 'audio'
    
    @property
    def is_document(self):
        """Check if file is a document"""
        return self.file_type == 'document'
    
    def increment_download_count(self):
        """Increment download count"""
        self.download_count += 1
        self.save(update_fields=['download_count'])


class FileShareAccess(models.Model):
    """Track who has access to shared files"""
    file_share = models.ForeignKey(FileShare, on_delete=models.CASCADE, related_name='access_list')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='file_access')
    granted_at = models.DateTimeField(auto_now_add=True)
    granted_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='granted_file_access')
    
    class Meta:
        unique_together = ['file_share', 'user']


class FileShareComment(models.Model):
    """Comments on shared files"""
    file_share = models.ForeignKey(FileShare, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='file_comments')
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['created_at']


class ChatMessage(models.Model):
    MESSAGE_TYPES = [
        ('text', 'Text'),
        ('file', 'File'),
        ('image', 'Image'),
        ('video', 'Video'),
        ('audio', 'Audio'),
    ]
    
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='chat_messages')
    content = models.TextField(blank=True)
    message_type = models.CharField(max_length=10, choices=MESSAGE_TYPES, default='text')
    file_attachment = models.ForeignKey(FileShare, on_delete=models.CASCADE, null=True, blank=True, related_name='chat_messages')
    deleted_for_all = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
    
    @property
    def has_file(self):
        return self.file_attachment is not None
    
    @property
    def is_file_message(self):
        return self.message_type in ['file', 'image', 'video', 'audio']

class MessageRead(models.Model):
    message = models.ForeignKey(ChatMessage, on_delete=models.CASCADE, related_name='reads')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['message', 'user']


class Call(models.Model):
    CALL_TYPES = [
        ('voice', 'Voice Call'),
        ('video', 'Video Call'),
    ]
    
    CALL_STATUS = [
        ('initiated', 'Initiated'),
        ('ringing', 'Ringing'),
        ('active', 'Active'),
        ('ended', 'Ended'),
        ('missed', 'Missed'),
        ('declined', 'Declined'),
    ]
    
    call_id = models.CharField(max_length=100, unique=True)
    caller = models.ForeignKey(User, on_delete=models.CASCADE, related_name='initiated_calls')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_calls', null=True, blank=True)
    call_type = models.CharField(max_length=10, choices=CALL_TYPES, default='voice')
    status = models.CharField(max_length=20, choices=CALL_STATUS, default='initiated')
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='calls', null=True, blank=True)
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='calls', null=True, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    duration = models.DurationField(null=True, blank=True)
    
    class Meta:
        ordering = ['-started_at']
    
    def __str__(self):
        if self.receiver:
            return f"{self.call_type.title()} call from {self.caller.username} to {self.receiver.username}"
        elif self.conversation:
            return f"{self.call_type.title()} call from {self.caller.username} in {self.conversation.slug}"
        elif self.room:
            return f"{self.call_type.title()} call from {self.caller.username} in {self.room.name}"
        else:
            return f"{self.call_type.title()} call from {self.caller.username}"
    
    @property
    def is_active(self):
        return self.status == 'active'
    
    @property
    def is_ended(self):
        return self.status in ['ended', 'missed', 'declined']


class CallParticipant(models.Model):
    call = models.ForeignKey(Call, on_delete=models.CASCADE, related_name='participants')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='call_participations')
    joined_at = models.DateTimeField(auto_now_add=True)
    left_at = models.DateTimeField(null=True, blank=True)
    is_connected = models.BooleanField(default=False)
    
    class Meta:
        unique_together = ['call', 'user']
    
    def __str__(self):
        return f"{self.user.username} in call {self.call.call_id}"


class CallLog(models.Model):
    call = models.ForeignKey(Call, on_delete=models.CASCADE, related_name='logs')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    action = models.CharField(max_length=50)  # 'initiated', 'answered', 'declined', 'ended', etc.
    timestamp = models.DateTimeField(auto_now_add=True)
    metadata = models.JSONField(default=dict, blank=True)
    
    class Meta:
        ordering = ['timestamp']
    
    def __str__(self):
        return f"{self.user.username} {self.action} at {self.timestamp}"