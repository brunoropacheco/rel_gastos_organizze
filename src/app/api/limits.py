import json
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session
from src.app.core.security import verify_webhook_api_key
from src.app.db.session import get_session
from src.app.schemas.limit import LimitsResponse, LimitsUpdateRequest
from src.app.services.intel_service import (
    get_monthly_limits_sync,
    upsert_monthly_limits_sync,
)

router = APIRouter(tags=["Limits"])


@router.get("/api/limits", response_model=LimitsResponse)
def read_limits(session: Session = Depends(get_session)) -> LimitsResponse:
    """
    Retorna os limites mensais atuais das 17 categorias (em centavos) e a soma total.

    Args:
        session (Session): Sessão do banco de dados injetada pelo FastAPI.

    Returns:
        LimitsResponse: Objeto contendo o dicionário de limites e a soma total em centavos.
    """
    limits = get_monthly_limits_sync(session)
    total_cents = sum((v or 0) for v in limits.values())
    return LimitsResponse(status="success", limits=limits, total_cents=total_cents)


@router.put(
    "/api/limits",
    response_model=LimitsResponse,
    dependencies=[Depends(verify_webhook_api_key)],
)
def update_limits(
    payload: LimitsUpdateRequest,
    session: Session = Depends(get_session),
) -> LimitsResponse:
    """
    Atualiza os limites mensais das categorias existentes no banco de dados PostgreSQL.
    Protegido pela chave WEBHOOK_API_KEY via header X-API-Key.

    Args:
        payload (LimitsUpdateRequest): Novos valores de limites em centavos por categoria.
        session (Session): Sessão do banco de dados injetada pelo FastAPI.

    Returns:
        LimitsResponse: Objeto contendo os limites atualizados e a nova soma total em centavos.
    """
    try:
        updated_limits = upsert_monthly_limits_sync(session, payload.limits)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao salvar limites no banco de dados.",
        ) from exc

    total_cents = sum((v or 0) for v in updated_limits.values())
    return LimitsResponse(status="success", limits=updated_limits, total_cents=total_cents)


