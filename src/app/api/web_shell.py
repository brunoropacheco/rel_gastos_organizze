from __future__ import annotations

import json
from typing import Literal

SHARED_STYLES = """
  :root {
    --bg-canvas: #0F172A;
    --surface-card: #1E293B;
    --surface-inset: #141E33;
    --surface-muted: #172033;
    --border-default: #334155;
    --border-subtle: #263245;
    --ink-primary: #F8FAFC;
    --ink-secondary: #94A3B8;
    --ink-on-accent: #0F172A;
    --accent-primary: #38BDF8;
    --accent-hover: #0284C7;
    --accent-tint: #132B3E;
    --success-text: #4ADE80;
    --success-bg: #112B25;
    --warning-text: #FBBF24;
    --warning-bg: #2A2315;
    --danger-text: #F87171;
    --danger-bg: #2D1821;
    --card-santander-bg: #2D1720;
    --card-santander-text: #FCA5A5;
    --card-itau-bg: #14243D;
    --card-itau-text: #7DD3FC;
    --rounded-sm: 6px;
    --rounded-md: 10px;
    --rounded-lg: 14px;
    --rounded-full: 9999px;
    --sp-1: 4px;
    --sp-2: 8px;
    --sp-3: 12px;
    --sp-4: 16px;
    --sp-5: 20px;
    --sp-6: 24px;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }

  html, body {
    min-height: 100%;
    background: var(--bg-canvas);
    color: var(--ink-primary);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    line-height: 1.45;
    -webkit-font-smoothing: antialiased;
  }

  .app-shell {
    min-height: 100vh;
    width: 100%;
    max-width: 680px;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    background: var(--bg-canvas);
  }

  @media (min-width: 720px) {
    body {
      padding: 20px 16px;
      background: #090F1E;
    }
    .app-shell {
      min-height: calc(100vh - 40px);
      border: 1px solid var(--border-default);
      border-radius: var(--rounded-lg);
      overflow: hidden;
      box-shadow: 0 18px 44px rgba(0, 0, 0, 0.45);
    }
  }

  .top-nav {
    display: grid;
    grid-template-columns: 1fr 1fr;
    background: var(--surface-card);
    border-bottom: 1px solid var(--border-default);
    position: sticky;
    top: 0;
    z-index: 30;
  }

  .nav-tab {
    min-height: 48px;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    text-decoration: none;
    color: var(--ink-secondary);
    border-bottom: 2px solid transparent;
    font-size: 0.94rem;
    font-weight: 600;
    transition: background 0.15s, color 0.15s, border-color 0.15s;
  }

  .nav-tab:hover { color: var(--ink-primary); }

  .nav-tab.active {
    background: var(--accent-tint);
    color: var(--accent-primary);
    border-bottom-color: var(--accent-primary);
  }

  .nav-badge {
    background: var(--accent-primary);
    color: var(--ink-on-accent);
    font-size: 0.74rem;
    font-weight: 700;
    padding: 1px 7px;
    border-radius: var(--rounded-full);
    font-variant-numeric: tabular-nums;
  }

  .nav-badge.hidden { display: none; }

  .screen-body {
    flex: 1;
    padding: var(--sp-4);
    padding-bottom: 28px;
  }

  .screen-header { margin-bottom: var(--sp-4); }

  .screen-header h1 {
    font-size: 1.3rem;
    font-weight: 700;
    line-height: 1.25;
    margin-bottom: 4px;
  }

  .screen-header p {
    font-size: 0.88rem;
    color: var(--ink-secondary);
  }

  .feedback-banner {
    display: none;
    padding: 12px;
    border-radius: var(--rounded-md);
    font-size: 0.88rem;
    font-weight: 500;
    margin-bottom: var(--sp-3);
    border: 1px solid transparent;
  }

  .feedback-banner.success {
    display: block;
    background: var(--success-bg);
    color: var(--success-text);
    border-color: var(--success-text);
  }

  .feedback-banner.error {
    display: block;
    background: var(--danger-bg);
    color: var(--danger-text);
    border-color: var(--danger-text);
  }

  .unlock-card,
  .empty-state {
    background: var(--surface-inset);
    border: 1px solid var(--border-default);
    border-radius: var(--rounded-md);
    padding: 24px 18px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .empty-state {
    padding: 36px 20px;
    text-align: center;
    align-items: center;
    gap: 10px;
  }

  .empty-icon {
    width: 48px;
    height: 48px;
    border-radius: var(--rounded-full);
    background: var(--success-bg);
    color: var(--success-text);
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .unlock-card h2,
  .empty-state h2 {
    font-size: 1.05rem;
    font-weight: 700;
  }

  .unlock-card p,
  .empty-state p {
    font-size: 0.88rem;
    color: var(--ink-secondary);
  }

  .empty-state p { max-width: 300px; }

  .link-btn {
    margin-top: 6px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    text-decoration: none;
    background: transparent;
    border: 1px solid var(--border-default);
    color: var(--accent-primary);
    border-radius: var(--rounded-sm);
    padding: 10px 18px;
    min-height: 44px;
    font-size: 0.9rem;
    font-weight: 600;
  }

  .tx-list,
  .limits-list {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .tx-card {
    background: var(--surface-inset);
    border: 1px solid var(--border-default);
    border-radius: var(--rounded-md);
    padding: var(--sp-3);
    display: flex;
    flex-direction: column;
    gap: 10px;
    transition: opacity 0.15s, border-color 0.15s;
  }

  .tx-card.modified { border-color: var(--warning-text); }

  .tx-card.ignored {
    opacity: 0.55;
    border-color: var(--danger-text);
  }

  .tx-card.ignored .tx-desc,
  .tx-card.ignored .tx-amount {
    text-decoration: line-through;
  }

  .tx-meta-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .tx-pills {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }

  .pill {
    font-size: 0.72rem;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: var(--rounded-full);
    line-height: 1.3;
    white-space: nowrap;
  }

  .pill-santander { background: var(--card-santander-bg); color: var(--card-santander-text); }
  .pill-itau { background: var(--card-itau-bg); color: var(--card-itau-text); }
  .pill-installment {
    background: var(--surface-card);
    color: var(--ink-secondary);
    border: 1px solid var(--border-subtle);
    font-variant-numeric: tabular-nums;
  }
  .pill-refund { background: var(--success-bg); color: var(--success-text); }
  .pill-modified { background: var(--warning-bg); color: var(--warning-text); }

  .tx-date {
    font-size: 0.78rem;
    color: var(--ink-secondary);
    font-variant-numeric: tabular-nums;
  }

  .tx-amount {
    font-size: 1.05rem;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }

  .tx-amount.refund { color: var(--success-text); }

  .tx-desc {
    font-size: 0.96rem;
    font-weight: 600;
    color: var(--ink-primary);
    word-break: break-word;
  }

  .tx-controls {
    display: flex;
    align-items: stretch;
    gap: 8px;
  }

  .cat-select {
    flex: 1;
    min-width: 0;
    min-height: 44px;
    background: var(--bg-canvas);
    color: var(--ink-primary);
    border: 1px solid var(--border-default);
    border-radius: var(--rounded-sm);
    padding: 8px 10px;
    font-size: 16px;
    font-weight: 500;
    outline: none;
  }

  .cat-select:focus {
    border-color: var(--accent-primary);
    box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.25);
  }

  .cat-select:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  .btn-ignore {
    min-height: 44px;
    min-width: 84px;
    padding: 0 12px;
    background: var(--surface-muted);
    color: var(--ink-secondary);
    border: 1px solid var(--border-default);
    border-radius: var(--rounded-sm);
    font-size: 0.86rem;
    font-weight: 600;
    cursor: pointer;
    flex-shrink: 0;
    transition: all 0.15s;
  }

  .btn-ignore:hover { color: var(--ink-primary); border-color: var(--ink-secondary); }

  .btn-ignore.is-ignored {
    background: var(--danger-bg);
    color: var(--danger-text);
    border-color: var(--danger-text);
  }

  .skeleton-card {
    background: var(--surface-inset);
    border: 1px solid var(--border-subtle);
    border-radius: var(--rounded-md);
    padding: 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .skel-line {
    height: 14px;
    border-radius: 4px;
    background: linear-gradient(90deg, var(--surface-card) 25%, #26354d 50%, var(--surface-card) 75%);
    background-size: 200% 100%;
    animation: shimmer 1.4s infinite;
  }

  .skel-line.short { width: 42%; height: 12px; }
  .skel-line.med { width: 72%; }
  .skel-line.tall { height: 44px; width: 100%; }

  @keyframes shimmer {
    0% { background-position: 200% 0; }
    100% { background-position: -200% 0; }
  }

  .total-box {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: var(--sp-4);
    background: var(--accent-tint);
    border: 1px solid var(--accent-primary);
    border-radius: var(--rounded-md);
    margin-bottom: var(--sp-4);
  }

  .total-label { font-size: 0.95rem; font-weight: 600; }

  .total-value {
    font-size: 1.25rem;
    font-weight: 700;
    color: var(--accent-primary);
    font-variant-numeric: tabular-nums;
  }

  .limit-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 12px;
    background: var(--surface-inset);
    border: 1px solid var(--border-default);
    border-radius: var(--rounded-md);
  }

  .limit-row.invalid { border-color: var(--danger-text); }

  .limit-label {
    font-size: 0.92rem;
    font-weight: 500;
    word-break: break-word;
    flex: 1;
  }

  .limit-input-wrap {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
  }

  .currency-prefix {
    color: var(--ink-secondary);
    font-size: 0.88rem;
    font-weight: 600;
  }

  .limit-input {
    width: 124px;
    min-height: 44px;
    background: var(--bg-canvas);
    color: var(--ink-primary);
    border: 1px solid var(--border-default);
    border-radius: var(--rounded-sm);
    padding: 8px 10px;
    font-size: 16px;
    text-align: right;
    font-variant-numeric: tabular-nums;
    outline: none;
  }

  .limit-input:focus {
    border-color: var(--accent-primary);
    box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.25);
  }

  .sticky-footer {
    position: sticky;
    bottom: 0;
    background: var(--surface-card);
    border-top: 1px solid var(--border-default);
    padding: 12px 16px calc(14px + env(safe-area-inset-bottom, 0px));
    display: flex;
    flex-direction: column;
    gap: 10px;
    box-shadow: 0 -8px 24px rgba(0, 0, 0, 0.35);
    z-index: 30;
  }

  .sticky-footer.hidden { display: none; }

  .key-row {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .key-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 0.82rem;
    color: var(--ink-secondary);
  }

  .remember-label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    cursor: pointer;
    color: var(--ink-secondary);
    user-select: none;
  }

  .remember-label input[type="checkbox"] {
    width: 18px;
    height: 18px;
    accent-color: var(--accent-primary);
  }

  .key-input {
    width: 100%;
    min-height: 44px;
    background: var(--bg-canvas);
    color: var(--ink-primary);
    border: 1px solid var(--border-default);
    border-radius: var(--rounded-sm);
    padding: 8px 12px;
    font-size: 16px;
    outline: none;
  }

  .key-input:focus {
    border-color: var(--accent-primary);
    box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.25);
  }

  .key-input.invalid { border-color: var(--danger-text); }

  .footer-summary-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 0.85rem;
    color: var(--ink-secondary);
    font-variant-numeric: tabular-nums;
  }

  .footer-summary-row strong { color: var(--ink-primary); }

  .btn-primary {
    width: 100%;
    min-height: 48px;
    background: var(--accent-primary);
    color: var(--ink-on-accent);
    border: none;
    border-radius: var(--rounded-md);
    font-size: 1rem;
    font-weight: 700;
    cursor: pointer;
    transition: background 0.15s, opacity 0.15s;
  }

  .btn-primary:hover { background: var(--accent-hover); color: #FFFFFF; }
  .btn-primary:disabled { opacity: 0.6; cursor: not-allowed; }

  .btn-report {
    width: 100%;
    min-height: 44px;
    margin-bottom: var(--sp-3);
    background: transparent;
    color: var(--accent-primary);
    border: 1px solid var(--accent-primary);
    border-radius: var(--rounded-md);
    font-size: 0.94rem;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.15s, opacity 0.15s;
  }

  .btn-report:hover { background: var(--accent-tint); }
  .btn-report:disabled { opacity: 0.6; cursor: not-allowed; }
"""


