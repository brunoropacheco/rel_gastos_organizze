import datetime
import logging
from pathlib import Path

import pytest
from sqlmodel import Session, SQLModel, create_engine, select

from src.app.core.config import settings
from src.app.models.transaction import Transaction
from src.app.services.sync_service import PluggySyncSummary
from src.scripts import run_cron


def _setup_sqlite_file(tmp_path: Path, monkeypatch):
    """Configura um arquivo SQLite temporário para validar o ciclo completo de `run_cron.py`."""
    db_file = tmp_path / "cron_test.db"
    db_url = f"sqlite:///{db_file}"
    sync_engine = create_engine(db_url, connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(sync_engine)
    monkeypatch.setattr(settings, "database_url", db_url)
    monkeypatch.setattr(settings, "callmebot_user", "secret-callmebot-user")
    monkeypatch.setattr(settings, "pluggy_client_secret", "secret-pluggy-client")
    monkeypatch.setattr(run_cron, "engine", sync_engine)
    monkeypatch.setattr(run_cron, "run_migrations", lambda: None)
    return sync_engine


@pytest.mark.asyncio
async def test_run_jobs_proceeds_with_telegram_when_pluggy_fails(tmp_path: Path, monkeypatch, caplog):
    """
    Garante que mesmo quando a sincronização Meu Pluggy falha, `run_jobs` preserva
    o banco intacto, calcula burn-rate sobre o último estado confirmado, dispara
    o relatório limpo no Telegram e registra `pluggy_sync_summary ... telegram=ok`.
    """
    caplog.set_level(logging.INFO)
    sync_engine = _setup_sqlite_file(tmp_path, monkeypatch)

    now_brt = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).date()
    inv_year = now_brt.year + (1 if now_brt.day > 10 and now_brt.month == 12 else 0)
    inv_month = now_brt.month if now_brt.day <= 10 else (1 if now_brt.month == 12 else now_brt.month + 1)
    inv_date = datetime.datetime(inv_year, inv_month, 10, 0, 0, tzinfo=datetime.timezone.utc)

    with Session(sync_engine) as session:
        session.add(
            Transaction(
                description="CONFIRMADA ANTERIOR",
                amount_cents=45000,
                date=inv_date,
                invoice_date=inv_date,
                hash_signature="pluggy:prev-conf",
                external_id="prev-conf",
                card_key="santander_aa",
                category_name="casa",
                review_status="confirmada",
                source="pluggy",
            )
        )
        session.commit()

    async def failing_sync(session, **kwargs):
        raise RuntimeError("Pluggy down with secret-pluggy-client")

    sent_messages: list[str] = []

    async def mock_send_telegram(text: str) -> bool:
        sent_messages.append(text)
        return True

    monkeypatch.setattr(run_cron, "run_sync_and_reconcile", failing_sync)
    monkeypatch.setattr(run_cron, "send_telegram_message", mock_send_telegram)

    summary = await run_cron.run_jobs()

    assert summary.status == "error"
    assert len(sent_messages) == 1
    assert "450,00" in sent_messages[0]
    assert "pendente" not in sent_messages[0].lower()
    assert "pluggy_sync_summary status=error cards=0" in caplog.text
    assert "telegram=ok" in caplog.text
    assert "secret-pluggy-client" not in caplog.text
    assert "secret-callmebot-user" not in caplog.text

    with Session(sync_engine) as session:
        assert len(session.exec(select(Transaction)).all()) == 1
    sync_engine.dispose()


@pytest.mark.asyncio
async def test_run_jobs_preserves_db_and_logs_telegram_error_on_send_failure(
    tmp_path: Path, monkeypatch, caplog
):
    """
    Garante que quando o envio ao Telegram falha, os dados sincronizados permanecem
    salvos e o ciclo registra `pluggy_sync_summary status=ok ... telegram=error`
    sem expor credenciais.
    """
    caplog.set_level(logging.INFO)
    sync_engine = _setup_sqlite_file(tmp_path, monkeypatch)

    async def ok_sync(session, **kwargs):
        session.add(
            Transaction(
                description="NOVA SYNC",
                amount_cents=10000,
                date=datetime.datetime(2026, 12, 4, 10, 0, tzinfo=datetime.timezone.utc),
                invoice_date=datetime.datetime(2026, 12, 10, 0, 0, tzinfo=datetime.timezone.utc),
                hash_signature="pluggy:new-1",
                external_id="new-1",
                card_key="itau_azul",
                category_name="compras",
                review_status="pendente",
                source="pluggy",
            )
        )
        session.commit()
        return PluggySyncSummary(status="ok", cards_processed=2, inserted_pending=1)

    async def failing_telegram(text: str) -> bool:
        return False

    monkeypatch.setattr(run_cron, "run_sync_and_reconcile", ok_sync)
    monkeypatch.setattr(run_cron, "send_telegram_message", failing_telegram)

    summary = await run_cron.run_jobs()

    assert summary.status == "ok"
    assert "pluggy_sync_summary status=ok cards=2 inserted_pending=1" in caplog.text
    assert "telegram=error" in caplog.text
    assert "secret-callmebot-user" not in caplog.text

    with Session(sync_engine) as session:
        rows = session.exec(select(Transaction)).all()
        assert len(rows) == 1
        assert rows[0].external_id == "new-1"
    sync_engine.dispose()


