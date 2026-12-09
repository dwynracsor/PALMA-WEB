import os
import pytest

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.config.settings")
os.environ.setdefault("DB_ENGINE", "sqlite")
os.environ.setdefault("SECRET_KEY", "test-secret")
os.environ.setdefault("DEBUG", "True")


@pytest.fixture()
def seed(db):
    from django.core.management import call_command
    call_command("seed_palma")
