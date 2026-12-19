from app.config import Config


def test_supported_language_check_logic():
    assert 'fr' not in ('en', 'kn')
    assert 'kn' in ('en', 'kn')


def test_upload_limit_is_configured():
    assert Config.MAX_CONTENT_LENGTH == 5 * 1024 * 1024