@pytest.mark.asyncio
async def test_run_hourly_sync_does_not_send_telegram_and_logs_summary(
    tmp_path: Path, monkeypatch, caplog
):
    """
    Garante que o job horário apenas sincroniza: não envia Telegram, registra
    `hourly_sync_run pluggy_sync_summary ...` e não vaza credenciais.
    """
    caplog.set_level(logging.INFO)
    sync_engine = _setup_sqlite_file(tmp_path, monkeypatch)

    async def ok_sync(session, **kwargs):
        return PluggySyncSummary(status="ok", cards_processed=2, inserted_pending=3)

    async def forbidden_telegram(text: str) -> bool:
        raise AssertionError("O job horário não deve enviar Telegram.")

    monkeypatch.setattr(run_cron, "run_sync_and_reconcile", ok_sync)
    monkeypatch.setattr(run_cron, "send_telegram_message", forbidden_telegram)

    summary = await run_cron.run_hourly_sync()

    assert summary.status == "ok"
    assert "hourly_sync_run pluggy_sync_summary status=ok cards=2 inserted_pending=3" in caplog.text
    assert "telegram=" not in caplog.text
    assert "secret-pluggy-client" not in caplog.text
    assert "secret-callmebot-user" not in caplog.text
    sync_engine.dispose()


@pytest.mark.asyncio
async def test_run_hourly_sync_handles_unexpected_failure_with_redaction(
    tmp_path: Path, monkeypatch, caplog
):
    """Garante que falhas inesperadas no job horário são logadas sem segredos e não propagam."""
    caplog.set_level(logging.INFO)
    sync_engine = _setup_sqlite_file(tmp_path, monkeypatch)

    async def failing_sync(session, **kwargs):
        raise RuntimeError("boom secret-pluggy-client")

    monkeypatch.setattr(run_cron, "run_sync_and_reconcile", failing_sync)

    summary = await run_cron.run_hourly_sync()

    assert summary.status == "error"
    assert "hourly_sync_run pluggy_sync_summary status=error cards=0" in caplog.text
    assert "secret-pluggy-client" not in caplog.text
    sync_engine.dispose()


def test_main_sync_only_flag_dispatches_hourly_job(monkeypatch):
    """Garante que `--sync-only` executa o job horário e o padrão executa o ciclo completo."""
    calls: list[str] = []

    async def fake_hourly():
        calls.append("hourly")
        return PluggySyncSummary(status="ok", cards_processed=2)

    async def fake_full():
        calls.append("full")
        return PluggySyncSummary(status="ok", cards_processed=2)

    monkeypatch.setattr(run_cron, "run_hourly_sync", fake_hourly)
    monkeypatch.setattr(run_cron, "run_jobs", fake_full)

    assert run_cron.main(["--sync-only"]) == 0
    assert run_cron.main([]) == 0
    assert calls == ["hourly", "full"]


def test_dockerfile_hourly_sync_cron_does_not_replace_07h_22h():
    """Valida que o Dockerfile agenda a sincronização horária `--sync-only` além do ciclo 07h/22h."""
    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    assert "30 * * * * root cd /app && /usr/local/bin/python -m src.scripts.run_cron --sync-only" in dockerfile


def test_dockerfile_cron_schedule_07h_22h_brt_and_entrypoint_env():
    """
    Valida no Dockerfile e entrypoint.sh:
    - agendamentos ativos exclusivamente às 07:00 BRT (`0 10 * * *`) e 22:00 BRT (`0 1 * * *`)
    - remoção dos horários antigos (`0 0 * * *` e `22 13 * * *`)
    - preservação de `env >> /etc/environment` em `entrypoint.sh`
    """
    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    assert "0 10 * * * root cd /app && /usr/local/bin/python -m src.scripts.run_cron" in dockerfile
    assert "0 1 * * * root cd /app && /usr/local/bin/python -m src.scripts.run_cron" in dockerfile
    assert "0 0 * * *" not in dockerfile
    assert "22 13 * * *" not in dockerfile

    entrypoint = Path("entrypoint.sh").read_text(encoding="utf-8")
    assert "env >> /etc/environment" in entrypoint
