from django import forms
from django.core.exceptions import ValidationError
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.core.validators import EmailValidator
import os
import mimetypes
from .models import FileShare, FileShareComment, UserProfile


class MultipleFileInput(forms.ClearableFileInput):
    """Custom widget for multiple file uploads"""
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """Custom field for multiple file uploads"""
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            result = [single_file_clean(d, initial) for d in data]
        else:
            result = single_file_clean(data, initial)
        return result


class FileUploadForm(forms.ModelForm):
    """Form for uploading files"""
    
    class Meta:
        model = FileShare
        fields = ['file', 'description']
        widgets = {
            'file': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': ','.join([
                    ','.join(settings.ALLOWED_FILE_EXTENSIONS['image']),
                    ','.join(settings.ALLOWED_FILE_EXTENSIONS['video']),
                    ','.join(settings.ALLOWED_FILE_EXTENSIONS['audio']),
                    ','.join(settings.ALLOWED_FILE_EXTENSIONS['document']),
                    ','.join(settings.ALLOWED_FILE_EXTENSIONS['archive']),
                    ','.join(settings.ALLOWED_FILE_EXTENSIONS['other']),
                ]),
                'multiple': False
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Add a description (optional)'
            })
        }
    
    def clean_file(self):
        file = self.cleaned_data.get('file')
        if not file:
            raise ValidationError('Please select a file to upload.')
        
        # Get file extension
        file_extension = os.path.splitext(file.name)[1].lower()
        
        # Determine file type
        file_type = self._get_file_type(file_extension)
        
        # Check if file type is allowed
        if file_type not in settings.ALLOWED_FILE_EXTENSIONS:
            raise ValidationError(f'File type not supported. Allowed types: {", ".join(settings.ALLOWED_FILE_EXTENSIONS.keys())}')
        
        # Check file size
        max_size = settings.MAX_FILE_SIZES.get(file_type, 10 * 1024 * 1024)  # Default 10MB
        if file.size > max_size:
            size_mb = max_size / (1024 * 1024)
            raise ValidationError(f'File size too large. Maximum size for {file_type} files is {size_mb:.1f}MB.')
        
        return file
    
    def _get_file_type(self, extension):
        """Determine file type based on extension"""
        for file_type, extensions in settings.ALLOWED_FILE_EXTENSIONS.items():
            if extension in extensions:
                return file_type
        return 'other'
    
    def save(self, commit=True):
        instance = super().save(commit=False)
        
        if 'file' in self.cleaned_data:
            file = self.cleaned_data['file']
            file_extension = os.path.splitext(file.name)[1].lower()
            
            # Set file properties
            instance.original_filename = file.name
            instance.file_size = file.size
            instance.file_type = self._get_file_type(file_extension)
            instance.mime_type = mimetypes.guess_type(file.name)[0] or 'application/octet-stream'
            
            if commit:
                instance.save()
        
        return instance


class MultipleFileUploadForm(forms.Form):
    """Form for uploading multiple files"""
    files = MultipleFileField(
        widget=MultipleFileInput(attrs={
            'class': 'form-control',
            'multiple': True,
            'accept': ','.join([
                ','.join(settings.ALLOWED_FILE_EXTENSIONS['image']),
                ','.join(settings.ALLOWED_FILE_EXTENSIONS['video']),
                ','.join(settings.ALLOWED_FILE_EXTENSIONS['audio']),
                ','.join(settings.ALLOWED_FILE_EXTENSIONS['document']),
                ','.join(settings.ALLOWED_FILE_EXTENSIONS['archive']),
                ','.join(settings.ALLOWED_FILE_EXTENSIONS['other']),
            ])
        }),
        help_text='Select multiple files to upload'
    )
    description = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Add a description for all files (optional)'
        }),
        required=False
    )
    
    def clean_files(self):
        files = self.files.getlist('files')
        if not files:
            raise ValidationError('Please select at least one file to upload.')
        
        # Limit number of files
        if len(files) > 10:
            raise ValidationError('You can upload maximum 10 files at once.')
        
        validated_files = []
        for file in files:
            # Get file extension
            file_extension = os.path.splitext(file.name)[1].lower()
            
            # Determine file type
            file_type = self._get_file_type(file_extension)
            
            # Check if file type is allowed
            if file_type not in settings.ALLOWED_FILE_EXTENSIONS:
                raise ValidationError(f'File "{file.name}" type not supported.')
            
            # Check file size
            max_size = settings.MAX_FILE_SIZES.get(file_type, 10 * 1024 * 1024)
            if file.size > max_size:
                size_mb = max_size / (1024 * 1024)
                raise ValidationError(f'File "{file.name}" is too large. Maximum size for {file_type} files is {size_mb:.1f}MB.')
            
            validated_files.append(file)
        
        return validated_files
    
    def _get_file_type(self, extension):
        """Determine file type based on extension"""
        for file_type, extensions in settings.ALLOWED_FILE_EXTENSIONS.items():
            if extension in extensions:
                return file_type
        return 'other'


class FileShareCommentForm(forms.ModelForm):
    """Form for commenting on shared files"""
    
    class Meta:
        model = FileShareComment
        fields = ['comment']
        widgets = {
            'comment': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Add a comment...'
            })
        }


class FileSearchForm(forms.Form):
    """Form for searching files"""
    query = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search files by name or description...'
        })
    )
    file_type = forms.ChoiceField(
        choices=[('', 'All Types')] + FileShare.FILE_TYPE_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        })
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        })
    )


# User Registration Forms
class UserRegistrationForm(UserCreationForm):
    """Enhanced user registration form with email and profile fields"""
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your email address'
        })
    )
    first_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'First name'
        })
    )
    last_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Last name'
        })
    )
    bio = forms.CharField(
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Tell us about yourself (optional)'
        })
    )
    
    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password1', 'password2', 'bio')
        widgets = {
            'username': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Choose a username'
            }),
        }
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError('A user with this email already exists.')
        return email
    
    def clean_username(self):
        username = self.cleaned_data.get('username')
        if User.objects.filter(username=username).exists():
            raise ValidationError('A user with this username already exists.')
        return username
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        
        if commit:
            user.save()
            # Create user profile
            UserProfile.objects.create(
                user=user,
                bio=self.cleaned_data.get('bio', '')
            )
        return user


class UserProfileForm(forms.ModelForm):
    """Form for editing user profile"""
    
    class Meta:
        model = UserProfile
        fields = ['avatar', 'bio']
        widgets = {
            'bio': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Tell us about yourself...'
            }),
            'avatar': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': 'image/*'
            })
        }


class UserSettingsForm(forms.ModelForm):
    """Form for editing user account settings"""
    
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={
                'class': 'form-control'
            }),
            'last_name': forms.TextInput(attrs={
                'class': 'form-control'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-control'
            })
        }
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError('A user with this email already exists.')
        return email


class PasswordChangeForm(forms.Form):
    """Form for changing password"""
    old_password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Current password'
        })
    )
    new_password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'New password'
        })
    )
    new_password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirm new password'
        })
    )
    
    def clean(self):
        cleaned_data = super().clean()
        new_password1 = cleaned_data.get('new_password1')
        new_password2 = cleaned_data.get('new_password2')
        
        if new_password1 and new_password2:
            if new_password1 != new_password2:
                raise ValidationError('New passwords do not match.')
        
        return cleaned_data
