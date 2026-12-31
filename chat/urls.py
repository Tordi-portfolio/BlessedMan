from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("api/send/", views.send, name="send"),
    path("api/voice/", views.voice, name="voice"),
    path("auth/google/", views.google_login, name="google_login"),
    path("signup/", views.signup, name="signup"),
    path("login/", auth_views.LoginView.as_view(template_name="chat/auth.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
]
