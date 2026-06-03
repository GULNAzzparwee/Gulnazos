import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler
from pathlib import Path


LOCAL_DATA_PATH = Path(
    os.environ.get(
        "LOCAL_DATA_PATH",
        str(Path(os.environ.get("TMPDIR", "/tmp")) / "growth-intelligence-local-data.json")
        if os.environ.get("VERCEL")
        else str(Path(__file__).resolve().parent.parent / ".local-data.json"),
    )
)
REQUIRED_ENV = [
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "JINA_API_KEY",
    "GEMINI_API_KEY",
]


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        self._send_json({"ok": True})

    def do_GET(self):
        try:
            route = self._route()
            if route == "/api/health":
                self._send_json({
                    "ok": True,
                    "missing_env": [key for key in REQUIRED_ENV if not os.environ.get(key)],
                })
                return
            if route == "/api/dashboard":
                self._send_json(get_dashboard())
                return
            if route == "/api/sources":
                self._send_json(get_sources())
                return
            if route == "/api/feed-items":
                self._send_json(get_feed_items())
                return
            if route == "/api/crawled-pages":
                self._send_json(get_crawled_pages())
                return
            if route == "/api/actions":
                params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                status_filter = params.get("status", [None])[0]
                self._send_json(get_actions(status_filter))
                return
            if route == "/api/pipeline-runs":
                self._send_json(get_pipeline_runs())
                return
            if route == "/api/keyword-clusters":
                self._send_json(get_keyword_clusters())
                return
            if route == "/api/content-briefs":
                self._send_json(get_content_briefs())
                return
            if route == "/api/seo-metrics":
                self._send_json(get_seo_metrics())
                return
            if route == "/api/search-queries":
                self._send_json(get_search_queries())
                return
            if route == "/api/settings":
                self._send_json(get_settings())
                return
            if route == "/api/semantic-search":
                params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                query = params.get("q", [None])[0]
                if not query:
                    self._send_json({"error": "Missing q parameter"}, status=400)
                    return
                results = semantic_search(query, match_count=10)
                self._send_json({"ok": True, "results": results})
                return
            self._send_json({"error": "Route not found"}, status=404)
        except Exception as error:
            self._send_json({"error": str(error)}, status=500)

    def do_POST(self):
        try:
            route = self._route()
            if route == "/api/sources":
                payload = self._read_json()
                source = save_source(payload)
                self._send_json({"ok": True, "source": source})
                return
            if route == "/api/run":
                result = run_pipeline()
                self._send_json(result)
                return
            if route == "/api/upload":
                asset = upload_asset(self)
                self._send_json({"ok": True, "asset": asset})
                return
            if route == "/api/keyword-clusters":
                payload = self._read_json()
                cluster = save_keyword_cluster(payload)
                self._send_json({"ok": True, "cluster": cluster})
                return
            if route == "/api/settings":
                payload = self._read_json()
                settings = save_settings(payload)
                self._send_json({"ok": True, "settings": settings})
                return
            self._send_json({"error": "Route not found"}, status=404)
        except Exception as error:
            self._send_json({"error": str(error)}, status=500)

    def do_PATCH(self):
        try:
            route = self._route()
            if route == "/api/actions":
                payload = self._read_json()
                action = update_action(payload)
                self._send_json({"ok": True, "action": action})
                return
            self._send_json({"error": "Route not found"}, status=404)
        except Exception as error:
            self._send_json({"error": str(error)}, status=500)

    def do_DELETE(self):
        try:
            route = self._route()
            params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if route == "/api/sources":
                source_id = params.get("id", [None])[0]
                if not source_id:
                    self._send_json({"error": "Missing id parameter"}, status=400)
                    return
                delete_source(source_id)
                self._send_json({"ok": True, "deleted": source_id})
                return
            self._send_json({"error": "Route not found"}, status=404)
        except Exception as error:
            self._send_json({"error": str(error)}, status=500)

    def _route(self):
        path = urllib.parse.urlparse(self.path).path
        if path.startswith("/api/index.py/"):
            return path.replace("/api/index.py", "", 1)
        return path.rstrip("/") or "/"

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if not length:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw or "{}")

    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


# =========================================================
# Gemini 2.5 Flash
# =========================================================

def call_gemini(prompt):
    """Call Gemini 2.5 Flash and return the text response, or empty string on failure."""
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if not gemini_key:
        return ""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 1024,
        },
    }
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=45) as response:
            res_data = json.loads(response.read().decode("utf-8"))
            return res_data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as err:
        return ""


def parse_gemini_json(raw):
    """Strip markdown fences and parse JSON from Gemini response."""
    cleaned = re.sub(r"```json\s*", "", raw)
    cleaned = re.sub(r"```\s*", "", cleaned)
    return json.loads(cleaned.strip())


# =========================================================
# Jina AI Embeddings
# =========================================================

def embed_text(text):
    """Embed text via Jina AI. Returns list of floats or None."""
    api_key = os.environ.get("JINA_API_KEY")
    if not api_key or not text:
        return None

    payload = {
        "model": os.environ.get("JINA_EMBEDDING_MODEL", "jina-embeddings-v3"),
        "task": "retrieval.passage",
        "dimensions": 1024,
        "input": [text[:7000]],
    }
    try:
        response = http_json(
            "https://api.jina.ai/v1/embeddings",
            method="POST",
            payload=payload,
            headers={"Authorization": f"Bearer {api_key}"},
        )
        return response["data"][0]["embedding"]
    except Exception:
        return None