def _render_nav(active_tab: Literal["revisao", "limites"]) -> str:
    """
    Renderiza a barra de abas fixa compartilhada entre `/revisao` e `/limites`.

    Args:
        active_tab: Aba atualmente ativa (`"revisao"` ou `"limites"`).

    Returns:
        Fragmento HTML da barra de navegação superior.
    """
    rev_cls = "nav-tab active" if active_tab == "revisao" else "nav-tab"
    lim_cls = "nav-tab active" if active_tab == "limites" else "nav-tab"
    rev_aria = ' aria-current="page"' if active_tab == "revisao" else ""
    lim_aria = ' aria-current="page"' if active_tab == "limites" else ""
    return f"""
    <nav class="top-nav" aria-label="Navegação principal">
      <a href="/revisao" id="tab-revisao" class="{rev_cls}"{rev_aria}>
        <span>Revisão</span>
        <span id="pending-badge" class="nav-badge hidden">0</span>
      </a>
      <a href="/limites" id="tab-limites" class="{lim_cls}"{lim_aria}>
        <span>Limites</span>
      </a>
    </nav>"""


def render_revisao_html() -> str:
    """
    Gera o documento HTML5 mobile-first da tela de Revisão de Gastos (`/revisao`).
    Nenhuma transação é embutida no HTML inicial; a fila é carregada via
    `GET /api/reviews/pending` autenticado com `X-API-Key`.

    Args:
        Nenhum.

    Returns:
        Documento HTML5 completo com tema dark-slate zero-CDN.
    """
    nav_html = _render_nav("revisao")
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Revisão de Gastos — Co-Piloto Financeiro</title>
  <style>{SHARED_STYLES}</style>
