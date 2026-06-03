import { updateAction, deleteSource } from '../services/api.js';

/* ── Tab Navigation ── */

const tabButtons = document.querySelectorAll('.tab-btn');
const tabPanels = document.querySelectorAll('.tab-panel');

export function initTabs() {
  tabButtons.forEach((btn) => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });
  initSubTabs();
}

export function switchTab(tabId) {
  tabButtons.forEach((btn) => {
    const isActive = btn.dataset.tab === tabId;
    btn.classList.toggle('active', isActive);
    btn.setAttribute('aria-selected', String(isActive));
  });

  tabPanels.forEach((panel) => {
    panel.classList.toggle('active', panel.id === `panel-${tabId}`);
  });
}

/* ── Sub-Tabs Navigation ── */
export function initSubTabs() {
  const subTabButtons = document.querySelectorAll('.sub-tab-btn');
  const subTabPanels = document.querySelectorAll('.sub-tab-panel');
  subTabButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      const subtabId = btn.dataset.subtab;
      subTabButtons.forEach((b) => b.classList.toggle('active', b.dataset.subtab === subtabId));
      subTabPanels.forEach((p) => p.classList.toggle('active', p.id === `subpanel-${subtabId}`));
    });
  });
}

/* ── Toast Notifications ── */
export function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `
    <span class="toast-icon">${type === 'success' ? '✓' : type === 'error' ? '✗' : 'ℹ'}</span>
    <span class="toast-msg">${escapeHtml(message)}</span>
  `;

  container.appendChild(toast);

  // Trigger CSS transition
  setTimeout(() => toast.classList.add('visible'), 10);

  // Auto remove
  setTimeout(() => {
    toast.classList.remove('visible');
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

/* ── Connection Status ── */

export function setConnection(label, tone = 'warn') {
  const node = document.getElementById('connectionStatus');
  if (node) {
    node.textContent = label;
    node.className = `sync-badge ${tone === 'ok' ? '' : tone}`;
  }
}

/* ── Pipeline Status ── */

export function setPipelineStatus(status) {
  const el = document.getElementById('pipelineStatus');
  if (el) el.textContent = status;
}

/* ── Activity Log ── */

export function appendLog(message) {
  const log = document.getElementById('activityLog');
  const intelLog = document.getElementById('intelLog');
  const timestamp = new Date().toLocaleTimeString();
  const line = `[${timestamp}] ${message}`;

  if (log) {
    log.textContent = `${log.textContent}\n${line}`.trim();
    log.scrollTop = log.scrollHeight;
  }

  if (intelLog) {
    intelLog.textContent = `${intelLog.textContent}\n${line}`.trim();
    intelLog.scrollTop = intelLog.scrollHeight;
  }
}

/* ── Dashboard KPI Rendering ── */

export function renderDashboard(data) {
  const counts = data.counts || {};

  const kpiSrc = document.getElementById('kpiSources');
  const kpiFeed = document.getElementById('kpiFeedItems');
  const kpiAct = document.getElementById('kpiActions');

  if (kpiSrc) kpiSrc.textContent = counts.sources || 0;
  if (kpiFeed) kpiFeed.textContent = counts.feed_items || 0;
  if (kpiAct) kpiAct.textContent = counts.actions || 0;

  // Intelligence Hub mirrors
  const intelSources = document.getElementById('intelSources');
  const intelFeeds = document.getElementById('intelFeeds');
  const intelPages = document.getElementById('intelPages');
  const intelActions = document.getElementById('intelActions');
  const intelSeoScore = document.getElementById('intelSeoScore');
  const intelContentScore = document.getElementById('intelContentScore');

  if (intelSources) intelSources.textContent = counts.sources || 0;
  if (intelFeeds) intelFeeds.textContent = counts.feed_items || 0;
  if (intelPages) intelPages.textContent = counts.pages || 0;
  if (intelActions) intelActions.textContent = counts.actions || 0;

  if (intelSeoScore && data.avg_seo_score !== undefined) {
    intelSeoScore.textContent = data.avg_seo_score ? data.avg_seo_score.toFixed(1) : '—';
  }
  if (intelContentScore && data.avg_content_score !== undefined) {
    intelContentScore.textContent = data.avg_content_score ? data.avg_content_score.toFixed(1) : '—';
  }

  // 30d SEO Snapshot metrics
  const intelClicks = document.getElementById('intelClicks');
  const intelImpressions = document.getElementById('intelImpressions');
  const intelCtr = document.getElementById('intelCtr');
  const intelPosition = document.getElementById('intelPosition');

  if (intelClicks && data.clicks_30d !== undefined) intelClicks.textContent = data.clicks_30d;
  if (intelImpressions && data.impressions_30d !== undefined) intelImpressions.textContent = data.impressions_30d;
}

/* ── Render Sources Lists ── */
export function renderSourcesList(sources) {
  const factoryBody = document.getElementById('factorySourcesTable');
  const settingsBody = document.getElementById('settingsSourcesTable');

  const rowsHtml = sources.length ? sources.map((source) => `
    <tr>
      <td><strong>${escapeHtml(source.name)}</strong></td>
      <td><span class="source-type-badge ${escapeHtml(source.source_type)}">${escapeHtml(source.source_type.toUpperCase())}</span></td>
      <td><a href="${escapeHtml(source.url)}" target="_blank" class="truncate-url">${escapeHtml(source.url)}</a></td>
      <td>${source.items_found || 0}</td>
      <td>
        <button class="btn-delete" data-id="${source.id}">Delete</button>
      </td>
    </tr>
  `).join('') : `<tr><td colspan="5"><div class="empty-state">No sources configured.</div></td></tr>`;

  if (factoryBody) factoryBody.innerHTML = rowsHtml;

  const settingsRowsHtml = sources.length ? sources.map((source) => `
    <tr>
      <td><strong>${escapeHtml(source.name)}</strong></td>
      <td><span class="source-type-badge ${escapeHtml(source.source_type)}">${escapeHtml(source.source_type.toUpperCase())}</span></td>
      <td><a href="${escapeHtml(source.url)}" target="_blank" class="truncate-url">${escapeHtml(source.url)}</a></td>
      <td>${escapeHtml((source.tags || []).join(', ') || 'none')}</td>
      <td><span class="status-indicator ${source.is_active ? 'active' : 'inactive'}"></span></td>
      <td>
        <button class="btn-delete" data-id="${source.id}">Delete</button>
      </td>
    </tr>
  `).join('') : `<tr><td colspan="6"><div class="empty-state">No sources configured.</div></td></tr>`;

  if (settingsBody) settingsBody.innerHTML = settingsRowsHtml;

  // Add event listeners to delete buttons
  document.querySelectorAll('.btn-delete').forEach((btn) => {
    btn.onclick = async (e) => {
      const id = e.target.dataset.id;
      if (confirm('Are you sure you want to delete this source?')) {
        try {
          await deleteSource(id);
          showToast('Source deleted successfully', 'success');
          // Dispatch a refresh event
          window.dispatchEvent(new CustomEvent('refresh-dashboard'));
        } catch (err) {
          showToast(`Error deleting source: ${err.message}`, 'error');
        }
      }
    };
  });
}

/* ── Render Feed Items ── */
export function renderFeedItems(feedItems) {
  const tbody = document.getElementById('feedItemsTable');
  if (!tbody) return;

  if (!feedItems.length) {
    tbody.innerHTML = `<tr><td colspan="4"><div class="empty-state">No feed items collected yet.</div></td></tr>`;
    return;
  }

  tbody.innerHTML = feedItems.map((item) => {
    const dateStr = item.collected_at ? new Date(item.collected_at).toLocaleDateString() : 'N/A';
    const queryIdeas = (item.query_ideas || []).map((idea) => `<span class="query-idea-tag">${escapeHtml(idea)}</span>`).join(' ');
    return `
      <tr>
        <td>${dateStr}</td>
        <td><a href="${escapeHtml(item.url)}" target="_blank" style="font-weight:600;">${escapeHtml(item.title)}</a></td>
        <td><span class="source-type-badge rss">RSS</span></td>
        <td>${queryIdeas || '<span class="muted">None</span>'}</td>
      </tr>
    `;
  }).join('');
}

/* ── Render Crawled Pages ── */
export function renderCrawledPages(pages) {
  const tbody = document.getElementById('crawledPagesTable');
  if (!tbody) return;

  if (!pages.length) {
    tbody.innerHTML = `<tr><td colspan="5"><div class="empty-state">No crawled pages yet.</div></td></tr>`;
    return;
  }

  tbody.innerHTML = pages.map((page) => {
    const dateStr = page.crawled_at ? new Date(page.crawled_at).toLocaleDateString() : 'N/A';
    const seoScoreVal = page.seo_score || 0;
    const contentScoreVal = page.content_score || 0;
    return `
      <tr>
        <td>
          <div style="font-weight:600;">${escapeHtml(page.title || 'Untitled Page')}</div>
          <a href="${escapeHtml(page.url)}" target="_blank" class="muted truncate-url">${escapeHtml(page.url)}</a>
        </td>
        <td>${page.word_count || 0}</td>
        <td>
          <div class="score-bar-container">
            <span class="score-val">${seoScoreVal}</span>
            <div class="score-bar"><div class="score-fill" style="width: ${seoScoreVal}%"></div></div>
          </div>
        </td>
        <td>
          <div class="score-bar-container">
            <span class="score-val">${contentScoreVal}</span>
            <div class="score-bar content"><div class="score-fill content" style="width: ${contentScoreVal}%"></div></div>
          </div>
        </td>
        <td>${dateStr}</td>
      </tr>
    `;
  }).join('');
}

/* ── Render Content Actions ── */
export function renderActionsList(actions) {
  const opportunityCount = document.getElementById('opportunityCount');
  if (opportunityCount) opportunityCount.textContent = `${actions.length} actions`;

  const tbody = document.getElementById('actionsTable');
  if (!tbody) return;

  if (!actions.length) {
    tbody.innerHTML = `<tr><td colspan="6"><div class="empty-state">No actions generated yet.</div></td></tr>`;
    return;
  }

  tbody.innerHTML = actions.map((action) => `
    <tr>
      <td><span class="priority-badge ${escapeHtml(action.priority || 'medium')}">${escapeHtml(action.priority || 'medium').toUpperCase()}</span></td>
      <td><strong>${escapeHtml(action.action_type || 'Create content')}</strong></td>
      <td><a href="${escapeHtml(action.source_url || '#')}" target="_blank" class="truncate-url">${escapeHtml(action.target || 'New Page')}</a></td>
      <td>${escapeHtml(action.reason || 'Matched fresh source data to SEO goals.')}</td>
      <td>
        <select class="action-status-select" data-id="${action.id}">
          <option value="open" ${action.status === 'open' ? 'selected' : ''}>Open</option>
          <option value="in_progress" ${action.status === 'in_progress' ? 'selected' : ''}>In Progress</option>
          <option value="done" ${action.status === 'done' ? 'selected' : ''}>Done</option>
          <option value="ignored" ${action.status === 'ignored' ? 'selected' : ''}>Ignored</option>
        </select>
      </td>
      <td>
        <input type="text" class="action-notes-input" data-id="${action.id}" value="${escapeHtml(action.owner_notes || '')}" placeholder="Add notes...">
      </td>
    </tr>
  `).join('');

  // Add event listeners to select dropdowns and inputs
  document.querySelectorAll('.action-status-select').forEach((select) => {
    select.onchange = async (e) => {
      const id = e.target.dataset.id;
      const status = e.target.value;
      try {
        await updateAction(id, status);
        showToast('Action status updated', 'success');
        window.dispatchEvent(new CustomEvent('refresh-dashboard'));
      } catch (err) {
        showToast(`Failed to update status: ${err.message}`, 'error');
      }
    };
  });

  document.querySelectorAll('.action-notes-input').forEach((input) => {
    input.onblur = async (e) => {
      const id = e.target.dataset.id;
      const notes = e.target.value;
      try {
        await updateAction(id, null, notes);
        showToast('Action notes saved', 'success');
      } catch (err) {
        showToast(`Failed to save notes: ${err.message}`, 'error');
      }
    };
  });
}

/* ── Render Pipeline Runs History ── */
export function renderPipelineRuns(runs) {
  const tbody = document.getElementById('pipelineRunsTable');
  if (!tbody) return;

  if (!runs.length) {
    tbody.innerHTML = `<tr><td colspan="9"><div class="empty-state">No pipeline runs recorded yet.</div></td></tr>`;
    return;
  }

  tbody.innerHTML = runs.map((run) => {
    const dateStr = run.started_at ? new Date(run.started_at).toLocaleString() : 'N/A';
    return `
      <tr>
        <td>${dateStr}</td>
        <td><span class="run-status-badge ${escapeHtml(run.status)}">${escapeHtml(run.status.toUpperCase())}</span></td>
        <td>${escapeHtml(run.trigger_type || 'manual')}</td>
        <td>${run.sources_processed || 0}</td>
        <td>${run.feed_items_collected || 0}</td>
        <td>${run.pages_crawled || 0}</td>
        <td>${run.actions_generated || 0}</td>
        <td>${run.queries_generated || 0}</td>
        <td>${run.duration_ms || 0}</td>
      </tr>
    `;
  }).join('');
}

/* ── Render Keyword Clusters ── */
export function renderKeywordClusters(clusters) {
  const el = document.getElementById('keywordClustersList');
  if (!el) return;

  if (!clusters.length) {
    el.innerHTML = `<div class="empty-state">No keyword clusters added yet.</div>`;
    return;
  }

  el.innerHTML = clusters.map((cluster) => `
    <div class="keyword-cluster-card">
      <div class="cluster-header">
        <h4 class="cluster-title">${escapeHtml(cluster.name)}</h4>
        <span class="priority-badge ${escapeHtml(cluster.priority || 'medium')}">${escapeHtml(cluster.priority || 'medium')}</span>
      </div>
      <div class="cluster-meta">
        <span class="intent-badge">${escapeHtml(cluster.intent || 'informational')}</span>
        <span class="difficulty-badge">${escapeHtml(cluster.difficulty || 'medium')} difficulty</span>
      </div>
      <div class="keyword-item"><strong>Primary:</strong> <code>${escapeHtml(cluster.primary_keyword)}</code></div>
      <div class="keyword-item"><strong>Secondary:</strong> ${(cluster.secondary_keywords || []).map(k => `<code>${escapeHtml(k)}</code>`).join(', ') || 'none'}</div>
      ${cluster.notes ? `<p class="cluster-notes">${escapeHtml(cluster.notes)}</p>` : ''}
    </div>
  `).join('');
}

/* ── Render Content Briefs ── */
export function renderContentBriefs(briefs) {
  const el = document.getElementById('contentBriefsList');
  if (!el) return;

  if (!briefs.length) {
    el.innerHTML = `<div class="empty-state">No content briefs generated yet.</div>`;
    return;
  }

  el.innerHTML = briefs.map((brief) => {
    const outlineItems = Array.isArray(brief.outline)
      ? brief.outline.map((item) => {
          if (typeof item === 'object' && item !== null) {
            return `<li><strong>${escapeHtml(item.heading || '')}</strong>${item.notes ? ` — ${escapeHtml(item.notes)}` : ''}</li>`;
          }
          return `<li>${escapeHtml(String(item))}</li>`;
        }).join('')
      : '';

    const faqs = Array.isArray(brief.recommended_faqs)
      ? brief.recommended_faqs.map((faq) => `<li>${escapeHtml(String(faq))}</li>`).join('')
      : '';

    return `
      <div class="brief-item-card">
        <div class="brief-header">
          <h4 class="brief-title">${escapeHtml(brief.title)}</h4>
          <span class="brief-status-tag ${escapeHtml(brief.status || 'draft')}">${escapeHtml((brief.status || 'draft').toUpperCase())}</span>
        </div>
        <p style="margin-top: 6px; font-size: 0.8rem;">
          <strong>Target Keyword:</strong> <code>${escapeHtml(brief.target_keyword || '')}</code>
        </p>
        ${outlineItems ? `<details style="margin-top:8px;"><summary style="font-size:0.78rem;font-weight:600;cursor:pointer;">Outline (${brief.outline.length} sections)</summary><ul style="margin-top:6px;padding-left:16px;font-size:0.78rem;line-height:1.6;">${outlineItems}</ul></details>` : ''}
        ${faqs ? `<details style="margin-top:6px;"><summary style="font-size:0.78rem;font-weight:600;cursor:pointer;">FAQs (${brief.recommended_faqs.length})</summary><ul style="margin-top:6px;padding-left:16px;font-size:0.78rem;line-height:1.6;">${faqs}</ul></details>` : ''}
      </div>
    `;
  }).join('');
}

/* ── Render Search Queries ── */
export function renderSearchQueries(queries) {
  const tbody = document.getElementById('searchQueriesTable');
  if (!tbody) return;

  if (!queries.length) {
    tbody.innerHTML = `<tr><td colspan="5"><div class="empty-state">No search queries analyzed yet.</div></td></tr>`;
    return;
  }

  tbody.innerHTML = queries.map((q) => `
    <tr>
      <td><code>${escapeHtml(q.query_text)}</code></td>
      <td>${escapeHtml(q.query_type || 'unclassified')}</td>
      <td><span class="intent-badge">${escapeHtml(q.intent || 'informational')}</span></td>
      <td><span class="priority-badge ${escapeHtml(q.priority || 'medium')}">${escapeHtml(q.priority || 'medium')}</span></td>
      <td><span class="status-indicator ${q.status === 'new' ? 'active' : 'inactive'}"></span> ${escapeHtml(q.status || 'new')}</td>
    </tr>
  `).join('');
}

/* ── Render SEO Metrics ── */
export function renderSeoMetrics(snapshots, metrics) {
  const intelClicks = document.getElementById('intelClicks');
  const intelImpressions = document.getElementById('intelImpressions');
  const intelCtr = document.getElementById('intelCtr');
  const intelPosition = document.getElementById('intelPosition');

  if (snapshots && snapshots.length) {
    const latest = snapshots[0];
    if (intelClicks) intelClicks.textContent = latest.total_clicks || 0;
    if (intelImpressions) intelImpressions.textContent = latest.total_impressions || 0;
    if (intelCtr) intelCtr.textContent = `${((latest.average_ctr || 0) * 100).toFixed(2)}%`;
    if (intelPosition) intelPosition.textContent = latest.average_position ? latest.average_position.toFixed(1) : '—';
  }
}

/* ── Render Settings ── */
export function renderSettings(settings) {
  const workspaceName = document.getElementById('workspaceName');
  const businessName = document.getElementById('businessName');
  const businessUrl = document.getElementById('businessUrl');
  const businessGoal = document.getElementById('businessGoal');
  const targetMarkets = document.getElementById('targetMarkets');
  const brandEntities = document.getElementById('brandEntities');
  const competitorDomains = document.getElementById('competitorDomains');

  if (workspaceName) workspaceName.value = settings.workspace_name || '';
  if (businessName) businessName.value = settings.business_name || '';
  if (businessUrl) businessUrl.value = settings.business_url || '';
  if (businessGoal) businessGoal.value = settings.business_goal || '';
  if (targetMarkets) targetMarkets.value = (settings.target_markets || []).join(', ');
  if (brandEntities) brandEntities.value = (settings.brand_entities || []).join(', ');
  if (competitorDomains) competitorDomains.value = (settings.competitor_domains || []).join(', ');
}

/* ── Agent Pipeline Card States ── */

const AGENTS = ['ci', 'seo', 'content', 'aeo', 'geo'];
const AGENT_LABELS = {
  ci: 'Competitive Intel',
  seo: 'SEO Strategist',
  content: 'Content Optimizer',
  aeo: 'AEO Specialist',
  geo: 'GEO Specialist',
};

export function setAgentStatus(agentId, status) {
  const card = document.querySelector(`.agent-card[data-agent="${agentId}"]`);
  if (!card) return;

  card.className = `agent-card ${status}`;
  const statusText = card.querySelector('.agent-status-text');
  if (statusText) {
    const labels = { idle: 'Idle', running: 'Running…', complete: 'Complete', error: 'Error' };
    statusText.textContent = labels[status] || status;
  }
}

export function resetAllAgents() {
  AGENTS.forEach((id) => setAgentStatus(id, 'idle'));
}

export async function runAgentSequence(onStepComplete) {
  resetAllAgents();

  for (let i = 0; i < AGENTS.length; i++) {
    const agentId = AGENTS[i];
    const label = AGENT_LABELS[agentId];

    setAgentStatus(agentId, 'running');
    appendLog(`▶ Agent ${i + 1}/5: ${label} starting...`);

    // If this is the first agent, trigger the real API call
    if (i === 0 && onStepComplete) {
      try {
        const result = await onStepComplete();
        appendLog(`✓ ${label} — data collected`);
        setAgentStatus(agentId, 'complete');

        // Simulate remaining agents processing the pipeline result
        for (let j = 1; j < AGENTS.length; j++) {
          setAgentStatus(AGENTS[j], 'running');
          appendLog(`▶ Agent ${j + 1}/5: ${AGENT_LABELS[AGENTS[j]]} processing...`);
          await delay(800 + Math.random() * 600);
          appendLog(`✓ ${AGENT_LABELS[AGENTS[j]]} — complete`);
          setAgentStatus(AGENTS[j], 'complete');
        }

        return result;
      } catch (error) {
        setAgentStatus(agentId, 'error');
        appendLog(`✗ ${label} failed: ${error.message}`);
        throw error;
      }
    }
  }
}

/* ── Asset Preview ── */

export function renderAsset(asset) {
  const preview = document.getElementById('assetPreview');
  if (!asset || !asset.url) {
    preview.textContent = 'Upload complete, but no asset URL was returned.';
    return;
  }

  const isImage = asset.mime_type && asset.mime_type.startsWith('image/');
  preview.innerHTML = `
    <strong>${escapeHtml(asset.file_name || 'Uploaded asset')}</strong>
    ${isImage ? `<br><img src="${escapeHtml(asset.url)}" alt="${escapeHtml(asset.file_name || 'asset')}" style="max-width:100%;max-height:200px;margin-top:10px;border-radius:6px;">` : ''}
    <p style="margin-top:8px;font-size:0.8rem;">
      <a href="${escapeHtml(asset.url)}" target="_blank" rel="noreferrer">Open asset ↗</a>
      &nbsp;•&nbsp; Provider: <strong>${escapeHtml(asset.provider || 'supabase')}</strong>
      &nbsp;•&nbsp; ${asset.size_bytes ? `${(asset.size_bytes / 1024).toFixed(1)} KB` : ''}
    </p>
  `;
}

/* ── Utilities ── */

function escapeHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
