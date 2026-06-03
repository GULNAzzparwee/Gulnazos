import json
import os
import urllib.parse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

from api.index import (
    REQUIRED_ENV,
    get_dashboard,
    run_pipeline,
    save_source,
    upload_asset,
    get_sources,
    delete_source,
    get_feed_items,
    get_crawled_pages,
    get_actions,
    update_action,
    get_pipeline_runs,
    get_keyword_clusters,
    save_keyword_cluster,
    get_content_briefs,
    get_seo_metrics,
    get_search_queries,
    get_settings,
    save_settings,
    semantic_search,
)


ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("PORT", "8787"))


def load_env():
    env_path = ROOT / ".env"
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


class LocalHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_OPTIONS(self):
        if self.path.startswith("/api/"):
            return self.send_json({"ok": True})
        return super().do_OPTIONS()

    def do_GET(self):
        if self.path.startswith("/api/"):
            try:
                route = self.route()
                params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                if route == "/api/health":
                    return self.send_json({
                        "ok": True,
                        "missing_env": [key for key in REQUIRED_ENV if not os.environ.get(key)],
                    })
                if route == "/api/dashboard":
                    return self.send_json(get_dashboard())
                if route == "/api/sources":
                    return self.send_json(get_sources())
                if route == "/api/feed-items":
                    return self.send_json(get_feed_items())
                if route == "/api/crawled-pages":
                    return self.send_json(get_crawled_pages())
                if route == "/api/actions":
                    status_filter = params.get("status", [None])[0]
                    return self.send_json(get_actions(status_filter))
                if route == "/api/pipeline-runs":
                    return self.send_json(get_pipeline_runs())
                if route == "/api/keyword-clusters":
                    return self.send_json(get_keyword_clusters())
                if route == "/api/content-briefs":
                    return self.send_json(get_content_briefs())
                if route == "/api/seo-metrics":
                    return self.send_json(get_seo_metrics())
                if route == "/api/search-queries":
                    return self.send_json(get_search_queries())
                if route == "/api/settings":
                    return self.send_json(get_settings())
                if route == "/api/semantic-search":
                    query = params.get("q", [None])[0]
                    if not query:
                        return self.send_json({"error": "Missing q parameter"}, 400)
                    results = semantic_search(query, match_count=10)
                    return self.send_json({"ok": True, "results": results})
                return self.send_json({"error": "Route not found"}, 404)
            except Exception as error:
                return self.send_json({"error": str(error)}, 500)
        if self.path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            try:
                route = self.route()
                if route == "/api/sources":
                    source = save_source(self.read_json())
                    return self.send_json({"ok": True, "source": source})
                if route == "/api/run":
                    return self.send_json(run_pipeline())
                if route == "/api/upload":
                    return self.send_json({"ok": True, "asset": upload_asset(self)})
                if route == "/api/keyword-clusters":
                    cluster = save_keyword_cluster(self.read_json())
                    return self.send_json({"ok": True, "cluster": cluster})
                if route == "/api/settings":
                    settings = save_settings(self.read_json())
                    return self.send_json({"ok": True, "settings": settings})
                return self.send_json({"error": "Route not found"}, 404)
            except Exception as error:
                return self.send_json({"error": str(error)}, 500)
        self.send_error(404, "Not found")

    def do_PATCH(self):
        if self.path.startswith("/api/"):
            try:
                route = self.route()
                if route == "/api/actions":
                    action = update_action(self.read_json())
                    return self.send_json({"ok": True, "action": action})
                return self.send_json({"error": "Route not found"}, 404)
            except Exception as error:
                return self.send_json({"error": str(error)}, 500)
        self.send_error(404, "Not found")

    def do_DELETE(self):
        if self.path.startswith("/api/"):
            try:
                route = self.route()
                params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                if route == "/api/sources":
                    source_id = params.get("id", [None])[0]
                    if not source_id:
                        return self.send_json({"error": "Missing id parameter"}, 400)
                    delete_source(source_id)
                    return self.send_json({"ok": True, "deleted": source_id})
                return self.send_json({"error": "Route not found"}, 404)
            except Exception as error:
                return self.send_json({"error": str(error)}, 500)
        self.send_error(404, "Not found")

    def route(self):
        return self.path.split("?", 1)[0].rstrip("/") or "/"

    def read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if not length:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

    def send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    load_env()
    server = ThreadingHTTPServer(("localhost", PORT), LocalHandler)
    print(f"Growth Intelligence OS running at http://localhost:{PORT}")
    print("Press Ctrl+C to stop.")
    server.serve_forever()
