import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import User
from django.utils import timezone
from zoneinfo import ZoneInfo
from .models import Conversation, Participant, ChatMessage, MessageRead, Call, CallParticipant, CallLog

IST_TZ = ZoneInfo('Asia/Kolkata')

class HomeConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.group = 'home_updates'
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        await self.channel_layer.group_discard(self.group, self.channel_name)

    async def evt_unread_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'unread_update',
            'user': event.get('user'),
            'conversation_slug': event.get('conversation_slug')
        }))

class MessagingConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.slug = self.scope['url_route']['kwargs']['room_name']
        self.group = f'chat_{self.slug}'
        print(f"WebSocket connection attempt for room: {self.slug}")
        print(f"User: {self.scope['user']}")
        print(f"User authenticated: {self.scope['user'].is_authenticated}")
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        print(f"WebSocket connected successfully for room: {self.slug}")
        
        # Mark all messages as read when user connects to the chat room
        await self._mark_all_read()
        
        # Notify other users that unread counts have changed
        await self.channel_layer.group_send(
            self.group,
            {
                'type': 'evt_unread_update',
                'user': self.scope['user'].username,
                'conversation_slug': self.slug
            }
        )
        
        # Also notify the home page
        await self.channel_layer.group_send(
            'home_updates',
            {
                'type': 'evt_unread_update',
                'user': self.scope['user'].username,
                'conversation_slug': self.slug
            }
        )

    async def disconnect(self, code):
        print(f"WebSocket disconnected for room: {self.slug}, code: {code}")
        await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive(self, text_data):
        data = json.loads(text_data)
        etype = data.get('type')
        if etype == 'send_message':
            content = data.get('message', '').strip()
            if not content:
                return
            msg = await self._save_message(content)
            await self.channel_layer.group_send(self.group, {
                'type': 'evt_message',
                'id': msg['id'],
                'sender': msg['sender'],
                'sender_id': msg['sender_id'],
                'timestamp': msg['timestamp'],
                'message': msg['content'],
            })
        elif etype == 'typing':
            await self.channel_layer.group_send(self.group, {
                'type': 'evt_typing',
                'user': self.scope['user'].username,
                'is_typing': bool(data.get('is_typing'))
            })
        elif etype == 'read_message':
            mid = data.get('message_id')
            if mid:
                await self._mark_read(mid)
                await self.channel_layer.group_send(self.group, {
                    'type': 'evt_read',
                    'message_id': mid,
                    'user': self.scope['user'].username
                })
        elif etype == 'delete_for_all':
            mid = data.get('message_id')
            if mid and await self._delete_for_all(mid):
                await self.channel_layer.group_send(self.group, {
                    'type': 'evt_delete',
                    'message_id': mid
                })

    async def evt_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message',
            'id': event.get('id'),
            'sender': event.get('sender'),
            'sender_id': event.get('sender_id'),
            'timestamp': event.get('timestamp'),
            'message': event.get('message'),
        }))

    async def evt_typing(self, event):
        await self.send(text_data=json.dumps({
            'type': 'typing',
            'user': event.get('user'),
            'is_typing': event.get('is_typing')
        }))

    async def evt_read(self, event):
        await self.send(text_data=json.dumps({
            'type': 'read',
            'message_id': event.get('message_id'),
            'user': event.get('user')
        }))

    async def evt_delete(self, event):
        await self.send(text_data=json.dumps({
            'type': 'delete',
            'message_id': event.get('message_id')
        }))

    async def evt_unread_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'unread_update',
            'user': event.get('user'),
            'conversation_slug': event.get('conversation_slug')
        }))

    @database_sync_to_async
    def _get_conversation(self):
        return Conversation.objects.get(slug=self.slug)

    @database_sync_to_async
    def _save_message(self, content):
        convo = Conversation.objects.get(slug=self.slug)
        Participant.objects.get_or_create(conversation=convo, user=self.scope['user'])
        m = ChatMessage.objects.create(conversation=convo, sender=self.scope['user'], content=content)
        convo.updated_at = timezone.now()
        convo.save(update_fields=['updated_at'])
        ts = timezone.localtime(m.created_at, IST_TZ).strftime('%I:%M %p')
        return {'id': m.id, 'content': m.content, 'sender': m.sender.username, 'sender_id': m.sender_id, 'timestamp': ts}

    @database_sync_to_async
    def _mark_read(self, message_id):
        try:
            m = ChatMessage.objects.get(id=message_id)
            MessageRead.objects.get_or_create(message=m, user=self.scope['user'])
        except ChatMessage.DoesNotExist:
            pass

    @database_sync_to_async
    def _mark_all_read(self):
        try:
            convo = Conversation.objects.get(slug=self.slug)
            unread_messages = convo.messages.exclude(sender=self.scope['user']).exclude(reads__user=self.scope['user'])
            for message in unread_messages:
                MessageRead.objects.get_or_create(message=message, user=self.scope['user'])
        except Conversation.DoesNotExist:
            pass

    @database_sync_to_async
    def _delete_for_all(self, message_id):
        try:
            m = ChatMessage.objects.get(id=message_id)
            if m.sender_id == self.scope['user'].id or Participant.objects.filter(conversation=m.conversation, user=self.scope['user'], is_admin=True).exists():
                m.deleted_for_all = True
                m.content = ''
                m.save(update_fields=['deleted_for_all', 'content'])
                return True
            return False
        except ChatMessage.DoesNotExist:
            return False


class CallConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope['user']
        if not self.user.is_authenticated:
            await self.close()
            return
        
        # Join user-specific group for call notifications
        self.user_group = f'calls_{self.user.id}'
        await self.channel_layer.group_add(self.user_group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        await self.channel_layer.group_discard(self.user_group, self.channel_name)

    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('type')
        
        if message_type == 'call_offer':
            await self.handle_call_offer(data)
        elif message_type == 'call_answer':
            await self.handle_call_answer(data)
        elif message_type == 'call_ice_candidate':
            await self.handle_ice_candidate(data)
        elif message_type == 'call_end':
            await self.handle_call_end(data)
        elif message_type == 'call_join':
            await self.handle_call_join(data)
        elif message_type == 'call_leave':
            await self.handle_call_leave(data)

    async def handle_call_offer(self, data):
        """Handle incoming call offer"""
        call_id = data.get('call_id')
        caller_username = data.get('caller')
        call_type = data.get('call_type', 'voice')

        # Get call object
        call = await self._get_call(call_id)
        if not call:
            await self.send(text_data=json.dumps({
                'type': 'call_error',
                'message': 'Call not found'
            }))
            return

        # Get room participants (conversation or chat room members)
        room_participants = await self._get_room_participants(call)
        
        # Send call offer to all room participants except the caller
        for participant in room_participants:
            if participant.id != self.user.id:
                await self.channel_layer.group_send(f'calls_{participant.id}', {
                    'type': 'call_offer_received',
                    'call_id': call_id,
                    'caller': caller_username,
                    'call_type': call_type,
                    'caller_id': call.caller.id
                })

    async def handle_call_answer(self, data):
        """Handle call answer"""
        call_id = data.get('call_id')
        answerer_username = data.get('answerer')
        
        # Notify all participants about the answer
        call = await self._get_call(call_id)
        if call:
            participants = await self._get_call_participants(call)
            for participant in participants:
                if participant.user.id != self.user.id:
                    await self.channel_layer.group_send(f'calls_{participant.user.id}', {
                        'type': 'call_answered',
                        'call_id': call_id,
                        'answerer': answerer_username,
                        'answerer_id': self.user.id
                    })

    async def handle_ice_candidate(self, data):
        """Handle ICE candidate exchange"""
        call_id = data.get('call_id')
        candidate = data.get('candidate')
        
        # Forward ICE candidate to other participants
        call = await self._get_call(call_id)
        if call:
            participants = await self._get_call_participants(call)
            for participant in participants:
                if participant.user.id != self.user.id:
                    await self.channel_layer.group_send(f'calls_{participant.user.id}', {
                        'type': 'ice_candidate',
                        'call_id': call_id,
                        'candidate': candidate,
                        'from_user': self.user.username
                    })

    async def handle_call_end(self, data):
        """Handle call end"""
        call_id = data.get('call_id')
        
        # Notify all participants about call end
        call = await self._get_call(call_id)
        if call:
            participants = await self._get_call_participants(call)
            for participant in participants:
                if participant.user.id != self.user.id:
                    await self.channel_layer.group_send(f'calls_{participant.user.id}', {
                        'type': 'call_ended',
                        'call_id': call_id,
                        'ended_by': self.user.username
                    })

    async def handle_call_join(self, data):
        """Handle user joining a call"""
        call_id = data.get('call_id')
        
        # Add user to call participants
        call = await self._get_call(call_id)
        if call:
            await self._add_call_participant(call, self.user)
            
            # Notify other participants
            participants = await self._get_call_participants(call)
            for participant in participants:
                if participant.user.id != self.user.id:
                    await self.channel_layer.group_send(f'calls_{participant.user.id}', {
                        'type': 'user_joined_call',
                        'call_id': call_id,
                        'user': self.user.username,
                        'user_id': self.user.id
                    })

    async def handle_call_leave(self, data):
        """Handle user leaving a call"""
        call_id = data.get('call_id')
        
        # Remove user from call participants
        call = await self._get_call(call_id)
        if call:
            await self._remove_call_participant(call, self.user)
            
            # Notify other participants
            participants = await self._get_call_participants(call)
            for participant in participants:
                if participant.user.id != self.user.id:
                    await self.channel_layer.group_send(f'calls_{participant.user.id}', {
                        'type': 'user_left_call',
                        'call_id': call_id,
                        'user': self.user.username,
                        'user_id': self.user.id
                    })

    # WebSocket event handlers
    async def call_offer_received(self, event):
        print(f"Call offer received for user {self.user.username}: {event}")
        try:
            await self.send(text_data=json.dumps({
                'type': 'call_offer_received',
                'call_id': event['call_id'],
                'caller': event['caller'],
                'call_type': event['call_type'],
                'caller_id': event['caller_id']
            }))
            print(f"Call offer message sent to user {self.user.username}")
        except Exception as e:
            print(f"Error sending call offer to user {self.user.username}: {e}")

    async def call_answered(self, event):
        await self.send(text_data=json.dumps({
            'type': 'call_answer',
            'call_id': event['call_id'],
            'answerer': event['answerer'],
            'answerer_id': event['answerer_id']
        }))

    async def ice_candidate(self, event):
        await self.send(text_data=json.dumps({
            'type': 'ice_candidate',
            'call_id': event['call_id'],
            'candidate': event['candidate'],
            'from_user': event['from_user']
        }))

    async def call_ended(self, event):
        await self.send(text_data=json.dumps({
            'type': 'call_end',
            'call_id': event['call_id'],
            'ended_by': event['ended_by']
        }))

    async def user_joined_call(self, event):
        await self.send(text_data=json.dumps({
            'type': 'user_joined',
            'call_id': event['call_id'],
            'user': event['user'],
            'user_id': event['user_id']
        }))

    async def user_left_call(self, event):
        await self.send(text_data=json.dumps({
            'type': 'user_left',
            'call_id': event['call_id'],
            'user': event['user'],
            'user_id': event['user_id']
        }))

    # Database operations
    @database_sync_to_async
    def _get_call(self, call_id):
        try:
            return Call.objects.get(call_id=call_id)
        except Call.DoesNotExist:
            return None

    @database_sync_to_async
    def _get_call_participants(self, call):
        return list(CallParticipant.objects.filter(call=call).select_related('user'))

    @database_sync_to_async
    def _add_call_participant(self, call, user):
        CallParticipant.objects.get_or_create(
            call=call,
            user=user,
            defaults={'is_connected': True}
        )

    @database_sync_to_async
    def _remove_call_participant(self, call, user):
        CallParticipant.objects.filter(call=call, user=user).delete()

    @database_sync_to_async
    def _get_room_participants(self, call):
        """Get all participants in the room (conversation or chat room)"""
        from .models import Participant, RoomMembership
        
        participants = []
        
        if call.conversation:
            # Get conversation participants
            conversation_participants = Participant.objects.filter(conversation=call.conversation)
            participants.extend([p.user for p in conversation_participants])
        elif call.room:
            # Get chat room members
            room_members = RoomMembership.objects.filter(room=call.room)
            participants.extend([m.user for m in room_members])
        
        return participants
