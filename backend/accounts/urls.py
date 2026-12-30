from django.urls import path

from . import views

urlpatterns = [
    path("auth/config/", views.AuthConfigView.as_view()),
    path("auth/oauth/<str:provider>/start/", views.OAuthStartView.as_view()),
    path("auth/oauth/<str:provider>/callback/", views.OAuthCallbackView.as_view()),
    path("auth/demo/", views.DemoLoginView.as_view()),
    path("auth/refresh/", views.RefreshView.as_view()),
    path("auth/logout/", views.LogoutView.as_view()),
    path("me/", views.MeView.as_view()),
    path("me/become-creator/", views.BecomeCreatorView.as_view()),
]