</head>
<body>
  <div class="app-shell">
    {nav_html}

    <main id="screen-body" class="screen-body">
      <div class="screen-header">
        <h1>Revisão de Gastos</h1>
        <p>Ajuste apenas o que precisar e toque em <strong>Salvar tudo</strong> no final.</p>
      </div>
      <button id="report-btn" class="btn-report" type="button">Gerar relatório no Telegram</button>
      <div id="feedback" class="feedback-banner" role="alert"></div>
      <div id="content-area"></div>
    </main>

    <footer id="sticky-footer" class="sticky-footer hidden">
      <div class="key-row">
        <div class="key-top">
          <label for="api-key-input">Chave de acesso</label>
          <label class="remember-label">
            <input type="checkbox" id="remember-key">
            Lembrar neste aparelho
          </label>
        </div>
        <input id="api-key-input" class="key-input" type="password" autocomplete="current-password" placeholder="Informe sua chave de acesso">
      </div>
      <div id="footer-summary" class="footer-summary-row"></div>
      <button id="save-all-btn" class="btn-primary" type="button">Salvar tudo</button>
    </footer>
  </div>

  <script>
    const STORAGE_KEY = 'copiloto_api_key';

    let categories = [];
    let transactions = [];
    let isLoading = false;
    let isSaving = false;
    let isUnlocked = false;
    let isSendingReport = false;

    const reportBtn = document.getElementById('report-btn');
    const contentArea = document.getElementById('content-area');
    const feedbackEl = document.getElementById('feedback');
    const stickyFooter = document.getElementById('sticky-footer');
    const footerSummary = document.getElementById('footer-summary');
    const saveAllBtn = document.getElementById('save-all-btn');
    const apiKeyInput = document.getElementById('api-key-input');
    const rememberKeyCheckbox = document.getElementById('remember-key');
    const pendingBadge = document.getElementById('pending-badge');

    function escapeHtml(value) {{
      return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }}

    function formatBRL(cents) {{
      const neg = cents < 0;
      const formatted = (Math.abs(cents) / 100).toLocaleString('pt-BR', {{
        style: 'currency',
        currency: 'BRL'
      }});
      return neg ? `-${{formatted}}` : formatted;
    }}

    function formatShortDate(isoStr) {{
      if (!isoStr) return '--/--';
      const parsed = new Date(isoStr);
      if (Number.isNaN(parsed.getTime())) return '--/--';
      // Ajusta para BRT (UTC-3) para exibição consistente da data da compra.
      const brtMs = parsed.getTime() - (3 * 60 * 60 * 1000);
      const d = new Date(brtMs);
      const day = String(d.getUTCDate()).padStart(2, '0');
      const month = String(d.getUTCMonth() + 1).padStart(2, '0');
      return `${{day}}/${{month}}`;
    }}

    function getSavedKey() {{
      try {{
        return localStorage.getItem(STORAGE_KEY) || '';
      }} catch (_err) {{
        return '';
      }}
    }}

    function syncStoredKey(key, shouldRemember) {{
      try {{
        if (shouldRemember && key) {{
          localStorage.setItem(STORAGE_KEY, key);
        }} else {{
          localStorage.removeItem(STORAGE_KEY);
        }}
      }} catch (_err) {{
        // Ignora indisponibilidade de storage privado.
      }}
    }}

    function showFeedback(message, type) {{
      if (!message) {{
        feedbackEl.className = 'feedback-banner';
        feedbackEl.textContent = '';
        return;
      }}
      feedbackEl.textContent = message;
      feedbackEl.className = `feedback-banner ${{type}}`;
    }}

    function updateBadge() {{
      const count = transactions.length;
      pendingBadge.textContent = String(count);
      pendingBadge.classList.toggle('hidden', count === 0);
    }}

    function renderSkeletons() {{
      return `<div class="tx-list">${{
        Array.from({{ length: 4 }}).map(() => `
          <div class="skeleton-card">
            <div class="skel-line short"></div>
            <div class="skel-line med"></div>
            <div class="skel-line tall"></div>
          </div>
        `).join('')
      }}</div>`;
    }}

    function renderUnlockScreen() {{
      stickyFooter.classList.add('hidden');
      const currentVal = escapeHtml(apiKeyInput.value);
      const checkedAttr = rememberKeyCheckbox.checked ? 'checked' : '';
      contentArea.innerHTML = `
        <form id="unlock-form" class="unlock-card">
          <h2>Informe sua chave de acesso para carregar a fila</h2>
          <p>Suas transações pendentes só são carregadas após validar a chave de acesso.</p>
          <div class="key-row">
            <div class="key-top">
              <label for="unlock-key-input">Chave de acesso</label>
              <label class="remember-label">
                <input type="checkbox" id="unlock-remember-key" ${{checkedAttr}}>
                Lembrar neste aparelho
              </label>
            </div>
            <input id="unlock-key-input" class="key-input" type="password" autocomplete="current-password" value="${{currentVal}}" placeholder="Informe sua chave de acesso" required>
          </div>
          <button id="unlock-btn" class="btn-primary" type="submit">Carregar fila</button>
        </form>
      `;

      const unlockForm = document.getElementById('unlock-form');
      const unlockInput = document.getElementById('unlock-key-input');
      const unlockRemember = document.getElementById('unlock-remember-key');

      unlockRemember.addEventListener('change', () => {{
        rememberKeyCheckbox.checked = unlockRemember.checked;
        if (!unlockRemember.checked) {{
          syncStoredKey('', false);
        }}
      }});

      unlockForm.addEventListener('submit', async (event) => {{
        event.preventDefault();
        const key = unlockInput.value.trim();
        apiKeyInput.value = key;
        rememberKeyCheckbox.checked = unlockRemember.checked;
        if (!key) {{
          unlockInput.classList.add('invalid');
          unlockInput.focus();
          showFeedback('Chave de acesso inválida. Verifique e tente novamente.', 'error');
          return;
        }}
        if (/[^\\x00-\\xFF]/.test(key)) {{
          unlockInput.classList.add('invalid');
          unlockInput.focus();
          showFeedback('Chave de acesso inválida. Verifique e tente novamente.', 'error');
          return;
        }}
        syncStoredKey(key, unlockRemember.checked);
        await loadPendingQueue(key);
      }});
    }}

    function updateFooterSummary() {{
      const toConfirm = transactions.filter((t) => !t.ignored).length;
      const toIgnore = transactions.filter((t) => t.ignored).length;
      const netCents = transactions
        .filter((t) => !t.ignored)
        .reduce((acc, t) => acc + t.amount_cents, 0);

      footerSummary.innerHTML = `
        <span><strong>${{toConfirm}} confirmar</strong>${{toIgnore ? ` · ${{toIgnore}} ignorar` : ''}}</span>
        <span>Líquido: <strong>${{formatBRL(netCents)}}</strong></span>
      `;
      saveAllBtn.textContent = isSaving ? 'Salvando...' : 'Salvar tudo';
      saveAllBtn.disabled = isSaving || isLoading;
    }}

    function renderQueue() {{
      updateBadge();

      if (isLoading) {{
        contentArea.innerHTML = renderSkeletons();
        stickyFooter.classList.remove('hidden');
        footerSummary.innerHTML = '<span>Carregando fila...</span>';
        saveAllBtn.textContent = 'Carregando...';
        saveAllBtn.disabled = true;
        return;
      }}

      if (!isUnlocked) {{
        renderUnlockScreen();
        return;
      }}

      if (transactions.length === 0) {{
        stickyFooter.classList.add('hidden');
        contentArea.innerHTML = `
          <div class="empty-state">
            <div class="empty-icon" aria-hidden="true">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>
            </div>
            <h2>Tudo revisado por hoje.</h2>
            <p>Os próximos gastos aparecem aqui após a próxima sincronização horária.</p>
            <a href="/limites" class="link-btn">Ver Limites</a>
          </div>
        `;
        return;
      }}

      const cardsHtml = transactions.map((tx) => {{
        const isRefund = tx.amount_cents < 0;
        const isModified = !tx.ignored && tx.selected !== tx.suggested_category;
        const cardCls = tx.ignored ? 'tx-card ignored' : (isModified ? 'tx-card modified' : 'tx-card');
        const cardPillCls = tx.card_key === 'santander_aa' ? 'pill-santander' : 'pill-itau';
        const showInstallment = tx.installment && tx.total_installments && tx.total_installments > 1;
        const optionsHtml = categories.map((cat) =>
          `<option value="${{escapeHtml(cat)}}" ${{tx.selected === cat ? 'selected' : ''}}>${{escapeHtml(cat)}}</option>`
        ).join('');

        return `
          <article class="${{cardCls}}" data-tx-id="${{tx.id}}">
            <div class="tx-meta-row">
              <div class="tx-pills">
                <span class="pill ${{cardPillCls}}">${{escapeHtml(tx.card_label)}}</span>
                <span class="tx-date">${{formatShortDate(tx.date)}}</span>
                ${{showInstallment ? `<span class="pill pill-installment">${{tx.installment}}/${{tx.total_installments}}</span>` : ''}}
                ${{isRefund ? '<span class="pill pill-refund">Estorno</span>' : ''}}
                ${{isModified ? '<span class="pill pill-modified">Alterada</span>' : ''}}
              </div>
              <span class="tx-amount ${{isRefund ? 'refund' : ''}}">${{formatBRL(tx.amount_cents)}}</span>
            </div>
            <div class="tx-desc">${{escapeHtml(tx.description)}}</div>
            <div class="tx-controls">
              <select class="cat-select" data-select-id="${{tx.id}}" aria-label="Categoria para ${{escapeHtml(tx.description)}}" ${{tx.ignored || isSaving ? 'disabled' : ''}}>
                ${{optionsHtml}}
              </select>
              <button type="button" class="btn-ignore ${{tx.ignored ? 'is-ignored' : ''}}" data-ignore-id="${{tx.id}}" ${{isSaving ? 'disabled' : ''}}>
                ${{tx.ignored ? 'Desfazer' : 'Ignorar'}}
              </button>
            </div>
          </article>
        `;
      }}).join('');

      contentArea.innerHTML = `<div class="tx-list">${{cardsHtml}}</div>`;
      stickyFooter.classList.remove('hidden');
      updateFooterSummary();

      contentArea.querySelectorAll('[data-select-id]').forEach((selectEl) => {{
        selectEl.addEventListener('change', (event) => {{
          const txId = Number(event.target.dataset.selectId);
          const item = transactions.find((t) => t.id === txId);
          if (item) {{
            item.selected = event.target.value;
            renderQueue();
          }}
        }});
      }});

      contentArea.querySelectorAll('[data-ignore-id]').forEach((btnEl) => {{
        btnEl.addEventListener('click', (event) => {{
          const txId = Number(event.target.dataset.ignoreId);
          const item = transactions.find((t) => t.id === txId);
          if (item) {{
            item.ignored = !item.ignored;
            renderQueue();
          }}
        }});
      }});
    }}

    async function loadPendingQueue(apiKey, preserveFeedback = false) {{
      if (!preserveFeedback) {{
        showFeedback('', '');
      }}
      isLoading = true;
      renderQueue();

      try {{
        const response = await fetch('/api/reviews/pending', {{
          method: 'GET',
          headers: {{ 'X-API-Key': apiKey }}
        }});

        if (response.status === 401 || response.status === 403) {{
          isUnlocked = false;
          isLoading = false;
          transactions = [];
          renderQueue();
          const unlockInput = document.getElementById('unlock-key-input');
          if (unlockInput) {{
            unlockInput.classList.add('invalid');
            unlockInput.focus();
          }}
          showFeedback('Chave de acesso inválida. Verifique e tente novamente.', 'error');
          return false;
        }}

        if (!response.ok) {{
          isLoading = false;
          renderQueue();
          showFeedback('Não foi possível carregar a fila. Tente novamente.', 'error');
          return false;
        }}

        const data = await response.json();
        categories = Array.isArray(data.categories) ? data.categories : [];
        transactions = (Array.isArray(data.items) ? data.items : []).map((item) => ({{
          ...item,
          selected: item.category_name || item.suggested_category || 'outros',
          ignored: false
        }}));
        isUnlocked = true;
        isLoading = false;
        apiKeyInput.classList.remove('invalid');
        renderQueue();
        return true;
      }} catch (_err) {{
        isLoading = false;
        renderQueue();
        showFeedback('Sem conexão com o servidor. Tente novamente.', 'error');
        return false;
      }}
    }}

    rememberKeyCheckbox.addEventListener('change', () => {{
      const key = apiKeyInput.value.trim();
      syncStoredKey(key, rememberKeyCheckbox.checked);
    }});

    apiKeyInput.addEventListener('input', () => {{
      apiKeyInput.classList.remove('invalid');
      if (rememberKeyCheckbox.checked) {{
        syncStoredKey(apiKeyInput.value.trim(), true);
      }}
    }});

    saveAllBtn.addEventListener('click', async () => {{
      if (isSaving || transactions.length === 0) return;

      const apiKey = apiKeyInput.value.trim();
      if (!apiKey || /[^\\x00-\\xFF]/.test(apiKey)) {{
        apiKeyInput.classList.add('invalid');
        apiKeyInput.focus();
        showFeedback('Chave de acesso inválida. Verifique e tente novamente.', 'error');
        return;
      }}

      syncStoredKey(apiKey, rememberKeyCheckbox.checked);
      showFeedback('', '');
      isSaving = true;
      renderQueue();

      const decisions = transactions.map((tx) => (
        tx.ignored
          ? {{ id: tx.id, action: 'ignore' }}
          : {{ id: tx.id, action: 'confirm', category_name: tx.selected }}
      ));

      try {{
        const response = await fetch('/api/reviews/batch', {{
          method: 'POST',
          headers: {{
            'Content-Type': 'application/json',
            'X-API-Key': apiKey
          }},
          body: JSON.stringify({{ decisions }})
        }});

        if (response.status === 401 || response.status === 403) {{
          isSaving = false;
          renderQueue();
          apiKeyInput.classList.add('invalid');
          apiKeyInput.focus();
          showFeedback('Chave de acesso inválida. Verifique e tente novamente.', 'error');
          return;
        }}

        if (!response.ok) {{
          const errData = await response.json().catch(() => ({{}}));
          isSaving = false;
          renderQueue();
          const detail = typeof errData.detail === 'string'
            ? errData.detail
            : 'Erro ao salvar revisão. Suas alterações continuam na tela.';
          showFeedback(detail, 'error');
          return;
        }}

        const result = await response.json();
        isSaving = false;
        const totalLabel = result.processed === 1 ? '1 lançamento salvo' : `${{result.processed}} lançamentos salvos`;
        const confLabel = result.confirmed === 1 ? '1 confirmado' : `${{result.confirmed}} confirmados`;
        const ignLabel = result.ignored === 1 ? '1 ignorado' : `${{result.ignored}} ignorados`;
        showFeedback(`${{totalLabel}} (${{confLabel}}, ${{ignLabel}}).`, 'success');

        await loadPendingQueue(apiKey, true);
      }} catch (_err) {{
        isSaving = false;
        renderQueue();
        showFeedback('Sem conexão com o servidor. Suas alterações continuam aqui — toque em Salvar tudo para tentar novamente.', 'error');
      }}
    }});

    reportBtn.addEventListener('click', async () => {{
      if (isSendingReport) return;

      const unlockInputEl = document.getElementById('unlock-key-input');
      const apiKey = apiKeyInput.value.trim()
        || (unlockInputEl ? unlockInputEl.value.trim() : '')
        || getSavedKey();
      if (!apiKey || /[^\\x00-\\xFF]/.test(apiKey)) {{
        showFeedback('Informe sua chave de acesso para gerar o relatório.', 'error');
        return;
      }}

      isSendingReport = true;
      reportBtn.disabled = true;
      reportBtn.textContent = 'Enviando relatório...';
      showFeedback('', '');

      try {{
        const response = await fetch('/api/reports/telegram', {{
          method: 'POST',
          headers: {{ 'X-API-Key': apiKey }}
        }});

        if (response.status === 401 || response.status === 403) {{
          showFeedback('Chave de acesso inválida. Verifique e tente novamente.', 'error');
          return;
        }}

        if (!response.ok) {{
          const errData = await response.json().catch(() => ({{}}));
          showFeedback(
            typeof errData.detail === 'string' ? errData.detail : 'Erro ao enviar o relatório.',
            'error'
          );
          return;
        }}

        showFeedback('Relatório enviado ao Telegram.', 'success');
      }} catch (_err) {{
        showFeedback('Sem conexão com o servidor. Tente novamente.', 'error');
      }} finally {{
        isSendingReport = false;
        reportBtn.disabled = false;
        reportBtn.textContent = 'Gerar relatório no Telegram';
      }}
    }});

    (function init() {{
      const savedKey = getSavedKey();
      if (savedKey) {{
        apiKeyInput.value = savedKey;
        rememberKeyCheckbox.checked = true;
        loadPendingQueue(savedKey);
      }} else {{
        rememberKeyCheckbox.checked = false;
        renderUnlockScreen();
      }}
    }})();
  </script>
