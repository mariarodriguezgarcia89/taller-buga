from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo_settings(settings):
    settings.DEMO_USERNAME = "demo"
    settings.DEMO_PASSWORD = "berbes-2026"
    return settings


def test_creates_demo_user_without_admin_access(demo_settings):
    call_command("ensure_demo_user", stdout=StringIO())

    user = get_user_model().objects.get(username="demo")
    assert user.check_password("berbes-2026")
    assert not user.is_staff and not user.is_superuser


def test_restores_a_changed_password(demo_settings):
    user = get_user_model().objects.create_user("demo", password="changed-by-visitor")

    call_command("ensure_demo_user", stdout=StringIO())

    user.refresh_from_db()
    assert user.check_password("berbes-2026")


def test_does_nothing_without_settings(settings):
    settings.DEMO_USERNAME = ""

    call_command("ensure_demo_user", stdout=StringIO())

    assert not get_user_model().objects.exists()


def test_login_page_shows_demo_credentials(client, demo_settings):
    html = client.get(reverse("login")).content.decode()

    assert "Usar la cuenta de demo" in html
    assert "berbes-2026" in html


def test_login_page_hides_demo_box_when_not_configured(client, settings):
    settings.DEMO_PASSWORD = ""

    assert "Usar la cuenta de demo" not in client.get(reverse("login")).content.decode()


def test_demo_user_cannot_change_password(client, demo_settings):
    user = get_user_model().objects.create_user("demo", password="berbes-2026")
    client.force_login(user)

    assert client.get(reverse("password_change")).status_code == 403


def test_other_users_can_change_password(logged_client, demo_settings):
    assert logged_client.get(reverse("password_change")).status_code == 200
