import pytest


@pytest.fixture
def settings_path(tmp_path):
    return tmp_path / "Ayarlar klasörü çğış" / "settings.json"
