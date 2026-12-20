from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.core.exceptions import PermissionDenied
from django.urls import include, path


class PasswordChangeView(auth_views.PasswordChangeView):
    """The shared demo account keeps its password, so no visitor can lock the others out."""

    def dispatch(self, request, *args, **kwargs):
        if settings.DEMO_USERNAME and request.user.get_username() == settings.DEMO_USERNAME:
            raise PermissionDenied("La cuenta de demo no puede cambiar su contraseña.")
        return super().dispatch(request, *args, **kwargs)


urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/password_change/", PasswordChangeView.as_view(), name="password_change"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("", include("customers.urls")),
    path("", include("core.urls")),
    path("", include("billing.urls")),
]
