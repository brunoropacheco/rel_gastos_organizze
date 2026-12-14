from src.app.core.config import Settings


def test_pluggy_settings_loaded_without_organizze(monkeypatch):
    """Verifica o carregamento das credenciais Pluggy sem exigir TOKEN_ORGANIZZE."""
    monkeypatch.setenv("WEBHOOK_API_KEY", "supersecret")
    monkeypatch.setenv("CALLMEBOT_USER", "bruno_bot")
    monkeypatch.setenv("PLUGGY_CLIENT_ID", "cid-123")
    monkeypatch.setenv("PLUGGY_CLIENT_SECRET", "csec-456")
    monkeypatch.setenv("PLUGGY_ITEM_ID_SANTANDER", "item-santander")
    monkeypatch.setenv("PLUGGY_ITEM_ID_ITAU", "item-itau")
    monkeypatch.setenv("PLUGGY_ACCOUNT_ID_SANTANDER", "   ")
    monkeypatch.setenv("PLUGGY_ACCOUNT_ID_ITAU", "acc-itau-1")
    monkeypatch.setenv("PLUGGY_API_BASE_URL", "https://api.pluggy.ai/")
    monkeypatch.delenv("TOKEN_ORGANIZZE", raising=False)

    cfg = Settings(_env_file=None)
    assert cfg.webhook_api_key == "supersecret"
    assert cfg.callmebot_user == "bruno_bot"
    assert cfg.pluggy_client_id == "cid-123"
    assert cfg.pluggy_client_secret == "csec-456"
    assert cfg.pluggy_item_id_santander == "item-santander"
    assert cfg.pluggy_item_id_itau == "item-itau"
    assert cfg.pluggy_account_id_santander is None
    assert cfg.pluggy_account_id_itau == "acc-itau-1"
    assert cfg.pluggy_api_base_url == "https://api.pluggy.ai"
    assert not hasattr(cfg, "token_organizze")