</body>
</html>"""


def render_limits_html(initial_limits: dict[str, int]) -> str:
    """
    Gera o documento HTML5 mobile-first da tela de Limites Mensais (`/limites`)
    compartilhando o shell visual, barra de abas e chave em `localStorage` com `/revisao`.

    Args:
        initial_limits: Dicionário inicial com as 17 categorias e seus limites em centavos.

    Returns:
        Documento HTML5 completo integrado com `PUT /api/limits`.
    """
    nav_html = _render_nav("limites")
    initial_json = json.dumps(initial_limits, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Limites Mensais — Co-Piloto Financeiro</title>
  <style>{SHARED_STYLES}</style>
</head>
<body>
  <div class="app-shell">
    {nav_html}

    <form id="limits-form" novalidate style="display:flex; flex-direction:column; flex:1;">
      <main class="screen-body">
        <div class="screen-header">
          <h1>Limites Mensais por Categoria</h1>
          <p>Ajuste os tetos por categoria. A soma total atualiza automaticamente.</p>
        </div>

        <div id="feedback" class="feedback-banner" role="alert"></div>

        <div class="total-box">
          <span class="total-label">Soma Total Mensal</span>
          <span id="total-display" class="total-value">R$ 0,00</span>
        </div>

        <div id="categories-container" class="limits-list"></div>
      </main>

      <footer class="sticky-footer">
        <div class="key-row">
          <div class="key-top">
            <label for="api-key-input">Chave de acesso</label>
            <label class="remember-label">
              <input type="checkbox" id="remember-key">
              Lembrar neste aparelho
            </label>
          </div>
          <input id="api-key-input" class="key-input" type="password" autocomplete="current-password" placeholder="Informe sua chave de acesso para salvar">
        </div>
        <div class="footer-summary-row">
          <span>17 categorias</span>
          <span>Total: <strong id="footer-total-display">R$ 0,00</strong></span>
        </div>
        <button type="submit" id="save-btn" class="btn-primary">Salvar limites</button>
      </footer>
    </form>
  </div>

  <script>
    const STORAGE_KEY = 'copiloto_api_key';
    const INITIAL_LIMITS = {initial_json};

    const container = document.getElementById('categories-container');
    const totalDisplay = document.getElementById('total-display');
    const footerTotalDisplay = document.getElementById('footer-total-display');
    const form = document.getElementById('limits-form');
    const apiKeyInput = document.getElementById('api-key-input');
    const rememberKeyCheckbox = document.getElementById('remember-key');
    const saveBtn = document.getElementById('save-btn');
    const feedback = document.getElementById('feedback');

    function formatBRL(cents) {{
      return (cents / 100).toLocaleString('pt-BR', {{
        style: 'currency',
        currency: 'BRL'
      }});
    }}

    function parseStrictCents(rawValue) {{
      const cleaned = String(rawValue ?? '').trim().replace(',', '.');
      if (!cleaned || !/^-?\\d+(?:\\.\\d+)?$/.test(cleaned)) {{
        return null;
      }}
      const parsed = Number(cleaned);
      if (!Number.isFinite(parsed) || parsed < 0) {{
        return null;
      }}
      const cents = Math.round(parsed * 100);
      if (cents > 2147483647) {{
        return null;
      }}
      return cents;
    }}

    function recalculateTotal() {{
      const inputs = container.querySelectorAll('input[data-category]');
      let totalCents = 0;
      inputs.forEach((input) => {{
        const cents = parseStrictCents(input.value);
        if (cents !== null) {{
          totalCents += cents;
        }}
      }});
      const formatted = formatBRL(totalCents);
      totalDisplay.textContent = formatted;
      footerTotalDisplay.textContent = formatted;
    }}

    function showFeedback(message, type) {{
      if (!message) {{
        feedback.className = 'feedback-banner';
        feedback.textContent = '';
        return;
      }}
      feedback.textContent = message;
      feedback.className = `feedback-banner ${{type}}`;
    }}

    function syncStoredKey(key, shouldRemember) {{
      try {{
        if (shouldRemember && key) {{
          localStorage.setItem(STORAGE_KEY, key);
        }} else {{
          localStorage.removeItem(STORAGE_KEY);
        }}
      }} catch (_err) {{
        // Ignora indisponibilidade de storage privado.
      }}
    }}

    function renderCategories(limitsData) {{
      container.innerHTML = '';
      Object.entries(limitsData).forEach(([category, limitCents]) => {{
        const row = document.createElement('div');
        row.className = 'limit-row';
        row.dataset.rowCategory = category;

        const label = document.createElement('label');
        label.className = 'limit-label';
        label.setAttribute('for', `cat-${{category}}`);
        label.textContent = category;

        const wrapper = document.createElement('div');
        wrapper.className = 'limit-input-wrap';

        const prefix = document.createElement('span');
        prefix.className = 'currency-prefix';
        prefix.textContent = 'R$';

        const input = document.createElement('input');
        input.type = 'text';
        input.inputMode = 'decimal';
        input.className = 'limit-input';
        input.id = `cat-${{category}}`;
        input.dataset.category = category;
        input.value = (limitCents / 100).toFixed(2);
        input.addEventListener('input', () => {{
          row.classList.remove('invalid');
          recalculateTotal();
        }});

        wrapper.appendChild(prefix);
        wrapper.appendChild(input);
        row.appendChild(label);
        row.appendChild(wrapper);
        container.appendChild(row);
      }});
      recalculateTotal();
    }}

    rememberKeyCheckbox.addEventListener('change', () => {{
      syncStoredKey(apiKeyInput.value.trim(), rememberKeyCheckbox.checked);
    }});

    apiKeyInput.addEventListener('input', () => {{
      apiKeyInput.classList.remove('invalid');
      if (rememberKeyCheckbox.checked) {{
        syncStoredKey(apiKeyInput.value.trim(), true);
      }}
    }});

    form.addEventListener('submit', async (event) => {{
      event.preventDefault();
      showFeedback('', '');
      container.querySelectorAll('.limit-row.invalid').forEach((r) => r.classList.remove('invalid'));

      const inputs = container.querySelectorAll('input[data-category]');
      const payloadLimits = {{}};
      for (const input of inputs) {{
        const category = input.dataset.category;
        const cents = parseStrictCents(input.value);
        if (cents === null) {{
          const row = input.closest('.limit-row');
          if (row) row.classList.add('invalid');
          input.focus();
          showFeedback(`Valor inválido em "${{category}}".`, 'error');
          return;
        }}
        payloadLimits[category] = cents;
      }}

      const apiKey = apiKeyInput.value.trim();
      if (!apiKey || /[^\\x00-\\xFF]/.test(apiKey)) {{
        apiKeyInput.classList.add('invalid');
        apiKeyInput.focus();
        showFeedback('Chave de acesso inválida. Verifique e tente novamente.', 'error');
        return;
      }}

      syncStoredKey(apiKey, rememberKeyCheckbox.checked);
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
          apiKeyInput.classList.add('invalid');
          apiKeyInput.focus();
          showFeedback('Chave de acesso inválida. Verifique e tente novamente.', 'error');
          return;
        }}

        if (!response.ok) {{
          const errData = await response.json().catch(() => ({{}}));
          showFeedback(
            typeof errData.detail === 'string' ? errData.detail : 'Erro ao salvar limites.',
            'error'
          );
          return;
        }}

        const data = await response.json();
        renderCategories(data.limits);
        showFeedback('Limites salvos com sucesso!', 'success');
      }} catch (_err) {{
        showFeedback('Sem conexão com o servidor. Suas alterações continuam aqui — toque em Salvar limites para tentar novamente.', 'error');
      }} finally {{
        saveBtn.disabled = false;
        saveBtn.textContent = 'Salvar limites';
      }}
    }});

    (function init() {{
      try {{
        const savedKey = localStorage.getItem(STORAGE_KEY) || '';
        if (savedKey) {{
          apiKeyInput.value = savedKey;
          rememberKeyCheckbox.checked = true;
        }}
      }} catch (_err) {{
        // Ignora indisponibilidade de storage privado.
      }}
      renderCategories(INITIAL_LIMITS);
    }})();
  </script>
</body>
</html>"""