def embed_query(text):
    """Embed a search query via Jina AI for similarity lookup."""
    api_key = os.environ.get("JINA_API_KEY")
    if not api_key or not text:
        return None

    payload = {
        "model": os.environ.get("JINA_EMBEDDING_MODEL", "jina-embeddings-v3"),
        "task": "retrieval.query",
        "dimensions": 1024,
        "input": [text[:500]],
    }
    try:
        response = http_json(
            "https://api.jina.ai/v1/embeddings",
            method="POST",
            payload=payload,
            headers={"Authorization": f"Bearer {api_key}"},
        )
        return response["data"][0]["embedding"]
    except Exception:
        return None


def semantic_search(query_text, match_count=5):
    """Find semantically similar chunks for a query using Jina + Supabase pgvector."""
    embedding = embed_query(query_text)
    if not embedding or not supabase_ready():
        return []

    try:
        vector_str = "[" + ",".join(str(v) for v in embedding) + "]"
        payload = {
            "query_embedding": vector_str,
            "match_count": match_count,
            "minimum_similarity": 0.5,
        }
        result = http_json(
            f"{os.environ['SUPABASE_URL'].rstrip('/')}/rest/v1/rpc/match_content_chunks",
            method="POST",
            payload=payload,
            headers=supabase_headers(),
        )
        return result if isinstance(result, list) else []
    except Exception:
        return []


# =========================================================
# Dashboard
# =========================================================

def get_dashboard():
    if supabase_ready():
        return {
            "counts": {
                "sources": count_table("sources"),
                "feed_items": count_table("feed_items"),
                "pages": count_table("crawled_pages"),
                "chunks": count_table("content_chunks"),
                "actions": count_table("content_actions", "status=eq.open"),
                "total_actions": count_table("content_actions"),
                "search_queries": count_table("search_queries"),
                "keyword_clusters": count_table("keyword_clusters"),
                "content_briefs": count_table("content_briefs"),
                "pipeline_runs": count_table("pipeline_runs"),
                "assets": count_table("assets"),
            },
            "actions": select_table("content_actions", "id,priority,action_type,target,reason,status,source_url,created_at", order="created_at.desc", limit=20),
            "recent_runs": select_table("pipeline_runs", "id,status,sources_processed,feed_items_collected,pages_crawled,actions_generated,started_at,completed_at,duration_ms", order="started_at.desc", limit=5),
        }

    data = load_local_data()
    open_actions = [a for a in data["actions"] if a.get("status", "open") == "open"]
    return {
        "counts": {
            "sources": len(data["sources"]),
            "feed_items": len(data["feed_items"]),
            "pages": len(data["pages"]),
            "chunks": len(data["chunks"]),
            "actions": len(open_actions),
            "total_actions": len(data["actions"]),
            "search_queries": len(data.get("search_queries", [])),
            "keyword_clusters": len(data.get("keyword_clusters", [])),
            "content_briefs": len(data.get("content_briefs", [])),
            "pipeline_runs": len(data.get("pipeline_runs", [])),
            "assets": len(data.get("assets", [])),
        },
        "actions": data["actions"][-20:],
        "recent_runs": data.get("pipeline_runs", [])[-5:],
    }


# =========================================================
# Sources
# =========================================================

def get_sources():
    if supabase_ready():
        sources = select_table("sources", "id,source_type,name,url,tags,is_active,items_found,last_checked_at,last_error,created_at", order="created_at.desc", limit=100)
        return {"ok": True, "sources": sources}
    data = load_local_data()
    return {"ok": True, "sources": data["sources"]}


def save_source(payload):
    source_type = payload.get("source_type", "rss")
    if source_type not in {"rss", "url", "sitemap"}:
        raise ValueError("Source type must be rss, url, or sitemap")

    source = {
        "id": str(uuid.uuid4()),
        "source_type": source_type,
        "name": payload.get("name", "Untitled source").strip(),
        "url": payload.get("url", "").strip(),
        "tags": payload.get("tags", []),
        "is_active": True,
        "items_found": 0,
    }
    if not source["url"].startswith(("http://", "https://")):
        raise ValueError("Source URL must start with http:// or https://")

    if supabase_ready():
        existing = select_by_url("sources", source["url"], "id,source_type,name,url,tags,is_active")
        if existing:
            source["id"] = existing[0]["id"]
        created = upsert_table("sources", source, "url")
        return created[0] if created else source

    data = load_local_data()
    data["sources"] = [s for s in data["sources"] if s.get("url") != source["url"]]
    data["sources"].append(source)
    save_local_data(data)
    return source


def delete_source(source_id):
    if supabase_ready():
        delete_by_id("sources", source_id)
        return
    data = load_local_data()
    data["sources"] = [s for s in data["sources"] if s.get("id") != source_id]
    save_local_data(data)


# =========================================================
# Feed Items
# =========================================================

def get_feed_items():
    if supabase_ready():
        items = select_table("feed_items", "id,source_id,title,url,summary,query_ideas,collected_at", order="collected_at.desc", limit=50)
        return {"ok": True, "feed_items": items}
    data = load_local_data()
    return {"ok": True, "feed_items": data["feed_items"][-50:]}


# =========================================================
# Crawled Pages
# =========================================================

def get_crawled_pages():
    if supabase_ready():
        pages = select_table("crawled_pages", "id,source_id,url,title,meta_description,word_count,content_score,seo_score,status_code,crawled_at", order="crawled_at.desc", limit=50)
        return {"ok": True, "pages": pages}
    data = load_local_data()
    return {"ok": True, "pages": data["pages"][-50:]}


