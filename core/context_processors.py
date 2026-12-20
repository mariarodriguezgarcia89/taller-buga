from django.conf import settings


def demo_login(request):
    """Expose the public demo account so the login page can show it."""
    if settings.DEMO_USERNAME and settings.DEMO_PASSWORD:
        return {"demo_login": {"username": settings.DEMO_USERNAME, "password": settings.DEMO_PASSWORD}}
    return {}
