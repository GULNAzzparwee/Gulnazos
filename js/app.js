import {
  getDashboard,
  getHealth,
  runPipeline,
  saveSource,
  uploadAsset,
  getSources,
  getFeedItems,
  getCrawledPages,
  getActions,
  getPipelineRuns,
  getKeywordClusters,
  saveKeywordCluster,
  getContentBriefs,
  getSeoMetrics,
  getSearchQueries,
  getSettings,
  saveSettings,
  semanticSearch,
} from './services/api.js';

import {
  appendLog,
  initTabs,
  renderAsset,
  renderDashboard,
  resetAllAgents,
  runAgentSequence,
  setAgentStatus,
  setConnection,
  setPipelineStatus,
  showToast,
  renderSourcesList,
  renderFeedItems,
  renderCrawledPages,
  renderActionsList,
  renderPipelineRuns,
  renderKeywordClusters,
  renderContentBriefs,
  renderSearchQueries,
  renderSeoMetrics,
  renderSettings,
} from './components/dashboard.js';

/* ── DOM References ── */
const sourceForm = document.getElementById('sourceForm');
const assetForm = document.getElementById('assetForm');
const clusterForm = document.getElementById('clusterForm');
const settingsForm = document.getElementById('settingsForm');
const runPipelineBtn = document.getElementById('runPipelineBtn');
const refreshDashboardBtn = document.getElementById('refreshDashboardBtn');
const semanticSearchBtn = document.getElementById('semanticSearchBtn');

/* ── Radio option styling ── */
function initRadios() {
  document.querySelectorAll('.radio-option input[type="radio"]').forEach((radio) => {
    radio.addEventListener('change', () => {
      document.querySelectorAll('.radio-option').forEach((opt) => opt.classList.remove('selected'));
      radio.closest('.radio-option').classList.add('selected');
    });
  });
}

/* ── Boot ── */
async function boot() {
  initTabs();
  initRadios();
  bindEvents();
  await checkApi();
  await refreshDashboard();
}

function bindEvents() {
  sourceForm.addEventListener('submit', handleSaveSource);
  assetForm.addEventListener('submit', handleUploadAsset);
  runPipelineBtn.addEventListener('click', handleRunPipeline);
  refreshDashboardBtn.addEventListener('click', refreshDashboard);
  if (clusterForm) clusterForm.addEventListener('submit', handleSaveCluster);
  if (settingsForm) settingsForm.addEventListener('submit', handleSaveSettings);
  if (semanticSearchBtn) semanticSearchBtn.addEventListener('click', handleSemanticSearch);
  window.addEventListener('refresh-dashboard', refreshDashboard);
}

/* ── API Health Check ── */
async function checkApi() {
  try {
    const health = await getHealth();
    const missing = health.missing_env || [];
    if (missing.length) {
      setConnection(`${missing.length} env missing`, 'warn');
      appendLog(`API running. Missing env vars: ${missing.join(', ')}`);
    } else {
      setConnection('Synced', 'ok');
      appendLog('API connected — all environment variables loaded.');
    }
  } catch (error) {
    setConnection('Offline', 'offline');
    appendLog(`API check failed: ${error.message}`);
  }
}

/* ── Dashboard Refresh ── */
async function refreshDashboard() {
  try {
    const data = await getDashboard();
    renderDashboard(data);

    // Fetch details
    const sourcesRes = await getSources();
    const feedItemsRes = await getFeedItems();
    const crawledPagesRes = await getCrawledPages();
    const actionsRes = await getActions();
    const runsRes = await getPipelineRuns();
    const clustersRes = await getKeywordClusters();
    const briefsRes = await getContentBriefs();
    const seoRes = await getSeoMetrics();
    const queriesRes = await getSearchQueries();
    const settingsRes = await getSettings();

    // Render lists
    renderSourcesList(sourcesRes.sources || []);
    renderFeedItems(feedItemsRes.feed_items || []);
    renderCrawledPages(crawledPagesRes.pages || []);
    renderActionsList(actionsRes.actions || []);
    renderPipelineRuns(runsRes.runs || []);
    renderKeywordClusters(clustersRes.clusters || []);
    renderContentBriefs(briefsRes.briefs || []);
    renderSearchQueries(queriesRes.queries || []);
    renderSeoMetrics(seoRes.snapshots || [], seoRes.metrics || []);
    renderSettings(settingsRes.settings || {});

    appendLog('Dashboard details refreshed.');
  } catch (error) {
    appendLog(`Dashboard refresh failed: ${error.message}`);
  }
}

/* ── Save Source ── */
async function handleSaveSource(event) {
  event.preventDefault();
  const tags = document.getElementById('sourceTags').value
    .split(',')
    .map((tag) => tag.trim())
    .filter(Boolean);

  const source = {
    source_type: document.getElementById('sourceType').value,
    name: document.getElementById('sourceName').value.trim(),
    url: document.getElementById('sourceUrl').value.trim(),
    tags,
  };

  try {
    const result = await saveSource(source);
    showToast(`Saved source: ${result.source?.name || source.name}`, 'success');
    appendLog(`✓ Saved source: ${result.source?.name || source.name}`);
    sourceForm.reset();
    await refreshDashboard();
  } catch (error) {
    showToast(`Source save failed: ${error.message}`, 'error');
    appendLog(`✗ Source save failed: ${error.message}`);
  }
}

