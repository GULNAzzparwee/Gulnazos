# Growth Intelligence OS

Dashboard for RSS intelligence, URL crawling, Jina AI embeddings, Supabase Storage, and SEO content actions. Powered by Google Gemini 2.5 Flash.

## Local Setup

1. Open Supabase SQL Editor and run `schema.sql`.
2. Fill `.env` with your Supabase, Jina AI, and Gemini keys.
3. Create a Supabase Storage bucket named `assets` and set it to **public**.
4. Enable the `vector` extension in Supabase (Database → Extensions).
5. Start the local app:

```
python server.py
```

Or double-click `run-local.bat` on Windows.

## Environment Variables

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`
- `JINA_API_KEY`
- `JINA_EMBEDDING_MODEL` (default: `jina-embeddings-v3`)
- `GEMINI_API_KEY` (Google Gemini 2.5 Flash)
- `SUPABASE_STORAGE_BUCKET` (default: `assets`)
- `GOOGLE_SEARCH_CONSOLE_SITE_URL` for later Search Console work
- `GOOGLE_SERVICE_ACCOUNT_JSON` for later Search Console work

## Vercel Deploy

Add all env variables in Vercel → Project Settings → Environment Variables.