# =========================================================
# Content Actions
# =========================================================

def get_actions(status_filter=None):
    if supabase_ready():
        cols = "id,priority,action_type,target,reason,source_url,status,owner_notes,created_at"
        if status_filter and status_filter in ("open", "in_progress", "done", "ignored"):
            extra = urllib.parse.urlencode({"status": f"eq.{status_filter}"})
            actions = select_table_with_filter("content_actions", cols, extra, order="created_at.desc", limit=50)
        else:
            actions = select_table("content_actions", cols, order="created_at.desc", limit=50)
        return {"ok": True, "actions": actions}

    data = load_local_data()
    actions = data["actions"]
    if status_filter:
        actions = [a for a in actions if a.get("status") == status_filter]
    return {"ok": True, "actions": actions[-50:]}


def update_action(payload):
    action_id = payload.get("id")
    new_status = payload.get("status")
    notes = payload.get("owner_notes")

    if not action_id:
        raise ValueError("Missing action id")
    if new_status and new_status not in ("open", "in_progress", "done", "ignored"):
        raise ValueError("Invalid status")

    update = {}
    if new_status:
        update["status"] = new_status
    if notes is not None:
        update["owner_notes"] = notes

    if supabase_ready():
        result = patch_by_id("content_actions", action_id, update)
        return result[0] if result else {"id": action_id, **update}

    data = load_local_data()
    for action in data["actions"]:
        if action.get("id") == action_id:
            action.update(update)
            save_local_data(data)
            return action
    raise ValueError("Action not found")


# =========================================================
# Pipeline Runs
# =========================================================

def get_pipeline_runs():
    if supabase_ready():
        runs = select_table("pipeline_runs", "id,status,trigger_type,sources_processed,feed_items_collected,pages_crawled,chunks_created,actions_generated,queries_generated,error_message,started_at,completed_at,duration_ms", order="started_at.desc", limit=20)
        return {"ok": True, "runs": runs}
    data = load_local_data()
    return {"ok": True, "runs": data.get("pipeline_runs", [])[-20:]}


# =========================================================
# Keyword Clusters
# =========================================================

def get_keyword_clusters():
    if supabase_ready():
        clusters = select_table("keyword_clusters", "id,name,primary_keyword,secondary_keywords,intent,difficulty,priority,notes,created_at", order="created_at.desc", limit=50)
        return {"ok": True, "clusters": clusters}
    data = load_local_data()
    return {"ok": True, "clusters": data.get("keyword_clusters", [])}


def save_keyword_cluster(payload):
    cluster = {
        "id": str(uuid.uuid4()),
        "name": payload.get("name", "").strip(),
        "primary_keyword": payload.get("primary_keyword", "").strip(),
        "secondary_keywords": payload.get("secondary_keywords", []),
        "intent": payload.get("intent", "informational"),
        "difficulty": payload.get("difficulty", "unknown"),
        "priority": payload.get("priority", "medium"),
        "notes": payload.get("notes", ""),
    }
    if not cluster["name"] or not cluster["primary_keyword"]:
        raise ValueError("Cluster name and primary keyword are required")

    if supabase_ready():
        created = upsert_table("keyword_clusters", cluster, "primary_keyword")
        return created[0] if created else cluster

    data = load_local_data()
    data.setdefault("keyword_clusters", [])
    data["keyword_clusters"] = [c for c in data["keyword_clusters"] if c.get("primary_keyword") != cluster["primary_keyword"]]
    data["keyword_clusters"].append(cluster)
    save_local_data(data)
    return cluster


# =========================================================
# Content Briefs
# =========================================================

def get_content_briefs():
    if supabase_ready():
        briefs = select_table("content_briefs", "id,title,target_keyword,outline,recommended_faqs,status,created_at", order="created_at.desc", limit=50)
        return {"ok": True, "briefs": briefs}
    data = load_local_data()
    return {"ok": True, "briefs": data.get("content_briefs", [])}


# =========================================================
# SEO Metrics
# =========================================================

def get_seo_metrics():
    if supabase_ready():
        snapshots = select_table("seo_snapshots", "*", order="snapshot_date.desc", limit=30)
        metrics = select_table("seo_metrics", "id,page_url,query,clicks,impressions,ctr,average_position,measured_on", order="measured_on.desc", limit=50)
        return {"ok": True, "snapshots": snapshots, "metrics": metrics}
    data = load_local_data()
    return {"ok": True, "snapshots": data.get("seo_snapshots", []), "metrics": data.get("seo_metrics", [])}


# =========================================================
# Search Queries
# =========================================================

def get_search_queries():
    if supabase_ready():
        queries = select_table("search_queries", "id,feed_item_id,query_text,query_type,intent,priority,status,created_at", order="created_at.desc", limit=50)
        return {"ok": True, "queries": queries}
    data = load_local_data()
    return {"ok": True, "queries": data.get("search_queries", [])}


# =========================================================
# Settings
# =========================================================

def get_settings():
    if supabase_ready():
        settings = select_table("settings", "*", limit=1)
        return {"ok": True, "settings": settings[0] if settings else {}}
    data = load_local_data()
    return {"ok": True, "settings": data.get("settings", {})}


def save_settings(payload):
    settings = {
        "settings_key": "main",
        "workspace_name": payload.get("workspace_name", "Growth Intelligence OS").strip(),
        "business_name": payload.get("business_name", "").strip(),
        "business_url": payload.get("business_url", "").strip(),
        "business_goal": payload.get("business_goal", "").strip(),
        "target_keywords": payload.get("target_keywords", []),
        "target_markets": payload.get("target_markets", []),
        "brand_entities": payload.get("brand_entities", []),
        "competitor_domains": payload.get("competitor_domains", []),
    }

    if supabase_ready():
        result = upsert_table("settings", settings, "settings_key")
        return result[0] if result else settings

    data = load_local_data()
    data["settings"] = settings
    save_local_data(data)
    return settings


