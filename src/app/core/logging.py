import logging

THIRD_PARTY_LOGGERS: tuple[str, ...] = ("httpx", "httpcore")


def configure_third_party_loggers(level: int = logging.WARNING) -> None:
    """
    Rebaixa loggers HTTP de terceiros (`httpx` e `httpcore`) para `WARNING`,
    impedindo o registro de URLs com `CALLMEBOT_USER`, `itemId` e texto do
    relatório financeiro em logs `INFO` de produção.

    Args:
        level: Nível mínimo de log desejado (padrão: `logging.WARNING`).

    Returns:
        None.
    """
    for logger_name in THIRD_PARTY_LOGGERS:
        logging.getLogger(logger_name).setLevel(level)