def _render_limits_html(initial_limits: dict[str, int]) -> str:
    """
    Gera o HTML completo da página de configuração de limites mensais (/limites).

    Args:
        initial_limits (dict[str, int]): Dicionário inicial de categorias e limites em centavos.

    Returns:
        str: Documento HTML5 completo com cálculo dinâmico de soma e integração com PUT /api/limits.
    """
    initial_json = json.dumps(initial_limits, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Configurar Limites Mensais — Organizze</title>
    <style>
        :root {{
            --bg: #0f172a;
            --card: #1e293b;
            --border: #334155;
            --text: #f8fafc;
            --muted: #94a3b8;
            --accent: #38bdf8;
            --accent-hover: #0284c7;
            --success-bg: rgba(34, 197, 94, 0.15);
            --success-text: #4ade80;
            --error-bg: rgba(239, 68, 68, 0.15);
            --error-text: #f87171;
        }}
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: var(--bg);
            color: var(--text);
            padding: 24px 16px 48px;
            line-height: 1.5;
        }}
        .container {{
            max-width: 680px;
            margin: 0 auto;
            background: var(--card);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 24px;
            box-shadow: 0 10px 25px rgba(0, 0, 0, 0.35);
        }}
        h1 {{
            font-size: 1.4rem;
            margin-bottom: 6px;
        }}
        p.subtitle {{
            color: var(--muted);
            font-size: 0.92rem;
            margin-bottom: 20px;
        }}
        .categories-list {{
            display: flex;
            flex-direction: column;
            gap: 10px;
            margin-bottom: 24px;
        }}
        .category-row {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 10px 12px;
            background: rgba(15, 23, 42, 0.55);
            border: 1px solid var(--border);
            border-radius: 8px;
            gap: 12px;
        }}
        .category-label {{
            font-weight: 500;
            font-size: 0.95rem;
            word-break: break-word;
        }}
        .input-wrapper {{
            display: flex;
            align-items: center;
            gap: 6px;
            flex-shrink: 0;
        }}
        .currency-prefix {{
            color: var(--muted);
            font-size: 0.9rem;
            font-weight: 600;
        }}
        input[type="number"], input[type="password"] {{
            background: var(--bg);
            color: var(--text);
            border: 1px solid var(--border);
            border-radius: 6px;
            padding: 8px 10px;
            font-size: 0.95rem;
            outline: none;
            transition: border-color 0.15s;
        }}
        input[type="number"] {{
            width: 135px;
            text-align: right;
            font-variant-numeric: tabular-nums;
        }}
        input[type="number"]:focus, input[type="password"]:focus {{
            border-color: var(--accent);
        }}
        .total-box {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 16px;
            background: rgba(56, 189, 248, 0.1);
            border: 1px solid var(--accent);
            border-radius: 10px;
            margin-bottom: 20px;
        }}
        .total-label {{
            font-size: 1.05rem;
            font-weight: 600;
        }}
        .total-value {{
            font-size: 1.35rem;
            font-weight: 700;
            color: var(--accent);
            font-variant-numeric: tabular-nums;
        }}
        .auth-section {{
            display: flex;
            flex-direction: column;
            gap: 12px;
            padding-top: 12px;
            border-top: 1px solid var(--border);
        }}
        .auth-row {{
            display: flex;
            flex-direction: column;
            gap: 6px;
        }}
        .auth-row label {{
            font-size: 0.88rem;
            color: var(--muted);
        }}
        input[type="password"] {{
            width: 100%;
        }}
        button#save-btn {{
            background: var(--accent);
            color: #0f172a;
            font-weight: 700;
            font-size: 1rem;
            padding: 12px 18px;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            transition: background 0.15s, opacity 0.15s;
        }}
        button#save-btn:hover {{
            background: var(--accent-hover);
            color: #fff;
        }}
        button#save-btn:disabled {{
            opacity: 0.6;
            cursor: not-allowed;
        }}
        #feedback {{
            display: none;
            padding: 12px;
            border-radius: 8px;
            font-size: 0.92rem;
            font-weight: 500;
            margin-top: 8px;
        }}
        #feedback.success {{
            display: block;
            background: var(--success-bg);
            color: var(--success-text);
            border: 1px solid var(--success-text);
        }}
        #feedback.error {{
            display: block;
            background: var(--error-bg);
            color: var(--error-text);
            border: 1px solid var(--error-text);
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Limites Mensais por Categoria</h1>
        <p class="subtitle">Ajuste os valores mensais (em R$). A soma total no final é recalculada automaticamente.</p>

        <form id="limits-form">
            <div id="categories-container" class="categories-list"></div>

            <div class="total-box">
                <span class="total-label">Soma Total Mensal</span>
                <span id="total-display" class="total-value">R$ 0,00</span>
            </div>

            <div class="auth-section">
                <div class="auth-row">
                    <label for="api-key-input">Chave de API (WEBHOOK_API_KEY):</label>
                    <input type="password" id="api-key-input" placeholder="Informe sua WEBHOOK_API_KEY para salvar" required>
                </div>
                <button type="submit" id="save-btn">Salvar Limites</button>
                <div id="feedback" role="alert"></div>
            </div>
        </form>
    </div>

    <script>
        const INITIAL_LIMITS = {initial_json};
        const container = document.getElementById('categories-container');
        const totalDisplay = document.getElementById('total-display');
        const form = document.getElementById('limits-form');
        const apiKeyInput = document.getElementById('api-key-input');
        const saveBtn = document.getElementById('save-btn');
        const feedback = document.getElementById('feedback');

        function formatBRL(cents) {{
            const reais = (cents / 100);
            return reais.toLocaleString('pt-BR', {{ style: 'currency', currency: 'BRL' }});
        }}

        function parseInputToCents(inputValue) {{
            const parsed = parseFloat(String(inputValue).replace(',', '.'));
            if (!Number.isFinite(parsed) || parsed < 0 || Math.round(parsed * 100) > 2147483647) {{
                return 0;
            }}
            return Math.round(parsed * 100);
        }}

        function recalculateTotal() {{
            const inputs = container.querySelectorAll('input[data-category]');
            let totalCents = 0;
            inputs.forEach((input) => {{
                totalCents += parseInputToCents(input.value);
            }});
            totalDisplay.textContent = formatBRL(totalCents);
        }}

        function renderCategories(limitsData) {{
            container.innerHTML = '';
            Object.entries(limitsData).forEach(([category, limitCents]) => {{
                const row = document.createElement('div');
                row.className = 'category-row';

                const label = document.createElement('label');
                label.className = 'category-label';
                label.setAttribute('for', `cat-${{category}}`);
                label.textContent = category;

                const wrapper = document.createElement('div');
                wrapper.className = 'input-wrapper';

                const prefix = document.createElement('span');
                prefix.className = 'currency-prefix';
                prefix.textContent = 'R$';

                const input = document.createElement('input');
                input.type = 'number';
                input.step = '0.01';
                input.min = '0';
                input.max = '21474836.47';
                input.id = `cat-${{category}}`;
                input.dataset.category = category;
                input.value = (limitCents / 100).toFixed(2);
                input.addEventListener('input', recalculateTotal);

                wrapper.appendChild(prefix);
                wrapper.appendChild(input);
                row.appendChild(label);
                row.appendChild(wrapper);
                container.appendChild(row);
            }});
            recalculateTotal();
        }}

        function showFeedback(message, type) {{
            feedback.textContent = message;
            feedback.className = type;
        }}

        form.addEventListener('submit', async (event) => {{
            event.preventDefault();
            feedback.className = '';
            feedback.textContent = '';

            const apiKey = apiKeyInput.value.trim();
            if (!apiKey) {{
                showFeedback('Por favor, informe a WEBHOOK_API_KEY.', 'error');
                return;
            }}
            if (/[^\\x00-\\xFF]/.test(apiKey)) {{
                showFeedback('A chave de API contém caracteres inválidos.', 'error');
                return;
            }}

            const inputs = container.querySelectorAll('input[data-category]');
            const payloadLimits = {{}};
            for (const input of inputs) {{
                const rawVal = parseFloat(String(input.value).replace(',', '.'));
                const cents = Math.round(rawVal * 100);
                if (!Number.isFinite(rawVal) || rawVal < 0 || cents > 2147483647) {{
                    showFeedback(`Valor inválido na categoria "${{input.dataset.category}}".`, 'error');
                    return;
                }}
                payloadLimits[input.dataset.category] = cents;
            }}

            saveBtn.disabled = true;
            saveBtn.textContent = 'Salvando...';

            try {{
                const response = await fetch('/api/limits', {{
                    method: 'PUT',
                    headers: {{
                        'Content-Type': 'application/json',
                        'X-API-Key': apiKey
                    }},
                    body: JSON.stringify({{ limits: payloadLimits }})
                }});

                if (response.status === 401 || response.status === 403) {{
                    showFeedback('Chave de API inválida (Não autorizado). Verifique sua WEBHOOK_API_KEY.', 'error');
                    return;
                }}

                if (!response.ok) {{
                    const errData = await response.json().catch(() => ({{}}));
                    showFeedback(errData.detail ? JSON.stringify(errData.detail) : 'Erro ao salvar limites.', 'error');
                    return;
                }}

                const data = await response.json();
                renderCategories(data.limits);
                showFeedback('Limites salvos com sucesso no banco de dados!', 'success');
            }} catch (err) {{
                showFeedback('Falha de conexão com o servidor.', 'error');
            }} finally {{
                saveBtn.disabled = false;
                saveBtn.textContent = 'Salvar Limites';
            }}
        }});

        renderCategories(INITIAL_LIMITS);
    </script>
</body>
</html>"""


@router.get("/limites", response_class=HTMLResponse)
def limits_page(session: Session = Depends(get_session)) -> HTMLResponse:
    """
    Renderiza a página web (/limites) para configuração dos limites mensais por categoria,
    com soma em tempo real e botão para salvar no banco de dados.

    Args:
        session (Session): Sessão do banco de dados injetada pelo FastAPI.

    Returns:
        HTMLResponse: Página HTML interativa com os limites atuais carregados.
    """
    current_limits = get_monthly_limits_sync(session)
    return HTMLResponse(content=_render_limits_html(current_limits))