# =========================================================
# Asset Upload — Supabase Storage
# =========================================================

def upload_asset(request_handler):
    import cgi

    form = cgi.FieldStorage(
        fp=request_handler.rfile,
        headers=request_handler.headers,
        environ={
            "REQUEST_METHOD": "POST",
            "CONTENT_TYPE": request_handler.headers.get("Content-Type"),
        },
    )
    file_item = form["file"] if "file" in form else None
    if file_item is None or not getattr(file_item, "filename", ""):
        raise ValueError("No file was uploaded")

    file_bytes = file_item.file.read()
    purpose = form.getfirst("purpose", "")
    file_name = sanitize_filename(file_item.filename)

    upload_url = supabase_upload(file_bytes, file_name, file_item.type)

    asset = {
        "id": str(uuid.uuid4()),
        "file_name": file_name,
        "file_id": None,
        "url": upload_url,
        "thumbnail_url": upload_url,
        "mime_type": file_item.type,
        "size_bytes": len(file_bytes),
        "purpose": purpose,
        "provider": "supabase",
        "raw_response": {"url": upload_url},
    }

    if supabase_ready():
        inserted = insert_table("assets", asset)
        return inserted[0] if inserted else asset

    data = load_local_data()
    data["assets"].append(asset)
    save_local_data(data)
    return asset


