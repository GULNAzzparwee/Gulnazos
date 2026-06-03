const jsonHeaders = {
  "Content-Type": "application/json"
};

async function parseResponse(response) {
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.error || `Request failed with ${response.status}`);
  }
  return payload;
}

export async function getHealth() {
  return parseResponse(await fetch("/api/health"));
}

export async function getDashboard() {
  return parseResponse(await fetch("/api/dashboard"));
}

export async function saveSource(source) {
  return parseResponse(await fetch("/api/sources", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(source)
  }));
}

export async function runPipeline() {
  return parseResponse(await fetch("/api/run", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({})
  }));
}

export async function uploadAsset(formData) {
  return parseResponse(await fetch("/api/upload", {
    method: "POST",
    body: formData
  }));
}
export async function getSources() {
  return parseResponse(await fetch("/api/sources"));
}

export async function deleteSource(id) {
  return parseResponse(await fetch(`/api/sources?id=${encodeURIComponent(id)}`, {
    method: "DELETE"
  }));
}

export async function getFeedItems() {
  return parseResponse(await fetch("/api/feed-items"));
}

export async function getCrawledPages() {
  return parseResponse(await fetch("/api/crawled-pages"));
}

export async function getActions(status = null) {
  const url = status ? `/api/actions?status=${encodeURIComponent(status)}` : "/api/actions";
  return parseResponse(await fetch(url));
}

export async function updateAction(id, status, ownerNotes = null) {
  const body = { id };
  if (status) body.status = status;
  if (ownerNotes !== null) body.owner_notes = ownerNotes;
  return parseResponse(await fetch("/api/actions", {
    method: "PATCH",
    headers: jsonHeaders,
    body: JSON.stringify(body)
  }));
}

export async function getPipelineRuns() {
  return parseResponse(await fetch("/api/pipeline-runs"));
}

export async function getKeywordClusters() {
  return parseResponse(await fetch("/api/keyword-clusters"));
}

export async function saveKeywordCluster(data) {
  return parseResponse(await fetch("/api/keyword-clusters", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(data)
  }));
}

export async function getContentBriefs() {
  return parseResponse(await fetch("/api/content-briefs"));
}

export async function getSeoMetrics() {
  return parseResponse(await fetch("/api/seo-metrics"));
}

export async function getSearchQueries() {
  return parseResponse(await fetch("/api/search-queries"));
}

export async function getSettings() {
  return parseResponse(await fetch("/api/settings"));
}

export async function saveSettings(data) {
  return parseResponse(await fetch("/api/settings", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(data)
  }));
}

export async function semanticSearch(query, count = 10) {
  const url = `/api/semantic-search?q=${encodeURIComponent(query)}&count=${count}`;
  return parseResponse(await fetch(url));
}