/* ── Save Cluster ── */
async function handleSaveCluster(event) {
  event.preventDefault();
  const secondaryKeywords = document.getElementById('clusterSecondaryKeywords').value
    .split(',')
    .map((k) => k.trim())
    .filter(Boolean);

  const cluster = {
    name: document.getElementById('clusterName').value.trim(),
    primary_keyword: document.getElementById('clusterPrimaryKeyword').value.trim(),
    secondary_keywords: secondaryKeywords,
    intent: document.getElementById('clusterIntent').value,
    priority: document.getElementById('clusterPriority').value,
    notes: document.getElementById('clusterNotes').value.trim(),
  };

  try {
    await saveKeywordCluster(cluster);
    showToast('Keyword cluster saved successfully', 'success');
    clusterForm.reset();
    await refreshDashboard();
  } catch (error) {
    showToast(`Failed to save cluster: ${error.message}`, 'error');
  }
}

/* ── Save Settings ── */
async function handleSaveSettings(event) {
  event.preventDefault();
  const settings = {
    workspace_name: document.getElementById('workspaceName').value.trim(),
    business_name: document.getElementById('businessName').value.trim(),
    business_url: document.getElementById('businessUrl').value.trim(),
    business_goal: document.getElementById('businessGoal').value.trim(),
    target_markets: document.getElementById('targetMarkets').value.split(',').map(m => m.trim()).filter(Boolean),
    brand_entities: document.getElementById('brandEntities').value.split(',').map(b => b.trim()).filter(Boolean),
    competitor_domains: document.getElementById('competitorDomains').value.split(',').map(d => d.trim()).filter(Boolean),
  };

  try {
    await saveSettings(settings);
    showToast('Workspace settings saved successfully', 'success');
    await refreshDashboard();
  } catch (error) {
    showToast(`Failed to save settings: ${error.message}`, 'error');
  }
}

/* ── Run Pipeline with Agent Visualization ── */
async function handleRunPipeline() {
  runPipelineBtn.disabled = true;
  setPipelineStatus('Running');
  appendLog('═══════════════════════════════════════');
  appendLog('Pipeline started — 5-agent sequential execution');

  try {
    const result = await runAgentSequence(async () => {
      return await runPipeline();
    });

    setPipelineStatus('Complete');
    appendLog('═══════════════════════════════════════');
    appendLog(result.message || 'Pipeline completed successfully.');

    if (result.summary) {
      const s = result.summary;
      appendLog(`Summary: ${s.sources || 0} sources → ${s.feed_items || 0} feeds → ${s.pages || 0} pages → ${s.chunks || 0} chunks → ${s.actions || 0} actions`);
    }

    await refreshDashboard();
  } catch (error) {
    setPipelineStatus('Failed');
    appendLog(`Pipeline failed: ${error.message}`);
  } finally {
    runPipelineBtn.disabled = false;
  }
}

/* ── Upload Asset ── */
async function handleUploadAsset(event) {
  event.preventDefault();
  const file = document.getElementById('assetFile').files[0];
  if (!file) {
    appendLog('Choose an asset file before uploading.');
    return;
  }

  const formData = new FormData();
  formData.append('file', file);
  formData.append('purpose', document.getElementById('assetPurpose').value.trim());

  try {
    appendLog(`Uploading ${file.name} to Supabase Storage...`);
    const result = await uploadAsset(formData);
    renderAsset(result.asset);
    appendLog('✓ Asset uploaded and saved to Supabase Storage.');
    showToast('Asset uploaded successfully', 'success');
    assetForm.reset();
    await refreshDashboard();
  } catch (error) {
    appendLog(`✗ Asset upload failed: ${error.message}`);
    showToast(`Asset upload failed: ${error.message}`, 'error');
  }
}

/* ── Semantic Search ── */
async function handleSemanticSearch() {
  const input = document.getElementById('semanticQuery');
  const resultsEl = document.getElementById('semanticResults');
  const query = input ? input.value.trim() : '';

  if (!query) {
    showToast('Enter a search query first', 'error');
    return;
  }

  if (semanticSearchBtn) semanticSearchBtn.disabled = true;
  if (resultsEl) resultsEl.innerHTML = '<p style="color:var(--muted);font-size:0.84rem;">Searching with Jina AI embeddings…</p>';

  try {
    const result = await semanticSearch(query);
    const items = result.results || [];

    if (!items.length) {
      resultsEl.innerHTML = '<p style="color:var(--muted);font-size:0.84rem;">No matching chunks found. Run the pipeline first to embed content.</p>';
      return;
    }

    resultsEl.innerHTML = items.map((item) => `
      <div style="border:1px solid var(--line);border-radius:8px;padding:12px;margin-bottom:10px;background:var(--surface);">
        <div style="display:flex;justify-content:space-between;margin-bottom:6px;">
          <span style="font-size:0.72rem;font-weight:700;color:var(--muted);text-transform:uppercase;">Chunk</span>
          <span style="font-size:0.72rem;font-weight:700;color:var(--green);">Similarity: ${item.similarity ? (item.similarity * 100).toFixed(1) + '%' : 'N/A'}</span>
        </div>
        <p style="font-size:0.82rem;line-height:1.6;color:var(--ink-secondary);">${escapeHtml((item.content || '').substring(0, 320))}${(item.content || '').length > 320 ? '…' : ''}</p>
      </div>
    `).join('');

    appendLog(`✓ Semantic search for "${query}" returned ${items.length} results.`);
  } catch (error) {
    if (resultsEl) resultsEl.innerHTML = `<p style="color:var(--red);font-size:0.84rem;">Search failed: ${error.message}</p>`;
    appendLog(`✗ Semantic search failed: ${error.message}`);
  } finally {
    if (semanticSearchBtn) semanticSearchBtn.disabled = false;
  }
}

function escapeHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}

/* ── Start ── */
boot();