def supabase_upload(file_bytes, file_name, mime_type="application/octet-stream"):
    """Upload a file to Supabase Storage and return the public URL."""
    if not supabase_ready():
        raise ValueError("Supabase is not configured. Add SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY to .env")

    bucket = os.environ.get("SUPABASE_STORAGE_BUCKET", "assets")
    base = os.environ["SUPABASE_URL"].rstrip("/")
    path = f"uploads/{int(time.time())}-{file_name}"
    url = f"{base}/storage/v1/object/{bucket}/{path}"

    req = urllib.request.Request(
        url,
        data=file_bytes,
        method="POST",
        headers={
            "Authorization": f"Bearer {os.environ['SUPABASE_SERVICE_ROLE_KEY']}",
            "apikey": os.environ["SUPABASE_SERVICE_ROLE_KEY"],
            "Content-Type": mime_type,
            "x-upsert": "true",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60):
            pass
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Supabase Storage upload failed {err.code}: {detail[:300]}")

    public_url = f"{base}/storage/v1/object/public/{bucket}/{path}"
    return public_url


# =========================================================
# Pipeline Execution
# =========================================================

def run_pipeline():
    start_time = time.time()
    run_record = create_pipeline_run()

    try:
        data = load_current_records()
        sources = [s for s in data["sources"] if s.get("is_active", True)]
        if not sources:
            seed_demo_source()
            data = load_current_records()
            sources = data["sources"]

        feed_items = []
        pages = []
        chunks = []
        search_queries = []
        errors = []

        for source in sources[:10]:
            source_type = source.get("source_type")
            try:
                if source_type == "rss":
                    items = read_rss_source(source)
                    feed_items.extend(items)
                    update_source_status(source.get("id"), len(items))
                elif source_type == "sitemap":
                    sitemap_pages = read_sitemap_source(source)
                    pages.extend(sitemap_pages)
                    update_source_status(source.get("id"), len(sitemap_pages))
                else:
                    page = crawl_url(source.get("url"), source.get("id"))
                    if page:
                        pages.append(page)
                    update_source_status(source.get("id"), 1 if page else 0)
            except Exception as src_err:
                errors.append(f"{source.get('name', source.get('url'))}: {src_err}")
                update_source_error(source.get("id"), str(src_err))

        # Generate search queries from feed items using Gemini
        for item in feed_items:
            for idea in item.get("query_ideas", []):
                query_type = classify_query_type(idea)
                intent = classify_intent(idea)
                search_queries.append({
                    "id": str(uuid.uuid4()),
                    "feed_item_id": item["id"],
                    "query_text": idea,
                    "query_type": query_type,
                    "intent": intent,
                    "priority": "medium",
                    "status": "new",
                })

        # Embed page chunks with Jina AI
        for page in pages[:12]:
            page["seo_score"] = calculate_seo_score(page)
            page["content_score"] = calculate_content_score(page)
            chunk = create_chunk(page)
            embedding = embed_text(chunk["content"])
            chunk["embedding_json"] = embedding
            chunks.append(chunk)

        # Build actions and AI content briefs via Gemini
        actions = build_actions(feed_items, pages, chunks)
        content_briefs = build_content_briefs(actions, feed_items)

        duration_ms = int((time.time() - start_time) * 1000)
        persist_pipeline(run_record["id"] if run_record else None, feed_items, pages, chunks, actions, search_queries, content_briefs)
        complete_pipeline_run(run_record, len(sources), len(feed_items), len(pages), len(chunks), len(actions), len(search_queries), duration_ms)

        result = {
            "ok": True,
            "message": "Pipeline completed successfully.",
            "summary": {
                "sources": len(sources),
                "feed_items": len(feed_items),
                "pages": len(pages),
                "chunks": len(chunks),
                "actions": len(actions),
                "queries": len(search_queries),
                "briefs": len(content_briefs),
                "duration_ms": duration_ms,
            },
        }
        if errors:
            result["warnings"] = errors
        return result

    except Exception as error:
        fail_pipeline_run(run_record, str(error))
        raise


def create_pipeline_run():
    run = {
        "id": str(uuid.uuid4()),
        "status": "running",
        "trigger_type": "manual",
        "sources_processed": 0,
        "feed_items_collected": 0,
        "pages_crawled": 0,
        "chunks_created": 0,
        "actions_generated": 0,
        "queries_generated": 0,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if supabase_ready():
        result = insert_table("pipeline_runs", run)
        return result[0] if result else run
    data = load_local_data()
    data.setdefault("pipeline_runs", [])
    data["pipeline_runs"].append(run)
    save_local_data(data)
    return run


def complete_pipeline_run(run_record, sources, feeds, pages, chunks, actions, queries, duration_ms):
    if not run_record:
        return
    update = {
        "status": "completed",
        "sources_processed": sources,
        "feed_items_collected": feeds,
        "pages_crawled": pages,
        "chunks_created": chunks,
        "actions_generated": actions,
        "queries_generated": queries,
        "duration_ms": duration_ms,
        "completed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if supabase_ready():
        patch_by_id("pipeline_runs", run_record["id"], update)
        return
    data = load_local_data()
    for run in data.get("pipeline_runs", []):
        if run.get("id") == run_record.get("id"):
            run.update(update)
    save_local_data(data)


def fail_pipeline_run(run_record, error_message):
    if not run_record:
        return
    update = {
        "status": "failed",
        "error_message": error_message[:500],
        "completed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if supabase_ready():
        try:
            patch_by_id("pipeline_runs", run_record["id"], update)
        except Exception:
            pass
        return
    data = load_local_data()
    for run in data.get("pipeline_runs", []):
        if run.get("id") == run_record.get("id"):
            run.update(update)
    save_local_data(data)


def update_source_status(source_id, items_found):
    if not source_id:
        return
    update = {
        "last_checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "last_success_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "items_found": items_found,
        "last_error": None,
    }
    if supabase_ready():
        try:
            patch_by_id("sources", source_id, update)
        except Exception:
            pass
        return
    data = load_local_data()
    for source in data["sources"]:
        if source.get("id") == source_id:
            source.update(update)
    save_local_data(data)


def update_source_error(source_id, error_message):
    if not source_id:
        return
    update = {
        "last_checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "last_error": error_message[:300],
    }
    if supabase_ready():
        try:
            patch_by_id("sources", source_id, update)
        except Exception:
            pass
        return
    data = load_local_data()
    for source in data["sources"]:
        if source.get("id") == source_id:
            source.update(update)
    save_local_data(data)


# =========================================================
# RSS / Sitemap / Crawl
# =========================================================

def read_rss_source(source):
    xml_text, fetch_error = fetch_text_with_error(source["url"])
    if fetch_error:
        raise RuntimeError(f"RSS fetch failed: {fetch_error}")
    if not xml_text:
        return []

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise RuntimeError(f"RSS XML parse error: {e}")

    items = []

    # RSS 2.0
    for node in root.findall(".//item")[:20]:
        title = child_text(node, "title")
        link = child_text(node, "link")
        summary = clean_text(child_text(node, "description"))
        if title and link:
            items.append({
                "id": str(uuid.uuid4()),
                "source_id": source.get("id"),
                "title": clean_text(title),
                "url": link.strip(),
                "summary": summary[:1200],
                "query_ideas": generate_query_ideas(title, summary),
                "published_at": None,
            })

    # Atom
    for node in root.findall(".//{http://www.w3.org/2005/Atom}entry")[:20]:
        title = child_text(node, "{http://www.w3.org/2005/Atom}title")
        summary = clean_text(child_text(node, "{http://www.w3.org/2005/Atom}summary"))
        link_node = node.find("{http://www.w3.org/2005/Atom}link")
        link = link_node.attrib.get("href", "") if link_node is not None else ""
        if title and link:
            items.append({
                "id": str(uuid.uuid4()),
                "source_id": source.get("id"),
                "title": clean_text(title),
                "url": link.strip(),
                "summary": summary[:1200],
                "query_ideas": generate_query_ideas(title, summary),
                "published_at": None,
            })

    return items


def read_sitemap_source(source):
    xml_text, fetch_error = fetch_text_with_error(source["url"])
    if fetch_error:
        raise RuntimeError(f"Sitemap fetch failed: {fetch_error}")
    if not xml_text:
        return []

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise RuntimeError(f"Sitemap XML parse error: {e}")

    urls = []
    for loc in root.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")[:10]:
        if loc.text:
            urls.append(loc.text.strip())

    pages = []
    for url in urls:
        page = crawl_url(url, source.get("id"))
        if page:
            pages.append(page)
    return pages


def crawl_url(url, source_id=None):
    if not url:
        return None

    html, fetch_error = fetch_text_with_error(url)
    if not html:
        return None

    parser = PageParser()
    parser.feed(html)
    body_text = clean_text(" ".join(parser.text_parts))
    domain = ""
    try:
        domain = urllib.parse.urlparse(url).netloc
    except Exception:
        pass

    return {
        "id": str(uuid.uuid4()),
        "source_id": source_id,
        "url": url,
        "domain": domain,
        "title": clean_text(parser.title)[:300],
        "meta_description": clean_text(parser.meta_description)[:500],
        "h1": clean_text(parser.h1)[:300] if parser.h1 else None,
        "headings": parser.headings[:40],
        "body_text": body_text[:12000],
        "internal_links": parser.links[:80],
        "word_count": len(body_text.split()),
        "status_code": 200,
        "seo_score": 0,
        "content_score": 0,
    }


def create_chunk(page):
    content = "\n".join([
        page.get("title", ""),
        page.get("meta_description", ""),
        " ".join(page.get("headings", [])),
        page.get("body_text", ""),
    ]).strip()[:7000]

    return {
        "id": str(uuid.uuid4()),
        "page_id": page["id"],
        "chunk_index": 0,
        "content": content,
        "token_estimate": max(1, len(content.split())),
    }


# =========================================================
# Scoring
# =========================================================

def calculate_seo_score(page):
    score = 0
    title = page.get("title", "")
    meta = page.get("meta_description", "")
    h1 = page.get("h1", "")
    headings = page.get("headings", [])
    word_count = page.get("word_count", 0)

    if title and 20 <= len(title) <= 70:
        score += 20
    elif title:
        score += 10
    if meta and 80 <= len(meta) <= 160:
        score += 15
    elif meta:
        score += 8
    if h1:
        score += 15
    if len(headings) >= 3:
        score += 15
    elif len(headings) >= 1:
        score += 8
    if word_count >= 1500:
        score += 20
    elif word_count >= 800:
        score += 15
    elif word_count >= 300:
        score += 10
    if len(page.get("internal_links", [])) >= 3:
        score += 15
    elif len(page.get("internal_links", [])) >= 1:
        score += 8

    return min(100, score)


def calculate_content_score(page):
    score = 0
    word_count = page.get("word_count", 0)
    headings = page.get("headings", [])

    if word_count >= 2000:
        score += 35
    elif word_count >= 1000:
        score += 25
    elif word_count >= 500:
        score += 15

    if len(headings) >= 5:
        score += 25
    elif len(headings) >= 2:
        score += 15

    if page.get("meta_description"):
        score += 20
    if page.get("title"):
        score += 20

    return min(100, score)


# =========================================================
# Query Classification
# =========================================================

def classify_query_type(query):
    q = query.lower()
    if q.startswith("how") or "how to" in q:
        return "how_to"
    if q.startswith("what is") or q.startswith("what are"):
        return "definition"
    if "vs" in q or "compare" in q or "difference" in q:
        return "comparison"
    if "best" in q or "top" in q or "buy" in q:
        return "buyer_question"
    if "?" in q and ("why" in q or "when" in q or "where" in q):
        return "faq"
    return "content_idea"


def classify_intent(query):
    q = query.lower()
    if "buy" in q or "price" in q or "cost" in q or "deal" in q:
        return "transactional"
    if "best" in q or "review" in q or "vs" in q or "compare" in q:
        return "commercial"
    return "informational"


# =========================================================
# Gemini-powered Query Ideas Generation
# =========================================================

def generate_query_ideas(title, summary):
    """Use Gemini 2.5 Flash to generate 3 targeted search query ideas."""
    gemini_key = os.environ.get("GEMINI_API_KEY")
    base = clean_text(title or summary)

    if not gemini_key:
        return [
            f"What is {base}?",
            f"How does {base} affect SEO strategy?",
            f"Best content ideas from {base}",
        ][:3]

    prompt = (
        f"Given this article title: '{title}' and summary: '{summary[:400]}', "
        f"generate exactly 3 search queries that a marketer or SEO professional might search for. "
        f"Make them specific, actionable, and keyword-rich. "
        f"Return ONLY a JSON array of 3 strings, nothing else. Example: [\"query 1\", \"query 2\", \"query 3\"]"
    )
    try:
        res = call_gemini(prompt)
        ideas = parse_gemini_json(res)
        if isinstance(ideas, list) and len(ideas) >= 1:
            return [str(i).strip() for i in ideas[:3]]
    except Exception:
        pass

    return [
        f"What is {base}?",
        f"How does {base} affect SEO strategy?",
        f"Best practices for {base}",
    ][:3]


# =========================================================
# Gemini-powered Content Briefs
# =========================================================

def build_content_briefs(actions, feed_items):
    briefs = []
    gemini_key = os.environ.get("GEMINI_API_KEY")

    for action in actions[:4]:
        if action.get("action_type") not in ("Create content brief", "Expand thin page"):
            continue

        target = action.get("target", "New content")
        reason = action.get("reason", "")

        if gemini_key:
            # Use Jina semantic search to find relevant existing chunks to inform the brief
            related_chunks = semantic_search(target, match_count=3)
            context_snippets = " ".join(c.get("content", "")[:300] for c in related_chunks)

            prompt = (
                f"You are an SEO content strategist. Create a detailed content brief for: '{target}'. "
                f"Reason: '{reason}'. "
                + (f"Related context from existing content: '{context_snippets[:600]}'. " if context_snippets else "")
                + f"Return ONLY a JSON object with this exact structure: "
                f'{{ "title": "string", "outline": [{{"heading": "string", "notes": "string"}}], "recommended_faqs": ["string"] }}'
            )
            try:
                res = call_gemini(prompt)
                parsed = parse_gemini_json(res)
                brief = {
                    "id": str(uuid.uuid4()),
                    "title": str(parsed.get("title", f"Brief: {target}"))[:120],
                    "target_keyword": target[:80],
                    "outline": parsed.get("outline", []),
                    "recommended_faqs": parsed.get("recommended_faqs", []),
                    "status": "draft",
                }
                briefs.append(brief)
                continue
            except Exception:
                pass

        # Fallback brief without Gemini
        brief = {
            "id": str(uuid.uuid4()),
            "title": f"Brief: {target[:120]}",
            "target_keyword": target[:80],
            "outline": [
                {"heading": "Introduction", "notes": "Hook the reader with the main value proposition"},
                {"heading": "Key Points", "notes": "Cover the main arguments and supporting data"},
                {"heading": "Implementation Guide", "notes": "Actionable steps and best practices"},
                {"heading": "Conclusion & CTA", "notes": "Summary and clear next steps"},
            ],
            "recommended_faqs": [
                f"What is {target}?",
                f"How does {target} help with SEO?",
                f"What are the best practices for {target}?",
            ],
            "status": "draft",
        }
        briefs.append(brief)

    return briefs


# =========================================================
# Action Generation
# =========================================================

def build_actions(feed_items, pages, chunks):
    actions = []

    for item in feed_items[:6]:
        actions.append({
            "id": str(uuid.uuid4()),
            "priority": "high",
            "action_type": "Create content brief",
            "target": item.get("title", "New RSS topic")[:180],
            "reason": "Fresh RSS signal can become a buyer question, comparison post, or FAQ section.",
            "source_url": item.get("url"),
            "status": "open",
        })

    for page in pages[:6]:
        if page.get("word_count", 0) < 600:
            action_type = "Expand thin page"
            reason = "Crawler found a low word count page that needs stronger topical depth."
            priority = "high"
        elif page.get("seo_score", 0) < 50:
            action_type = "Improve SEO signals"
            reason = f"Page SEO score is {page.get('seo_score', 0)}/100. Missing meta tags, headings, or internal links."
            priority = "high"
        else:
            action_type = "Add internal links"
            reason = "Crawled content is ready for semantic linking and related page recommendations."
            priority = "medium"
        actions.append({
            "id": str(uuid.uuid4()),
            "priority": priority,
            "action_type": action_type,
            "target": page.get("title") or page.get("url"),
            "reason": reason,
            "source_url": page.get("url"),
            "status": "open",
        })

    if chunks:
        actions.append({
            "id": str(uuid.uuid4()),
            "priority": "medium",
            "action_type": "Build semantic cluster",
            "target": "Jina embedding memory",
            "reason": f"Embedded {len(chunks)} chunks with Jina AI — ready to match future RSS items and SEO queries.",
            "status": "open",
        })

    if feed_items:
        actions.append({
            "id": str(uuid.uuid4()),
            "priority": "medium",
            "action_type": "Generate FAQ schema",
            "target": "Answer Engine Optimization",
            "reason": f"Create FAQ structured data from {len(feed_items)} fresh topics for answer engine visibility.",
            "status": "open",
        })

    if pages:
        actions.append({
            "id": str(uuid.uuid4()),
            "priority": "low",
            "action_type": "Track AI citations",
            "target": "Generative Engine Optimization",
            "reason": f"Monitor {len(pages)} pages for AI citation visibility in ChatGPT, Perplexity, and Gemini.",
            "status": "open",
        })

    return actions


# =========================================================
# Persistence
# =========================================================

def persist_pipeline(run_id, feed_items, pages, chunks, actions, search_queries, content_briefs):
    for item in feed_items:
        item["run_id"] = run_id
    for page in pages:
        page["run_id"] = run_id
    for action in actions:
        action["run_id"] = run_id

    if supabase_ready():
        if feed_items:
            upsert_by_url_preserving_id("feed_items", feed_items)
        if pages:
            upsert_by_url_preserving_id("crawled_pages", pages)
        if chunks:
            normalized = []
            for chunk in chunks:
                copy = dict(chunk)
                vector = copy.pop("embedding_json", None)
                copy["embedding_json"] = vector
                if vector:
                    copy["embedding"] = "[" + ",".join(str(v) for v in vector) + "]"
                normalized.append(copy)
            try:
                insert_table("content_chunks", normalized)
            except Exception:
                for item in normalized:
                    item.pop("embedding", None)
                insert_table("content_chunks", normalized)
        if actions:
            insert_table("content_actions", actions)
        if search_queries:
            for q in search_queries:
                try:
                    insert_table("search_queries", q)
                except Exception:
                    pass
        if content_briefs:
            insert_table("content_briefs", content_briefs)
        return

    data = load_local_data()
    data["feed_items"].extend(feed_items)
    data["pages"].extend(pages)
    data["chunks"].extend(chunks)
    data["actions"].extend(actions)
    data.setdefault("search_queries", []).extend(search_queries)
    data.setdefault("content_briefs", []).extend(content_briefs)
    save_local_data(data)


def seed_demo_source():
    save_source({
        "source_type": "rss",
        "name": "Search Engine Land",
        "url": "https://searchengineland.com/feed",
        "tags": ["seo", "news"],
    })


# =========================================================
# HTML Parser
# =========================================================

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.meta_description = ""
        self.h1 = ""
        self.headings = []
        self.links = []
        self.text_parts = []
        self._tag = ""
        self._skip = False

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        self._tag = tag
        self._skip = tag in ("script", "style", "noscript", "svg")
        if tag == "meta" and attrs_dict.get("name", "").lower() == "description":
            self.meta_description = attrs_dict.get("content", "")
        if tag == "a" and attrs_dict.get("href"):
            self.links.append(attrs_dict["href"])

    def handle_endtag(self, tag):
        if tag == self._tag:
            self._tag = ""
            self._skip = False

    def handle_data(self, data):
        if self._skip:
            return
        text = clean_text(data)
        if not text:
            return
        if self._tag == "title" and not self.title:
            self.title = text
        elif self._tag == "h1" and not self.h1:
            self.h1 = text
            self.headings.append(text)
        elif self._tag in ("h2", "h3"):
            self.headings.append(text)
        else:
            self.text_parts.append(text)


# =========================================================
# Utilities
# =========================================================

def fetch_text_with_error(url):
    """Fetch URL content. Returns (text, error_message). error_message is None on success."""
    try:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "GrowthIntelligenceBot/2.0 (+https://growth.os)"},
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            content_type = response.headers.get("Content-Type", "")
            charset = "utf-8"
            match = re.search(r"charset=([^;]+)", content_type)
            if match:
                charset = match.group(1).strip()
            return response.read(1_500_000).decode(charset, errors="ignore"), None
    except urllib.error.HTTPError as e:
        return "", f"HTTP {e.code} {e.reason}"
    except urllib.error.URLError as e:
        return "", f"URL error: {e.reason}"
    except Exception as e:
        return "", str(e)


def fetch_text(url):
    """Legacy wrapper — returns text or empty string."""
    text, _ = fetch_text_with_error(url)
    return text


def child_text(node, name):
    child = node.find(name)
    return child.text if child is not None and child.text else ""


def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", str(value or ""))
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def sanitize_filename(name):
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name)
    return name.strip("-") or f"asset-{int(time.time())}"


# =========================================================
# Supabase Client
# =========================================================

def supabase_ready():
    return bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_ROLE_KEY"))


def supabase_url(table, query=""):
    base = os.environ["SUPABASE_URL"].rstrip("/")
    url = f"{base}/rest/v1/{table}"
    return f"{url}?{query}" if query else url


def supabase_headers(extra=None):
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    if extra:
        headers.update(extra)
    return headers


def insert_table(table, payload):
    return http_json(
        supabase_url(table),
        method="POST",
        payload=payload,
        headers=supabase_headers({"Prefer": "return=representation"}),
    )


def upsert_table(table, payload, on_conflict):
    query = urllib.parse.urlencode({"on_conflict": on_conflict})
    return http_json(
        supabase_url(table, query),
        method="POST",
        payload=payload,
        headers=supabase_headers({"Prefer": "resolution=merge-duplicates,return=representation"}),
    )


def upsert_by_url_preserving_id(table, records):
    normalized = []
    for record in records:
        copy = dict(record)
        existing = select_by_url(table, copy.get("url"), "id")
        if existing:
            copy["id"] = existing[0]["id"]
        normalized.append(copy)
    return upsert_table(table, normalized, "url")


def select_by_url(table, url, columns="*"):
    if not url:
        return []
    params = {"select": columns, "url": f"eq.{url}", "limit": "1"}
    return http_json(supabase_url(table, urllib.parse.urlencode(params)), headers=supabase_headers())


def select_table(table, columns="*", order=None, limit=20):
    params = {"select": columns, "limit": str(limit)}
    if order:
        params["order"] = order
    return http_json(supabase_url(table, urllib.parse.urlencode(params)), headers=supabase_headers())


def select_table_with_filter(table, columns, extra_filter, order=None, limit=20):
    params = {"select": columns, "limit": str(limit)}
    if order:
        params["order"] = order
    query = urllib.parse.urlencode(params) + "&" + extra_filter
    return http_json(supabase_url(table, query), headers=supabase_headers())


def count_table(table, extra_filter=None):
    params = {"select": "id", "limit": "1"}
    query = urllib.parse.urlencode(params)
    if extra_filter:
        query += "&" + extra_filter
    url = supabase_url(table, query)
    request = urllib.request.Request(url, headers=supabase_headers({"Prefer": "count=exact"}))
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            content_range = response.headers.get("Content-Range", "0-0/0")
            return int(content_range.split("/")[-1])
    except Exception:
        return 0


def delete_by_id(table, record_id):
    params = urllib.parse.urlencode({"id": f"eq.{record_id}"})
    url = supabase_url(table, params)
    request = urllib.request.Request(url, method="DELETE", headers=supabase_headers())
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.read()
    except Exception:
        pass


def patch_by_id(table, record_id, data):
    params = urllib.parse.urlencode({"id": f"eq.{record_id}"})
    url = supabase_url(table, params)
    return http_json(
        url,
        method="PATCH",
        payload=data,
        headers=supabase_headers({"Prefer": "return=representation"}),
    )


def http_json(url, method="GET", payload=None, headers=None):
    data = None
    if payload is not None:
        data = json.dumps(payload, default=str).encode("utf-8")
    request = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            text = response.read().decode("utf-8")
            return json.loads(text or "{}")
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"HTTP {error.code}: {detail[:300]}")


def load_current_records():
    if supabase_ready():
        return {
            "sources": select_table("sources", "id,source_type,name,url,tags,is_active", limit=100),
            "feed_items": [],
            "pages": [],
            "chunks": [],
            "actions": [],
            "assets": [],
        }
    return load_local_data()


def load_local_data():
    if LOCAL_DATA_PATH.exists():
        try:
            data = json.loads(LOCAL_DATA_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    else:
        data = {}

    defaults = {
        "sources": [], "feed_items": [], "pages": [], "chunks": [],
        "actions": [], "assets": [], "search_queries": [], "keyword_clusters": [],
        "content_briefs": [], "pipeline_runs": [], "seo_snapshots": [],
        "seo_metrics": [], "settings": {},
    }
    for key, value in defaults.items():
        data.setdefault(key, value)
    return data


def save_local_data(data):
    LOCAL_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOCAL_DATA_PATH.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
