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
    --projected-bg: #132B3E;
    --projected-text: #7DD3FC;
    --projected-border: #1E4A6B;
    --status-confirmed-bg: #112B25;
    --status-confirmed-text: #4ADE80;
    --status-confirmed-border: #1F5143;
    --status-ignored-bg: #2D1821;
    --status-ignored-text: #F87171;
    --status-ignored-border: #5A2A3B;
    --segmented-track: #0F172A;
    --segmented-active-bg: #132B3E;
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
    grid-template-columns: 1fr 1fr 1fr;
    background: var(--surface-card);
    border-bottom: 1px solid var(--border-default);
    position: sticky;
    top: 0;
    z-index: 30;
  }

  .nav-tab {
    min-height: 48px;
    padding: 0 6px;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    text-decoration: none;
    color: var(--ink-secondary);
    border-bottom: 2px solid transparent;
    font-size: 0.86rem;
    font-weight: 600;
    line-height: 1.2;
    white-space: nowrap;
    transition: background 0.15s, color 0.15s, border-color 0.15s;
  }

  @media (min-width: 420px) {
    .nav-tab {
      font-size: 0.94rem;
      gap: 8px;
    }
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
    font-size: 0.72rem;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: var(--rounded-full);
    font-variant-numeric: tabular-nums;
  }

  .nav-badge.hidden { display: none; }

  .screen-body {
    flex: 1;
    padding: var(--sp-4);
    padding-bottom: calc(28px + env(safe-area-inset-bottom, 0px));
  }

  .screen-header { margin-bottom: var(--sp-4); }

  .screen-header-row {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 8px;
  }

  .btn-link-subtle {
    background: transparent;
    border: 1px solid var(--border-default);
    color: var(--ink-secondary);
    border-radius: var(--rounded-sm);
    padding: 6px 10px;
    min-height: 36px;
    font-size: 0.78rem;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
    flex-shrink: 0;
    transition: color 0.15s, border-color 0.15s;
  }

  .btn-link-subtle:hover { color: var(--ink-primary); border-color: var(--ink-secondary); }
  .btn-link-subtle.hidden { display: none; }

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

  .hidden { display: none !important; }

  .filter-panel {
    background: var(--surface-card);
    border: 1px solid var(--border-default);
    border-radius: var(--rounded-md);
    padding: var(--sp-3);
    margin-bottom: var(--sp-3);
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
  }

  .search-wrap {
    position: relative;
    display: flex;
    align-items: center;
  }

  .search-input {
    width: 100%;
    min-height: 44px;
    background: var(--bg-canvas);
    color: var(--ink-primary);
    border: 1px solid var(--border-default);
    border-radius: var(--rounded-sm);
    padding: 8px 40px 8px 12px;
    font-size: 16px;
    outline: none;
  }

  .search-input::placeholder { color: var(--ink-secondary); }

  .search-input:focus {
    border-color: var(--accent-primary);
    box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.25);
  }

  .btn-clear-search {
    position: absolute;
    right: 4px;
    width: 36px;
    height: 36px;
    border: none;
    background: transparent;
    color: var(--ink-secondary);
    font-size: 1.25rem;
    line-height: 1;
    cursor: pointer;
    border-radius: var(--rounded-sm);
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .btn-clear-search:hover { color: var(--ink-primary); }

  .filter-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--sp-2);
  }

  .filter-field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
  }

  .filter-label {
    font-size: 0.76rem;
    font-weight: 600;
    line-height: 1.2;
    color: var(--ink-secondary);
  }

  .filter-select {
    width: 100%;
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

  .filter-select:focus {
    border-color: var(--accent-primary);
    box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.25);
  }

  .segmented-status {
    display: grid;
    grid-template-columns: 1.25fr 1fr 0.9fr;
    gap: 4px;
    background: var(--segmented-track);
    border: 1px solid var(--border-default);
    border-radius: var(--rounded-sm);
    padding: 3px;
    min-height: 44px;
  }

  .seg-btn {
    min-height: 38px;
    border: 1px solid transparent;
    border-radius: 4px;
    background: transparent;
    color: var(--ink-secondary);
    font-size: 0.78rem;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
    padding: 0 4px;
    transition: background 0.15s, color 0.15s, border-color 0.15s;
  }

  @media (min-width: 400px) {
    .seg-btn { font-size: 0.83rem; }
  }

  .seg-btn[aria-pressed="true"] {
    background: var(--segmented-active-bg);
    border-color: var(--accent-primary);
    color: var(--accent-primary);
  }

  .seg-btn:focus-visible {
    outline: none;
    box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.25);
  }

  .results-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    min-height: 36px;
    margin: 10px 0 10px;
  }

  .filtered-total-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 12px;
    background: var(--accent-tint);
    border: 1px solid var(--accent-primary);
    border-radius: var(--rounded-md);
    margin-bottom: 4px;
  }

  .filtered-total-label {
    font-size: 0.86rem;
    font-weight: 600;
    color: var(--ink-primary);
  }

  .filtered-total-value {
    font-size: 1.12rem;
    font-weight: 700;
    color: var(--accent-primary);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }

  .filtered-total-value.refund { color: var(--success-text); }

  .results-count {
    font-size: 0.85rem;
    color: var(--ink-secondary);
    font-variant-numeric: tabular-nums;
  }

  .btn-clear-filters {
    background: transparent;
    border: none;
    color: var(--accent-primary);
    font-size: 0.84rem;
    font-weight: 600;
    cursor: pointer;
    padding: 6px 4px;
    min-height: 36px;
  }

  .btn-clear-filters:hover { text-decoration: underline; }

  .pill-projected,
  .pill-next-invoice {
    background: var(--projected-bg);
    color: var(--projected-text);
    border: 1px solid var(--projected-border);
  }

  .pill-status-confirmed {
    background: var(--status-confirmed-bg);
    color: var(--status-confirmed-text);
    border: 1px solid var(--status-confirmed-border);
  }

  .pill-status-ignored {
    background: var(--status-ignored-bg);
    color: var(--status-ignored-text);
    border: 1px solid var(--status-ignored-border);
  }

  .tx-card.status-ignored {
    border-color: var(--status-ignored-border);
    border-left: 3px solid var(--danger-text);
  }

  .tx-card.status-ignored .tx-amount {
    color: var(--ink-secondary);
    text-decoration: line-through;
  }

  .tx-card.status-ignored .tx-desc { opacity: 0.82; }

  .tx-card.status-ignored .tx-controls,
  .tx-card.status-ignored .tx-dirty-actions { opacity: 1; }

  .tx-card.is-saving .cat-select,
  .tx-card.is-saving button {
    opacity: 0.65;
    cursor: wait;
  }

  .tx-hint {
    font-size: 0.75rem;
    font-weight: 400;
    line-height: 1.3;
    color: var(--ink-secondary);
    margin-top: -4px;
  }

  .tx-dirty-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .btn-save-inline {
    flex: 1;
    min-height: 44px;
    padding: 0 14px;
    background: var(--accent-primary);
    color: var(--ink-on-accent);
    border: none;
    border-radius: var(--rounded-sm);
    font-size: 0.88rem;
    font-weight: 700;
    cursor: pointer;
    transition: background 0.15s, opacity 0.15s;
  }

  .btn-save-inline:hover { background: var(--accent-hover); color: #FFFFFF; }
  .btn-save-inline:disabled { opacity: 0.65; cursor: wait; }

  .btn-restore {
    min-height: 44px;
    min-width: 92px;
    padding: 0 12px;
    background: var(--status-confirmed-bg);
    color: var(--success-text);
    border: 1px solid var(--status-confirmed-border);
    border-radius: var(--rounded-sm);
    font-size: 0.86rem;
    font-weight: 600;
    cursor: pointer;
    flex-shrink: 0;
    transition: border-color 0.15s, opacity 0.15s;
  }

  .btn-restore:hover { border-color: var(--success-text); }
  .btn-restore:disabled { opacity: 0.65; cursor: wait; }
  .btn-restore.flex-grow { flex: 1; }

  .btn-load-more {
    width: 100%;
    min-height: 44px;
    margin-top: 12px;
    background: var(--surface-card);
    color: var(--accent-primary);
    border: 1px solid var(--border-default);
    border-radius: var(--rounded-md);
    font-size: 0.92rem;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.15s, opacity 0.15s;
  }

  .btn-load-more:hover { background: var(--accent-tint); }
  .btn-load-more:disabled { opacity: 0.6; cursor: not-allowed; }
"""


def render_top_nav(active_tab: Literal["revisao", "transacoes", "limites"]) -> str:
    """
    Renderiza a barra de abas fixa em 3 colunas compartilhada entre `/revisao`,
    `/transacoes` e `/limites`.

    Args:
        active_tab: Aba atualmente ativa (`"revisao"`, `"transacoes"` ou `"limites"`).

    Returns:
        Fragmento HTML da barra de navegação superior.
    """
    rev_cls = "nav-tab active" if active_tab == "revisao" else "nav-tab"
    tx_cls = "nav-tab active" if active_tab == "transacoes" else "nav-tab"
    lim_cls = "nav-tab active" if active_tab == "limites" else "nav-tab"
    rev_aria = ' aria-current="page"' if active_tab == "revisao" else ""
    tx_aria = ' aria-current="page"' if active_tab == "transacoes" else ""
    lim_aria = ' aria-current="page"' if active_tab == "limites" else ""
    return f"""
    <nav class="top-nav" aria-label="Navegação principal">
      <a href="/revisao" id="tab-revisao" class="{rev_cls}"{rev_aria}>
        <span>Revisão</span>
        <span id="pending-badge" class="nav-badge hidden">0</span>
      </a>
      <a href="/transacoes" id="tab-transacoes" class="{tx_cls}"{tx_aria}>
        <span>Transações</span>
      </a>
      <a href="/limites" id="tab-limites" class="{lim_cls}"{lim_aria}>
        <span>Limites</span>
      </a>
    </nav>"""


_render_nav = render_top_nav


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
    let currentCycleMonth = '';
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

    function extractInvoiceMonth(tx) {{
      if (tx && typeof tx.invoice_month === 'string' && /^\\d{{4}}-\\d{{2}}$/.test(tx.invoice_month)) {{
        return tx.invoice_month;
      }}
      if (tx && typeof tx.invoice_date === 'string' && /^\\d{{4}}-\\d{{2}}/.test(tx.invoice_date)) {{
        return tx.invoice_date.slice(0, 7);
      }}
      return '';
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
        const invoiceMonth = extractInvoiceMonth(tx);
        const dateMeta = invoiceMonth
          ? `${{formatShortDate(tx.date)}} · Fat. ${{escapeHtml(invoiceMonth)}}`
          : formatShortDate(tx.date);
        const isNextInvoice = Boolean(invoiceMonth && currentCycleMonth && invoiceMonth > currentCycleMonth);
        const optionsHtml = categories.map((cat) =>
          `<option value="${{escapeHtml(cat)}}" ${{tx.selected === cat ? 'selected' : ''}}>${{escapeHtml(cat)}}</option>`
        ).join('');

        return `
          <article class="${{cardCls}}" data-tx-id="${{tx.id}}">
            <div class="tx-meta-row">
              <div class="tx-pills">
                <span class="pill ${{cardPillCls}}">${{escapeHtml(tx.card_label)}}</span>
                <span class="tx-date">${{dateMeta}}</span>
                ${{isNextInvoice ? `<span class="pill pill-next-invoice" title="Entra na próxima fatura (${{escapeHtml(invoiceMonth)}})">Próx. fatura</span>` : ''}}
                ${{showInstallment ? `<span class="pill pill-installment">${{tx.installment}}/${{tx.total_installments}}</span>` : ''}}
                ${{tx.is_projected ? '<span class="pill pill-projected">Projetada</span>' : ''}}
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
        currentCycleMonth = typeof data.current_cycle_month === 'string' ? data.current_cycle_month : '';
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



def render_transacoes_html() -> str:
    """
    Gera o documento HTML5 mobile-first da tela de Histórico de Transações (`/transacoes`)
    com filtros combináveis (`AND`), paginação incremental e edição retroativa inline
    de categoria e status (`confirmada ↔ ignorada`). Nenhuma transação é embutida no
    HTML inicial; leitura e edição são autenticadas via `X-API-Key`.

    Args:
        Nenhum.

    Returns:
        Documento HTML5 completo com tema dark-slate zero-CDN integrado à barra de 3 abas.
    """
    nav_html = render_top_nav("transacoes")
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Transações — Co-Piloto Financeiro</title>
  <style>{SHARED_STYLES}</style>
</head>
<body>
  <div class="app-shell">
    {nav_html}

    <main id="screen-body" class="screen-body">
      <div class="screen-header">
        <div class="screen-header-row">
          <div>
            <h1>Transações</h1>
            <p>Consulte lançamentos revisados e corrija categoria ou status quando precisar.</p>
          </div>
          <button id="change-key-btn" class="btn-link-subtle hidden" type="button">Trocar chave</button>
        </div>
      </div>

      <div id="feedback" class="feedback-banner" role="alert"></div>

      <div id="unlock-area"></div>

      <section id="workspace-area" class="hidden" aria-label="Consulta de transações revisadas">
        <div id="filter-panel" class="filter-panel">
          <div class="search-wrap">
            <input
              id="search-input"
              class="search-input"
              type="search"
              placeholder="Buscar estabelecimento..."
              aria-label="Buscar por nome ou descrição"
              autocomplete="off"
            >
            <button
              id="clear-search-btn"
              class="btn-clear-search hidden"
              type="button"
              aria-label="Limpar busca"
            >&times;</button>
          </div>

          <div class="filter-grid">
            <div class="filter-field">
              <label class="filter-label" for="filter-invoice">Fatura</label>
              <select id="filter-invoice" class="filter-select" aria-label="Fatura">
                <option value="all">Todas as faturas</option>
              </select>
            </div>
            <div class="filter-field">
              <label class="filter-label" for="filter-card">Cartão</label>
              <select id="filter-card" class="filter-select" aria-label="Cartão">
                <option value="all">Todos os cartões</option>
              </select>
            </div>
          </div>

          <div class="filter-field">
            <label class="filter-label" for="filter-category">Categoria</label>
            <select id="filter-category" class="filter-select" aria-label="Categoria">
              <option value="all">Todas as categorias</option>
            </select>
          </div>

          <div class="segmented-status" role="group" aria-label="Filtro por status revisado">
            <button type="button" class="seg-btn" data-status-filter="all" aria-pressed="true">Todas revisadas</button>
            <button type="button" class="seg-btn" data-status-filter="confirmada" aria-pressed="false">Confirmadas</button>
            <button type="button" class="seg-btn" data-status-filter="ignorada" aria-pressed="false">Ignoradas</button>
          </div>
        </div>

        <div id="filtered-total-bar" class="filtered-total-bar" aria-live="polite">
          <span id="filtered-total-label" class="filtered-total-label">Total confirmado</span>
          <span id="filtered-total-value" class="filtered-total-value">R$ 0,00</span>
        </div>

        <div id="results-bar" class="results-bar" aria-live="polite">
          <span id="results-count" class="results-count"></span>
          <button id="clear-filters-btn" class="btn-clear-filters hidden" type="button">Limpar filtros</button>
        </div>

        <div id="list-area"></div>

        <button id="load-more-btn" class="btn-load-more hidden" type="button">Carregar mais transações</button>
      </section>
    </main>
  </div>

  <script>
    const STORAGE_KEY = 'copiloto_api_key';
    const PAGE_LIMIT = 50;
    const MONTH_NAMES_PT = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez'];

    let activeApiKey = '';
    let rememberKey = false;
    let isUnlocked = false;
    let isLoadingList = false;
    let isLoadingMore = false;
    let hasAnyReviewed = false;
    let hasMore = false;
    let totalCount = 0;
    let totalAmountCents = 0;
    let currentOffset = 0;
    let requestSeq = 0;
    let searchDebounceTimer = null;

    let categories = [];
    let cards = [];
    let availableInvoices = [];
    let currentCycleMonth = '';
    let defaultInvoiceValue = 'all';
    let items = [];

    const filterState = {{
      q: '',
      invoice_month: '',
      card_key: 'all',
      category: 'all',
      review_status: 'all'
    }};

    const savingIds = new Set();
    const recentlySavedIds = new Set();
    const recentlySavedTimers = new Map();

    const feedbackEl = document.getElementById('feedback');
    const unlockArea = document.getElementById('unlock-area');
    const workspaceArea = document.getElementById('workspace-area');
    const filterPanel = document.getElementById('filter-panel');
    const filteredTotalBar = document.getElementById('filtered-total-bar');
    const filteredTotalLabel = document.getElementById('filtered-total-label');
    const filteredTotalValue = document.getElementById('filtered-total-value');
    const resultsBar = document.getElementById('results-bar');
    const resultsCountEl = document.getElementById('results-count');
    const clearFiltersBtn = document.getElementById('clear-filters-btn');
    const listArea = document.getElementById('list-area');
    const loadMoreBtn = document.getElementById('load-more-btn');
    const changeKeyBtn = document.getElementById('change-key-btn');

    const searchInput = document.getElementById('search-input');
    const clearSearchBtn = document.getElementById('clear-search-btn');
    const filterInvoiceEl = document.getElementById('filter-invoice');
    const filterCardEl = document.getElementById('filter-card');
    const filterCategoryEl = document.getElementById('filter-category');
    const statusButtons = Array.from(document.querySelectorAll('[data-status-filter]'));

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

    function extractInvoiceMonth(tx) {{
      if (tx && typeof tx.invoice_month === 'string' && /^\\d{{4}}-\\d{{2}}$/.test(tx.invoice_month)) {{
        return tx.invoice_month;
      }}
      if (tx && typeof tx.invoice_date === 'string' && /^\\d{{4}}-\\d{{2}}/.test(tx.invoice_date)) {{
        return tx.invoice_date.slice(0, 7);
      }}
      return '';
    }}

    function formatShortDate(isoStr) {{
      if (!isoStr) return '--/--';
      const parsed = new Date(isoStr);
      if (Number.isNaN(parsed.getTime())) return '--/--';
      const brtMs = parsed.getTime() - (3 * 60 * 60 * 1000);
      const d = new Date(brtMs);
      const day = String(d.getUTCDate()).padStart(2, '0');
      const month = String(d.getUTCMonth() + 1).padStart(2, '0');
      return `${{day}}/${{month}}`;
    }}

    function formatInvoiceLabel(ym, cycleMonth) {{
      if (ym === cycleMonth) {{
        return `${{ym}} (Ciclo atual)`;
      }}
      const parts = String(ym || '').split('-');
      if (parts.length === 2) {{
        const monthIdx = Number(parts[1]) - 1;
        if (monthIdx >= 0 && monthIdx < 12) {{
          return `${{ym}} (${{MONTH_NAMES_PT[monthIdx]}}/${{parts[0]}})`;
        }}
      }}
      return ym;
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

    function isAnyFilterActive() {{
      const currentInvoice = filterState.invoice_month || defaultInvoiceValue;
      return (
        filterState.q.trim() !== ''
        || currentInvoice !== defaultInvoiceValue
        || filterState.card_key !== 'all'
        || filterState.category !== 'all'
        || filterState.review_status !== 'all'
      );
    }}

    function updateFilteredTotal() {{
      if (filterState.review_status === 'ignorada') {{
        filteredTotalLabel.textContent = 'Total ignorado';
      }} else if (filterState.review_status === 'confirmada') {{
        filteredTotalLabel.textContent = 'Total filtrado';
      }} else {{
        filteredTotalLabel.textContent = 'Total confirmado';
      }}

      if (isLoadingList) {{
        filteredTotalValue.textContent = '...';
        filteredTotalValue.classList.remove('refund');
        return;
      }}
      filteredTotalValue.textContent = formatBRL(totalAmountCents);
      filteredTotalValue.classList.toggle('refund', totalAmountCents < 0);
    }}

    function updateResultsBar() {{
      updateFilteredTotal();
      if (isLoadingList) {{
        resultsCountEl.textContent = 'Atualizando lista...';
      }} else if (items.length < totalCount) {{
        resultsCountEl.textContent = `Mostrando ${{items.length}} de ${{totalCount}} transações`;
      }} else if (totalCount === 1) {{
        resultsCountEl.textContent = '1 transação';
      }} else {{
        resultsCountEl.textContent = `${{totalCount}} transações`;
      }}
      clearFiltersBtn.classList.toggle('hidden', !isAnyFilterActive());
    }}

    function updateLoadMoreButton() {{
      const showBtn = isUnlocked && hasAnyReviewed && !isLoadingList && hasMore && items.length > 0;
      loadMoreBtn.classList.toggle('hidden', !showBtn);
      loadMoreBtn.disabled = isLoadingMore;
      loadMoreBtn.textContent = isLoadingMore ? 'Carregando mais...' : 'Carregar mais transações';
    }}

    function populateFilterSelects() {{
      const desiredInvoice = filterState.invoice_month || defaultInvoiceValue;
      const invoiceOptions = availableInvoices.map((ym) => (
        `<option value="${{escapeHtml(ym)}}" ${{desiredInvoice === ym ? 'selected' : ''}}>${{escapeHtml(formatInvoiceLabel(ym, currentCycleMonth))}}</option>`
      ));
      invoiceOptions.push(
        `<option value="all" ${{desiredInvoice === 'all' ? 'selected' : ''}}>Todas as faturas</option>`
      );
      filterInvoiceEl.innerHTML = invoiceOptions.join('');
      filterInvoiceEl.value = desiredInvoice;

      const cardOptions = [
        `<option value="all" ${{filterState.card_key === 'all' ? 'selected' : ''}}>Todos os cartões</option>`
      ].concat(
        cards.map((c) => (
          `<option value="${{escapeHtml(c.key)}}" ${{filterState.card_key === c.key ? 'selected' : ''}}>${{escapeHtml(c.label)}}</option>`
        ))
      );
      filterCardEl.innerHTML = cardOptions.join('');

      const catOptions = [
        `<option value="all" ${{filterState.category === 'all' ? 'selected' : ''}}>Todas as categorias</option>`
      ].concat(
        categories.map((cat) => (
          `<option value="${{escapeHtml(cat)}}" ${{filterState.category === cat ? 'selected' : ''}}>${{escapeHtml(cat)}}</option>`
        ))
      );
      filterCategoryEl.innerHTML = catOptions.join('');

      statusButtons.forEach((btn) => {{
        const isActive = btn.dataset.statusFilter === filterState.review_status;
        btn.setAttribute('aria-pressed', isActive ? 'true' : 'false');
      }});
    }}

    function renderUnlockScreen() {{
      isUnlocked = false;
      workspaceArea.classList.add('hidden');
      changeKeyBtn.classList.add('hidden');
      const currentVal = escapeHtml(activeApiKey);
      const checkedAttr = rememberKey ? 'checked' : '';
      unlockArea.classList.remove('hidden');
      unlockArea.innerHTML = `
        <form id="unlock-form" class="unlock-card">
          <h2>Informe sua chave de acesso para carregar as transações</h2>
          <p>Suas transações só são carregadas após validar a chave de acesso.</p>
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
          <button id="unlock-btn" class="btn-primary" type="submit">Carregar transações</button>
        </form>
      `;

      const unlockForm = document.getElementById('unlock-form');
      const unlockInput = document.getElementById('unlock-key-input');
      const unlockRemember = document.getElementById('unlock-remember-key');

      unlockRemember.addEventListener('change', () => {{
        rememberKey = unlockRemember.checked;
        if (!rememberKey) {{
          syncStoredKey('', false);
        }}
      }});

      unlockForm.addEventListener('submit', async (event) => {{
        event.preventDefault();
        const key = unlockInput.value.trim();
        rememberKey = unlockRemember.checked;
        if (!key || /[^\\x00-\\xFF]/.test(key)) {{
          unlockInput.classList.add('invalid');
          unlockInput.focus();
          showFeedback('Chave de acesso inválida. Verifique e tente novamente.', 'error');
          return;
        }}
        activeApiKey = key;
        syncStoredKey(key, rememberKey);
        await fetchTransactions({{ resetOffset: true, useDefaultInvoice: true }});
      }});
    }}

    function buildCardHtml(tx) {{
      const isIgnored = tx.review_status === 'ignorada';
      const isRefund = tx.amount_cents < 0;
      const isDirty = tx.draftCategory !== tx.category_name;
      const isSaving = savingIds.has(tx.id);
      const isRecentlySaved = !isDirty && recentlySavedIds.has(tx.id);
      const cardPillCls = tx.card_key === 'santander_aa' ? 'pill-santander' : 'pill-itau';
      const showInstallment = tx.installment && tx.total_installments && tx.total_installments > 1;
      const dateMeta = tx.invoice_month
        ? `${{formatShortDate(tx.date)}} · Fat. ${{escapeHtml(tx.invoice_month)}}`
        : formatShortDate(tx.date);

      const classes = ['tx-card'];
      if (isIgnored) classes.push('status-ignored');
      if (isDirty) classes.push('modified');
      if (isSaving) classes.push('is-saving');

      const optionsHtml = categories.map((cat) => (
        `<option value="${{escapeHtml(cat)}}" ${{tx.draftCategory === cat ? 'selected' : ''}}>${{escapeHtml(cat)}}</option>`
      )).join('');

      const disabledAttr = isSaving ? 'disabled' : '';
      const hintHtml = tx.category_is_fallback
        ? `<div class="tx-hint">Sugestão original: ${{escapeHtml(tx.suggested_category)}}</div>`
        : '';

      let controlsHtml = '';
      if (isDirty) {{
        const dirtyButtons = isIgnored
          ? `
            <button type="button" class="btn-restore flex-grow" data-action="restore-with-category" data-tx-id="${{tx.id}}" ${{disabledAttr}}>
              ${{isSaving ? 'Salvando...' : 'Restaurar com esta categoria'}}
            </button>
            <button type="button" class="btn-ignore" data-action="save-ignored-category" data-tx-id="${{tx.id}}" ${{disabledAttr}}>
              ${{isSaving ? 'Salvando...' : 'Salvar ignorada'}}
            </button>
            <button type="button" class="btn-ignore" data-action="cancel" data-tx-id="${{tx.id}}" ${{disabledAttr}}>
              Cancelar
            </button>
          `
          : `
            <button type="button" class="btn-save-inline" data-action="save-category" data-tx-id="${{tx.id}}" ${{disabledAttr}}>
              ${{isSaving ? 'Salvando...' : 'Salvar categoria'}}
            </button>
            <button type="button" class="btn-ignore" data-action="cancel" data-tx-id="${{tx.id}}" ${{disabledAttr}}>
              Cancelar
            </button>
          `;

        controlsHtml = `
          <div class="tx-controls">
            <select class="cat-select" data-select-id="${{tx.id}}" aria-label="Categoria para ${{escapeHtml(tx.description)}}" ${{disabledAttr}}>
              ${{optionsHtml}}
            </select>
          </div>
          <div class="tx-dirty-actions">
            ${{dirtyButtons}}
          </div>
        `;
      }} else {{
        const statusActionBtn = isIgnored
          ? `<button type="button" class="btn-restore" data-action="restore" data-tx-id="${{tx.id}}" ${{disabledAttr}}>${{isSaving ? 'Salvando...' : 'Restaurar'}}</button>`
          : `<button type="button" class="btn-ignore" data-action="ignore" data-tx-id="${{tx.id}}" ${{disabledAttr}}>${{isSaving ? 'Salvando...' : 'Ignorar'}}</button>`;

        controlsHtml = `
          <div class="tx-controls">
            <select class="cat-select" data-select-id="${{tx.id}}" aria-label="Categoria para ${{escapeHtml(tx.description)}}" ${{disabledAttr}}>
              ${{optionsHtml}}
            </select>
            ${{statusActionBtn}}
          </div>
        `;
      }}

      return `
        <article class="${{classes.join(' ')}}" data-card-id="${{tx.id}}">
          <div class="tx-meta-row">
            <div class="tx-pills">
              <span class="pill ${{cardPillCls}}">${{escapeHtml(tx.card_label)}}</span>
              <span class="tx-date">${{dateMeta}}</span>
              ${{showInstallment ? `<span class="pill pill-installment">${{tx.installment}}/${{tx.total_installments}}</span>` : ''}}
              ${{tx.is_projected ? '<span class="pill pill-projected">Projetada</span>' : ''}}
              ${{isRefund ? '<span class="pill pill-refund">Estorno</span>' : ''}}
              <span class="pill ${{isIgnored ? 'pill-status-ignored' : 'pill-status-confirmed'}}">${{isIgnored ? 'Ignorada' : 'Confirmada'}}</span>
              ${{isDirty ? '<span class="pill pill-modified">Alterada</span>' : ''}}
              ${{isRecentlySaved ? '<span class="pill pill-refund">Salvo</span>' : ''}}
            </div>
            <span class="tx-amount ${{isRefund ? 'refund' : ''}}">${{formatBRL(tx.amount_cents)}}</span>
          </div>
          <div class="tx-desc">${{escapeHtml(tx.description)}}</div>
          ${{hintHtml}}
          ${{controlsHtml}}
        </article>
      `;
    }}

    function renderList() {{
      if (!isUnlocked) return;

      unlockArea.classList.add('hidden');
      workspaceArea.classList.remove('hidden');
      changeKeyBtn.classList.remove('hidden');

      if (isLoadingList) {{
        filterPanel.classList.remove('hidden');
        filteredTotalBar.classList.remove('hidden');
        resultsBar.classList.remove('hidden');
        updateResultsBar();
        listArea.innerHTML = renderSkeletons();
        updateLoadMoreButton();
        return;
      }}

      if (!hasAnyReviewed) {{
        filterPanel.classList.add('hidden');
        filteredTotalBar.classList.add('hidden');
        resultsBar.classList.add('hidden');
        loadMoreBtn.classList.add('hidden');
        listArea.innerHTML = `
          <div class="empty-state">
            <h2>Nenhuma transação revisada ainda.</h2>
            <p>Confirme ou ignore lançamentos na aba Revisão para vê-los neste histórico.</p>
            <a href="/revisao" class="link-btn">Ir para Revisão</a>
          </div>
        `;
        return;
      }}

      filterPanel.classList.remove('hidden');
      filteredTotalBar.classList.remove('hidden');
      resultsBar.classList.remove('hidden');
      updateResultsBar();

      if (items.length === 0) {{
        listArea.innerHTML = `
          <div class="empty-state">
            <h2>Nenhuma transação encontrada.</h2>
            <p>Tente ajustar ou limpar os filtros aplicados acima.</p>
            <button type="button" id="empty-clear-filters-btn" class="link-btn">Limpar filtros</button>
          </div>
        `;
        const emptyClearBtn = document.getElementById('empty-clear-filters-btn');
        if (emptyClearBtn) {{
          emptyClearBtn.addEventListener('click', resetFilters);
        }}
        updateLoadMoreButton();
        return;
      }}

      listArea.innerHTML = `<div class="tx-list">${{items.map(buildCardHtml).join('')}}</div>`;
      updateLoadMoreButton();
    }}

    function updateSingleCard(txId) {{
      const tx = items.find((item) => item.id === txId);
      const existing = listArea.querySelector(`[data-card-id="${{txId}}"]`);
      if (!tx || !existing) {{
        renderList();
        return;
      }}
      existing.outerHTML = buildCardHtml(tx);
    }}

    function markRecentlySaved(txId) {{
      recentlySavedIds.add(txId);
      if (recentlySavedTimers.has(txId)) {{
        clearTimeout(recentlySavedTimers.get(txId));
      }}
      const timer = setTimeout(() => {{
        recentlySavedIds.delete(txId);
        recentlySavedTimers.delete(txId);
        if (items.some((item) => item.id === txId)) {{
          updateSingleCard(txId);
        }}
      }}, 3000);
      recentlySavedTimers.set(txId, timer);
    }}

    function buildQueryParams({{ useDefaultInvoice = false, offset = 0 }} = {{}}) {{
      const params = new URLSearchParams();
      if (filterState.q.trim()) {{
        params.set('q', filterState.q.trim());
      }}
      if (!useDefaultInvoice && filterState.invoice_month) {{
        params.set('invoice_month', filterState.invoice_month);
      }}
      if (filterState.card_key && filterState.card_key !== 'all') {{
        params.set('card_key', filterState.card_key);
      }}
      if (filterState.category && filterState.category !== 'all') {{
        params.set('category', filterState.category);
      }}
      if (filterState.review_status && filterState.review_status !== 'all') {{
        params.set('review_status', filterState.review_status);
      }}
      params.set('limit', String(PAGE_LIMIT));
      params.set('offset', String(offset));
      return params.toString();
    }}

    async function fetchTransactions({{ resetOffset = true, useDefaultInvoice = false, preserveFeedback = false }} = {{}}) {{
      if (!activeApiKey) {{
        renderUnlockScreen();
        return false;
      }}
      if (!preserveFeedback) {{
        showFeedback('', '');
      }}

      const targetOffset = resetOffset ? 0 : currentOffset + PAGE_LIMIT;
      const mySeq = ++requestSeq;

      if (resetOffset) {{
        isLoadingList = true;
        if (isUnlocked) {{
          renderList();
        }} else {{
          unlockArea.classList.add('hidden');
          workspaceArea.classList.remove('hidden');
          filterPanel.classList.add('hidden');
          filteredTotalBar.classList.add('hidden');
          resultsBar.classList.add('hidden');
          loadMoreBtn.classList.add('hidden');
          listArea.innerHTML = renderSkeletons();
        }}
      }} else {{
        isLoadingMore = true;
        updateLoadMoreButton();
      }}

      try {{
        const qs = buildQueryParams({{ useDefaultInvoice, offset: targetOffset }});
        const response = await fetch(`/api/transactions?${{qs}}`, {{
          method: 'GET',
          headers: {{ 'X-API-Key': activeApiKey }}
        }});

        if (mySeq !== requestSeq) {{
          return false;
        }}

        if (response.status === 401 || response.status === 403) {{
          isLoadingList = false;
          isLoadingMore = false;
          renderUnlockScreen();
          const unlockInput = document.getElementById('unlock-key-input');
          if (unlockInput) {{
            unlockInput.classList.add('invalid');
            unlockInput.focus();
          }}
          showFeedback('Chave de acesso inválida. Verifique e tente novamente.', 'error');
          return false;
        }}

        if (!response.ok) {{
          isLoadingList = false;
          isLoadingMore = false;
          if (resetOffset) {{
            isUnlocked = true;
            renderReadError();
          }} else {{
            updateLoadMoreButton();
            showFeedback('Não foi possível carregar as transações. Tente novamente.', 'error');
          }}
          return false;
        }}

        const data = await response.json();
        categories = Array.isArray(data.categories) ? data.categories : [];
        cards = Array.isArray(data.cards) ? data.cards : [];
        availableInvoices = Array.isArray(data.available_invoices) ? data.available_invoices : [];
        currentCycleMonth = data.current_cycle_month || '';
        hasAnyReviewed = Boolean(data.has_any_reviewed);
        totalCount = Number(data.total_count || 0);
        totalAmountCents = Number(data.total_amount_cents || 0);
        hasMore = Boolean(data.has_more);
        currentOffset = Number(data.offset || 0);

        if (useDefaultInvoice) {{
          defaultInvoiceValue = data.applied_invoice_month || 'all';
          filterState.invoice_month = defaultInvoiceValue;
        }} else if (!filterState.invoice_month) {{
          filterState.invoice_month = data.applied_invoice_month || 'all';
        }}

        const normalizedItems = (Array.isArray(data.items) ? data.items : []).map((tx) => ({{
          ...tx,
          draftCategory: tx.category_name
        }}));

        if (resetOffset) {{
          items = normalizedItems;
        }} else {{
          const existingIds = new Set(items.map((item) => item.id));
          normalizedItems.forEach((tx) => {{
            if (!existingIds.has(tx.id)) {{
              items.push(tx);
            }}
          }});
        }}

        isUnlocked = true;
        isLoadingList = false;
        isLoadingMore = false;
        populateFilterSelects();
        renderList();
        return true;
      }} catch (_err) {{
        if (mySeq !== requestSeq) {{
          return false;
        }}
        isLoadingList = false;
        isLoadingMore = false;
        if (resetOffset) {{
          renderReadError();
        }} else {{
          updateLoadMoreButton();
          showFeedback('Sem conexão com o servidor. Toque em Carregar mais transações para tentar novamente.', 'error');
        }}
        return false;
      }}
    }}

    function renderReadError() {{
      unlockArea.classList.add('hidden');
      workspaceArea.classList.remove('hidden');
      changeKeyBtn.classList.remove('hidden');
      loadMoreBtn.classList.add('hidden');
      showFeedback('Não foi possível carregar as transações. Tente novamente.', 'error');
      listArea.innerHTML = `
        <div class="empty-state">
          <h2>Não foi possível carregar as transações.</h2>
          <p>Verifique sua conexão e tente novamente.</p>
          <button type="button" id="retry-load-btn" class="link-btn">Tentar novamente</button>
        </div>
      `;
      const retryBtn = document.getElementById('retry-load-btn');
      if (retryBtn) {{
        retryBtn.addEventListener('click', () => {{
          fetchTransactions({{ resetOffset: true, useDefaultInvoice: !filterState.invoice_month }});
        }});
      }}
    }}

    function resetFilters() {{
      if (searchDebounceTimer) {{
        clearTimeout(searchDebounceTimer);
        searchDebounceTimer = null;
      }}
      filterState.q = '';
      filterState.invoice_month = defaultInvoiceValue;
      filterState.card_key = 'all';
      filterState.category = 'all';
      filterState.review_status = 'all';
      searchInput.value = '';
      clearSearchBtn.classList.add('hidden');
      populateFilterSelects();
      fetchTransactions({{ resetOffset: true, useDefaultInvoice: false }});
    }}

    function buildPatchSuccessMessage(action, updatedItem, hiddenByFilter) {{
      const cat = updatedItem.category_name;
      if (action === 'ignore') {{
        return hiddenByFilter
          ? 'Transação marcada como ignorada (oculta pelo filtro atual).'
          : 'Transação marcada como ignorada. Ela não entra mais no orçamento.';
      }}
      if (action === 'restore' || action === 'restore-with-category') {{
        return hiddenByFilter
          ? `Transação restaurada em ${{cat}} (oculta pelo filtro atual).`
          : `Transação restaurada em ${{cat}}. Já conta no orçamento.`;
      }}
      if (action === 'save-ignored-category') {{
        return hiddenByFilter
          ? `Categoria da transação ignorada atualizada para ${{cat}} (oculta pelo filtro atual).`
          : `Categoria da transação ignorada atualizada para ${{cat}}.`;
      }}
      return hiddenByFilter
        ? `Categoria atualizada para ${{cat}} (oculta pelo filtro atual).`
        : `Categoria atualizada para ${{cat}}.`;
    }}

    async function patchTransaction(txId, action) {{
      if (savingIds.has(txId)) return;
      const tx = items.find((item) => item.id === txId);
      if (!tx) return;

      let payload = {{}};
      if (action === 'save-category' || action === 'save-ignored-category') {{
        payload = {{ category_name: tx.draftCategory }};
      }} else if (action === 'ignore') {{
        payload = {{ review_status: 'ignorada' }};
      }} else if (action === 'restore' || action === 'restore-with-category') {{
        payload = {{ review_status: 'confirmada', category_name: tx.draftCategory }};
      }} else {{
        return;
      }}

      savingIds.add(txId);
      showFeedback('', '');
      updateSingleCard(txId);

      try {{
        const response = await fetch(`/api/transactions/${{txId}}`, {{
          method: 'PATCH',
          headers: {{
            'Content-Type': 'application/json',
            'X-API-Key': activeApiKey
          }},
          body: JSON.stringify(payload)
        }});

        if (!response.ok) {{
          tx.draftCategory = tx.category_name;
          savingIds.delete(txId);
          updateSingleCard(txId);

          if (response.status === 401 || response.status === 403) {{
            showFeedback('Chave de acesso inválida. Verifique e tente novamente.', 'error');
            return;
          }}
          if (response.status === 404) {{
            showFeedback('Transação não encontrada. Recarregue a lista para ver os dados atualizados.', 'error');
            return;
          }}
          if (response.status === 409) {{
            showFeedback('Esta transação ainda está pendente. Revise-a na aba Revisão.', 'error');
            return;
          }}
          if (response.status === 422) {{
            showFeedback('Dados inválidos para esta operação. Verifique a categoria selecionada e tente novamente.', 'error');
            return;
          }}
          showFeedback('Não foi possível salvar a alteração agora. O estado anterior foi mantido — tente novamente.', 'error');
          return;
        }}

        const result = await response.json();
        const updated = result.item;
        savingIds.delete(txId);

        const prevStatus = tx.review_status;
        const matchesCategory = filterState.category === 'all' || updated.category_name === filterState.category;
        const matchesStatus = filterState.review_status === 'all' || updated.review_status === filterState.review_status;
        const hiddenByFilter = !(matchesCategory && matchesStatus);

        const countedBefore = filterState.review_status === 'ignorada'
          ? prevStatus === 'ignorada'
          : prevStatus === 'confirmada';
        const countedAfter = matchesCategory && (
          filterState.review_status === 'ignorada'
            ? updated.review_status === 'ignorada'
            : updated.review_status === 'confirmada'
        );
        if (countedBefore) {{
          totalAmountCents -= tx.amount_cents;
        }}
        if (countedAfter) {{
          totalAmountCents += updated.amount_cents;
        }}

        if (hiddenByFilter) {{
          items = items.filter((item) => item.id !== txId);
          totalCount = Math.max(0, totalCount - 1);
          renderList();
        }} else {{
          const idx = items.findIndex((item) => item.id === txId);
          if (idx !== -1) {{
            items[idx] = {{ ...updated, draftCategory: updated.category_name }};
          }}
          markRecentlySaved(txId);
          updateSingleCard(txId);
          updateFilteredTotal();
        }}

        showFeedback(buildPatchSuccessMessage(action, updated, hiddenByFilter), 'success');
      }} catch (_err) {{
        tx.draftCategory = tx.category_name;
        savingIds.delete(txId);
        updateSingleCard(txId);
        showFeedback('Sem conexão com o servidor. O estado anterior foi mantido — tente novamente.', 'error');
      }}
    }}

    searchInput.addEventListener('input', () => {{
      const val = searchInput.value;
      clearSearchBtn.classList.toggle('hidden', val.length === 0);
      filterState.q = val;
      if (searchDebounceTimer) {{
        clearTimeout(searchDebounceTimer);
      }}
      searchDebounceTimer = setTimeout(() => {{
        searchDebounceTimer = null;
        fetchTransactions({{ resetOffset: true, useDefaultInvoice: false }});
      }}, 300);
    }});

    searchInput.addEventListener('keydown', (event) => {{
      if (event.key === 'Enter') {{
        event.preventDefault();
        if (searchDebounceTimer) {{
          clearTimeout(searchDebounceTimer);
          searchDebounceTimer = null;
        }}
        filterState.q = searchInput.value;
        fetchTransactions({{ resetOffset: true, useDefaultInvoice: false }});
      }}
    }});

    clearSearchBtn.addEventListener('click', () => {{
      if (searchDebounceTimer) {{
        clearTimeout(searchDebounceTimer);
        searchDebounceTimer = null;
      }}
      searchInput.value = '';
      filterState.q = '';
      clearSearchBtn.classList.add('hidden');
      searchInput.focus();
      fetchTransactions({{ resetOffset: true, useDefaultInvoice: false }});
    }});

    filterInvoiceEl.addEventListener('change', () => {{
      filterState.invoice_month = filterInvoiceEl.value;
      fetchTransactions({{ resetOffset: true, useDefaultInvoice: false }});
    }});

    filterCardEl.addEventListener('change', () => {{
      filterState.card_key = filterCardEl.value;
      fetchTransactions({{ resetOffset: true, useDefaultInvoice: false }});
    }});

    filterCategoryEl.addEventListener('change', () => {{
      filterState.category = filterCategoryEl.value;
      fetchTransactions({{ resetOffset: true, useDefaultInvoice: false }});
    }});

    statusButtons.forEach((btn) => {{
      btn.addEventListener('click', () => {{
        const nextStatus = btn.dataset.statusFilter;
        if (!nextStatus || nextStatus === filterState.review_status) return;
        filterState.review_status = nextStatus;
        populateFilterSelects();
        fetchTransactions({{ resetOffset: true, useDefaultInvoice: false }});
      }});
    }});

    clearFiltersBtn.addEventListener('click', resetFilters);

    loadMoreBtn.addEventListener('click', () => {{
      if (isLoadingMore || !hasMore) return;
      fetchTransactions({{ resetOffset: false, useDefaultInvoice: false, preserveFeedback: true }});
    }});

    changeKeyBtn.addEventListener('click', () => {{
      showFeedback('', '');
      renderUnlockScreen();
    }});

    listArea.addEventListener('change', (event) => {{
      const selectEl = event.target.closest('[data-select-id]');
      if (!selectEl) return;
      const txId = Number(selectEl.dataset.selectId);
      const tx = items.find((item) => item.id === txId);
      if (!tx || savingIds.has(txId)) return;
      tx.draftCategory = selectEl.value;
      updateSingleCard(txId);
    }});

    listArea.addEventListener('click', (event) => {{
      const btnEl = event.target.closest('[data-action]');
      if (!btnEl) return;
      const txId = Number(btnEl.dataset.txId);
      const action = btnEl.dataset.action;
      const tx = items.find((item) => item.id === txId);
      if (!tx || savingIds.has(txId)) return;

      if (action === 'cancel') {{
        tx.draftCategory = tx.category_name;
        updateSingleCard(txId);
        return;
      }}
      patchTransaction(txId, action);
    }});

    (function init() {{
      const savedKey = getSavedKey();
      if (savedKey) {{
        activeApiKey = savedKey;
        rememberKey = true;
        fetchTransactions({{ resetOffset: true, useDefaultInvoice: true }});
      }} else {{
        rememberKey = false;
        renderUnlockScreen();
      }}
    }})();
  </script>
</body>
</html>"""
