# 💬 ConnectSphere

<div align="center">

![Python](https://img.shields.io/badge/Python-3.8+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2.5-092E20?style=for-the-badge&logo=django&logoColor=white)
![Channels](https://img.shields.io/badge/Channels-4.1.0-46A2B7?style=for-the-badge&logo=django&logoColor=white)
![Uvicorn](https://img.shields.io/badge/Uvicorn-ASGI-5C9ECD?style=for-the-badge&logo=python&logoColor=white)

**A real-time chat application built with Django and Django Channels**  
*Featuring instant messaging, file sharing, and admin panel functionality*

[🚀 Features](#-features) • [⚙️ Technology Stack](#️-technology-stack) • [📦 Installation](#-setup-and-installation) • [📖 Usage](#-usage)

</div>

---

## ✨ Features

| Feature | Status | Description |
|---------|--------|-------------|
| 💬 **Real-time Chat** | ✅ Working | Fully functional chat system with WebSocket support for instant messaging |
| 👥 **Admin Panel** | ✅ Working | Working admin panel with comprehensive management tools |
| 📞 **Call UI** | ⚠️ In Progress | Call interface is present but not currently working |
| 📎 **File Sharing** | ✅ Working | Upload and share files securely within chat rooms |
| 🔐 **User Authentication** | ✅ Working | Secure login, registration, and user management |
| 👨‍👩‍👧‍👦 **Group Chats & DMs** | ✅ Working | Create group conversations and direct messaging |
| 🔍 **Message Search** | ✅ Working | Advanced message search functionality |
| 👤 **User Profiles** | ✅ Working | Customizable user profiles with avatars |

---

## ⚙️ Technology Stack

<div align="center">

| Category | Technology | Version |
|----------|-----------|---------|
| 🐍 **Backend Framework** | Django | 5.2.5 |
| 🔄 **Real-time** | Django Channels | 4.1.0 |
| 🌐 **ASGI Server** | Uvicorn | Latest |
| 🗄️ **Database** | SQLite | Default |
| 📡 **WebSockets** | Channels-Redis | 4.2.0 |
| 🖼️ **Image Processing** | Pillow | 10.4.0 |

</div>

---

## 📋 Prerequisites

Before you begin, ensure you have the following installed:

- 🐍 **Python** 3.8 or higher
- 📦 **pip** (Python package manager)
- 🎯 **Virtual environment** (recommended)

---

## 📦 Setup and Installation

Follow these steps to get ConnectSphere up and running:

### 1️⃣ Activate the virtual environment

```powershell
venv\Scripts\Activate.ps1
```

### 2️⃣ Install dependencies

```bash
pip install -r requirements.txt
```

### 3️⃣ Run database migrations

```bash
python manage.py migrate
```

### 4️⃣ Create a superuser (optional)

*For admin panel access*

```bash
python manage.py createsuperuser
```

### 5️⃣ Start the development server

```bash
uvicorn connectsphere.asgi:application --reload --host 0.0.0.0 --port 8000
```

### 6️⃣ Open in browser

Navigate to:

```
🌐 http://localhost:8000
```

---

## 📁 Project Structure

```
connectsphere/
├── 📱 chatapp/              # Main application
│   ├── models.py            # Database models
│   ├── views.py             # View functions
│   ├── urls.py              # URL routing
│   ├── consumers.py         # WebSocket consumers
│   ├── templates/           # HTML templates
│   └── static/              # Static files (CSS, images)
├── ⚙️ connectsphere/        # Django project settings
│   ├── settings.py          # Project settings
│   ├── urls.py              # Root URL configuration
│   └── asgi.py              # ASGI application
├── 🛠️ manage.py             # Django management script
└── 📋 requirements.txt      # Python dependencies
```

---

## 🚀 Usage

### Getting Started

1. **👤 Registration**: Create a new account or login with existing credentials
2. **💬 Chat**: Start conversations, create groups, or send direct messages
3. **📎 File Sharing**: Upload and share files within chat rooms
4. **⚙️ Admin Panel**: Access admin features at `/admin/` (requires staff privileges)

### Key Features Usage

- **Real-time Messaging**: Messages are delivered instantly via WebSocket
- **File Upload**: Share documents, images, and other files in chat rooms
- **Group Management**: Create and manage group conversations
- **User Profiles**: Customize your profile with avatars and personal information

---

## 📝 Notes

> **💡 Important Information**

- ✅ Chat functionality is fully operational with real-time messaging
- ✅ Admin panel is working and accessible for system management
- ⚠️ Call UI is implemented but not functional at this time
- 💾 The application uses SQLite as the default database (suitable for development)
- 🚀 For production, consider using PostgreSQL and proper Redis setup for Channels

---

## 🔧 Development

The application uses **Django Channels** for WebSocket support and real-time features. 

> ⚠️ **Note**: Make sure Redis is running if you're using channels-redis in production mode.

---

## 📄 License

This project is for **educational purposes**.

---

<div align="center">

**Made with ❤️ using Django and Django Channels**

⭐ Star this repo if you find it helpful!

</div>
