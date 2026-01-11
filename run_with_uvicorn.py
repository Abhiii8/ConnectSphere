#!/usr/bin/env python
"""
Script to run ConnectSphere with uvicorn and Django Channels support
"""
import os
import sys
import django
from django.conf import settings

# Add the project directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set Django settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'connectsphere.settings')

# Setup Django
django.setup()

# Import the ASGI application
from connectsphere.asgi import application

if __name__ == "__main__":
    import uvicorn
    
    print("🚀 Starting ConnectSphere with uvicorn...")
    print("📞 Calling system enabled")
    print("💬 Chat system enabled")
    print("🌐 WebSocket support enabled")
    print("=" * 50)
    
    uvicorn.run(
        "connectsphere.asgi:application",
        host="127.0.0.1",
        port=8000,
        log_level="info",
        access_log=True,
        reload=True,  # Enable auto-reload for development
    )
