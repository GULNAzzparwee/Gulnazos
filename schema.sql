-- =========================================================
-- Growth Intelligence OS - Supabase Schema V2
-- Paste this full file into Supabase SQL Editor and run it.
--
-- Product scope:
-- 1. RSS feeds to query ideas (Gemini 2.5 Flash)
-- 2. URL and sitemap crawling
-- 3. Jina AI embeddings for semantic memory (pgvector)
-- 4. Supabase Storage asset records
-- 5. SEO performance tracking
-- 6. Content reach recommendations and briefs (Gemini 2.5 Flash)
-- 7. Pipeline run tracking with logs
-- 8. Keyword clusters and content briefs
-- 9. Search queries with intent classification
--
-- Required env vars: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY,
--                    JINA_API_KEY, GEMINI_API_KEY
-- No app auth/login system is implemented in this V2 schema.
-- =========================================================

begin;

-- Supabase usually has pgcrypto available. pgvector must be enabled
-- before vector columns and similarity search can be used.
create extension if not exists pgcrypto;
create extension if not exists vector;

-- =========================================================
-- 0. Shared Utilities
-- =========================================================

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create table if not exists public.schema_versions (
  id uuid primary key default gen_random_uuid(),
  version text not null unique,
  description text,
  applied_at timestamptz not null default now()
);

-- =========================================================
-- 1. Workspace Settings
-- =========================================================

create table if not exists public.settings (
  id uuid primary key default gen_random_uuid(),
  settings_key text not null default 'main',
  workspace_name text not null default 'Growth Intelligence OS',
  business_name text not null default 'Growth Intelligence OS',
  business_url text,
  business_goal text not null default 'Use RSS, crawled content, semantic search, and SEO metrics to grow organic content reach.',
  target_keywords text[] not null default array['AI SEO', 'content intelligence', 'generative engine optimization'],
  target_markets text[] not null default array['United States', 'India', 'Global'],
  brand_entities text[] not null default array[]::text[],
  competitor_domains text[] not null default array[]::text[],
  language_code text not null default 'en',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create unique index if not exists idx_settings_key on public.settings(settings_key);

drop trigger if exists trg_settings_updated_at on public.settings;
create trigger trg_settings_updated_at
before update on public.settings
for each row execute function public.set_updated_at();

-- =========================================================
-- 2. Sources: RSS, URL, Sitemap
-- =========================================================

create table if not exists public.sources (
  id uuid primary key default gen_random_uuid(),
  source_type text not null check (source_type in ('rss', 'url', 'sitemap')),
  name text not null,
  url text not null unique,
  tags text[] not null default array[]::text[],
  crawl_depth integer not null default 1 check (crawl_depth between 0 and 5),
  crawl_frequency text not null default 'manual' check (crawl_frequency in ('manual', 'daily', 'weekly', 'monthly')),
  is_active boolean not null default true,
  last_checked_at timestamptz,
  last_success_at timestamptz,
  last_error text,
  items_found integer not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_sources_type on public.sources(source_type);
create index if not exists idx_sources_active on public.sources(is_active);
create index if not exists idx_sources_tags on public.sources using gin(tags);

drop trigger if exists trg_sources_updated_at on public.sources;
create trigger trg_sources_updated_at
before update on public.sources
for each row execute function public.set_updated_at();

-- =========================================================
-- 3. Pipeline Runs and Logs
-- =========================================================

create table if not exists public.pipeline_runs (
  id uuid primary key default gen_random_uuid(),
  status text not null default 'running' check (status in ('queued', 'running', 'completed', 'failed', 'cancelled')),
  trigger_type text not null default 'manual' check (trigger_type in ('manual', 'scheduled', 'webhook')),
  sources_processed integer not null default 0,
  feed_items_collected integer not null default 0,
  pages_crawled integer not null default 0,
  chunks_created integer not null default 0,
  actions_generated integer not null default 0,
  queries_generated integer not null default 0,
  error_message text,
  summary jsonb not null default '{}'::jsonb,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  duration_ms integer,
  created_at timestamptz not null default now()
);

create index if not exists idx_pipeline_runs_status on public.pipeline_runs(status);
create index if not exists idx_pipeline_runs_started_at on public.pipeline_runs(started_at desc);

create table if not exists public.pipeline_logs (
  id uuid primary key default gen_random_uuid(),
  run_id uuid references public.pipeline_runs(id) on delete cascade,
  level text not null default 'info' check (level in ('debug', 'info', 'warning', 'error', 'success')),
  message text not null,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_pipeline_logs_run on public.pipeline_logs(run_id);
create index if not exists idx_pipeline_logs_created_at on public.pipeline_logs(created_at desc);

-- =========================================================
-- 4. RSS Feed Items and Generated Queries
-- =========================================================

create table if not exists public.feed_items (
  id uuid primary key default gen_random_uuid(),
  source_id uuid references public.sources(id) on delete set null,
  run_id uuid references public.pipeline_runs(id) on delete set null,
  title text not null,
  url text not null unique,
  author text,
  summary text,
  raw_content text,
  query_ideas text[] not null default array[]::text[],
  entities text[] not null default array[]::text[],
  published_at timestamptz,
  collected_at timestamptz not null default now()
);

create index if not exists idx_feed_items_source on public.feed_items(source_id);
create index if not exists idx_feed_items_run on public.feed_items(run_id);
create index if not exists idx_feed_items_collected_at on public.feed_items(collected_at desc);
create index if not exists idx_feed_items_entities on public.feed_items using gin(entities);

create table if not exists public.search_queries (
  id uuid primary key default gen_random_uuid(),
  feed_item_id uuid references public.feed_items(id) on delete cascade,
  query_text text not null,
  query_type text not null default 'content_idea' check (query_type in ('buyer_question', 'comparison', 'how_to', 'definition', 'content_idea', 'faq', 'competitor_gap')),
  intent text not null default 'informational' check (intent in ('informational', 'commercial', 'transactional', 'navigational')),
  priority text not null default 'medium' check (priority in ('low', 'medium', 'high', 'critical')),
  status text not null default 'new' check (status in ('new', 'approved', 'used', 'ignored')),
  created_at timestamptz not null default now(),
  unique(feed_item_id, query_text)
);

create index if not exists idx_search_queries_priority on public.search_queries(priority);
create index if not exists idx_search_queries_status on public.search_queries(status);
create index if not exists idx_search_queries_type on public.search_queries(query_type);

-- =========================================================
-- 5. Crawled Pages and Page Signals
-- =========================================================

create table if not exists public.crawled_pages (
  id uuid primary key default gen_random_uuid(),
  source_id uuid references public.sources(id) on delete set null,
  run_id uuid references public.pipeline_runs(id) on delete set null,
  url text not null unique,
  canonical_url text,
  domain text,
  title text,
  meta_description text,
  h1 text,
  headings text[] not null default array[]::text[],
  body_text text,
  body_hash text,
  internal_links text[] not null default array[]::text[],
  external_links text[] not null default array[]::text[],
  image_urls text[] not null default array[]::text[],
  schema_json jsonb not null default '[]'::jsonb,
  status_code integer,
  word_count integer not null default 0,
  content_score integer not null default 0 check (content_score between 0 and 100),
  seo_score integer not null default 0 check (seo_score between 0 and 100),
  crawled_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_crawled_pages_source on public.crawled_pages(source_id);
create index if not exists idx_crawled_pages_run on public.crawled_pages(run_id);
create index if not exists idx_crawled_pages_domain on public.crawled_pages(domain);
create index if not exists idx_crawled_pages_crawled_at on public.crawled_pages(crawled_at desc);
create index if not exists idx_crawled_pages_body_hash on public.crawled_pages(body_hash);

drop trigger if exists trg_crawled_pages_updated_at on public.crawled_pages;
create trigger trg_crawled_pages_updated_at
before update on public.crawled_pages
for each row execute function public.set_updated_at();

-- =========================================================
-- 6. Jina Embeddings and Semantic Memory
-- =========================================================

create table if not exists public.content_chunks (
  id uuid primary key default gen_random_uuid(),
  page_id uuid references public.crawled_pages(id) on delete cascade,
  feed_item_id uuid references public.feed_items(id) on delete cascade,
  chunk_index integer not null default 0,
  content text not null,
  content_hash text,
  token_estimate integer not null default 0,
  embedding vector(1024),
  embedding_json jsonb,
  embedding_model text not null default 'jina-embeddings-v3',
  embedding_provider text not null default 'jina',
  created_at timestamptz not null default now(),
  constraint content_chunks_parent_check check (page_id is not null or feed_item_id is not null)
);

create index if not exists idx_content_chunks_page on public.content_chunks(page_id);
create index if not exists idx_content_chunks_feed_item on public.content_chunks(feed_item_id);
create index if not exists idx_content_chunks_hash on public.content_chunks(content_hash);
create index if not exists idx_content_chunks_embedding
on public.content_chunks using ivfflat (embedding vector_cosine_ops) with (lists = 100);

create or replace function public.match_content_chunks(
  query_embedding vector(1024),
  match_count integer default 10,
  minimum_similarity float default 0.0
)
returns table (
  id uuid,
  page_id uuid,
  feed_item_id uuid,
  content text,
  similarity float
)
language sql stable
as $$
  select
    content_chunks.id,
    content_chunks.page_id,
    content_chunks.feed_item_id,
    content_chunks.content,
    1 - (content_chunks.embedding <=> query_embedding) as similarity
  from public.content_chunks
  where content_chunks.embedding is not null
    and 1 - (content_chunks.embedding <=> query_embedding) >= minimum_similarity
  order by content_chunks.embedding <=> query_embedding
  limit match_count;
$$;

create table if not exists public.semantic_matches (
  id uuid primary key default gen_random_uuid(),
  query_id uuid references public.search_queries(id) on delete cascade,
  chunk_id uuid references public.content_chunks(id) on delete cascade,
  similarity numeric(8,6) not null default 0,
  match_reason text,
  created_at timestamptz not null default now(),
  unique(query_id, chunk_id)
);

create index if not exists idx_semantic_matches_query on public.semantic_matches(query_id);
create index if not exists idx_semantic_matches_similarity on public.semantic_matches(similarity desc);

-- =========================================================
-- 7. Keyword Clusters and Content Briefs
-- =========================================================

create table if not exists public.keyword_clusters (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  primary_keyword text not null,
  secondary_keywords text[] not null default array[]::text[],
  intent text not null default 'informational',
  difficulty text not null default 'unknown' check (difficulty in ('unknown', 'low', 'medium', 'high')),
  priority text not null default 'medium' check (priority in ('low', 'medium', 'high', 'critical')),
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(primary_keyword)
);

create index if not exists idx_keyword_clusters_priority on public.keyword_clusters(priority);

drop trigger if exists trg_keyword_clusters_updated_at on public.keyword_clusters;
create trigger trg_keyword_clusters_updated_at
before update on public.keyword_clusters
for each row execute function public.set_updated_at();

create table if not exists public.content_briefs (
  id uuid primary key default gen_random_uuid(),
  cluster_id uuid references public.keyword_clusters(id) on delete set null,
  query_id uuid references public.search_queries(id) on delete set null,
  title text not null,
  target_keyword text,
  outline jsonb not null default '[]'::jsonb,
  recommended_faqs jsonb not null default '[]'::jsonb,
  internal_link_targets text[] not null default array[]::text[],
  status text not null default 'draft' check (status in ('draft', 'approved', 'published', 'archived')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_content_briefs_status on public.content_briefs(status);

drop trigger if exists trg_content_briefs_updated_at on public.content_briefs;
create trigger trg_content_briefs_updated_at
before update on public.content_briefs
for each row execute function public.set_updated_at();

-- =========================================================
-- 8. Content Actions / Recommendations
-- =========================================================

create table if not exists public.content_actions (
  id uuid primary key default gen_random_uuid(),
  run_id uuid references public.pipeline_runs(id) on delete set null,
  priority text not null default 'medium' check (priority in ('low', 'medium', 'high', 'critical')),
  action_type text not null,
  target text not null,
  reason text not null,
  source_url text,
  related_query_id uuid references public.search_queries(id) on delete set null,
  related_page_id uuid references public.crawled_pages(id) on delete set null,
  status text not null default 'open' check (status in ('open', 'in_progress', 'done', 'ignored')),
  owner_notes text,
  due_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_content_actions_status on public.content_actions(status);
create index if not exists idx_content_actions_priority on public.content_actions(priority);
create index if not exists idx_content_actions_created_at on public.content_actions(created_at desc);

drop trigger if exists trg_content_actions_updated_at on public.content_actions;
create trigger trg_content_actions_updated_at
before update on public.content_actions
for each row execute function public.set_updated_at();

-- =========================================================
-- 9. SEO Performance Tracking
-- =========================================================

create table if not exists public.seo_metrics (
  id uuid primary key default gen_random_uuid(),
  page_url text not null,
  query text,
  country text,
  device text,
  clicks integer not null default 0,
  impressions integer not null default 0,
  ctr numeric(10,6) not null default 0,
  average_position numeric(10,4) not null default 0,
  source text not null default 'google_search_console',
  measured_on date not null default current_date,
  created_at timestamptz not null default now(),
  unique(page_url, query, country, device, measured_on, source)
);

create index if not exists idx_seo_metrics_page on public.seo_metrics(page_url);
create index if not exists idx_seo_metrics_query on public.seo_metrics(query);
create index if not exists idx_seo_metrics_date on public.seo_metrics(measured_on desc);

create table if not exists public.seo_snapshots (
  id uuid primary key default gen_random_uuid(),
  snapshot_date date not null default current_date unique,
  total_clicks integer not null default 0,
  total_impressions integer not null default 0,
  average_ctr numeric(10,6) not null default 0,
  average_position numeric(10,4) not null default 0,
  pages_tracked integer not null default 0,
  queries_tracked integer not null default 0,
  created_at timestamptz not null default now()
);

-- =========================================================
-- 10. Asset Storage (Supabase Storage)
-- =========================================================

create table if not exists public.assets (
  id uuid primary key default gen_random_uuid(),
  provider text not null default 'supabase',
  file_id text,
  file_name text not null,
  url text,
  thumbnail_url text,
  mime_type text,
  size_bytes integer not null default 0,
  width integer,
  height integer,
  purpose text,
  tags text[] not null default array[]::text[],
  related_page_id uuid references public.crawled_pages(id) on delete set null,
  related_brief_id uuid references public.content_briefs(id) on delete set null,
  raw_response jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_assets_provider on public.assets(provider);
create index if not exists idx_assets_created_at on public.assets(created_at desc);
create index if not exists idx_assets_tags on public.assets using gin(tags);

-- =========================================================
-- 11. Dashboard Views
-- =========================================================

-- Basic counts for KPI ribbon
create or replace view public.dashboard_counts as
select
  (select count(*) from public.sources) as sources,
  (select count(*) from public.sources where is_active = true) as active_sources,
  (select count(*) from public.feed_items) as feed_items,
  (select count(*) from public.crawled_pages) as crawled_pages,
  (select count(*) from public.content_chunks) as content_chunks,
  (select count(*) from public.search_queries) as search_queries,
  (select count(*) from public.content_actions where status = 'open') as open_actions,
  (select count(*) from public.content_actions) as total_actions,
  (select count(*) from public.keyword_clusters) as keyword_clusters,
  (select count(*) from public.content_briefs) as content_briefs,
  (select count(*) from public.assets) as assets,
  (select count(*) from public.seo_metrics) as seo_metric_rows,
  (select count(*) from public.pipeline_runs) as pipeline_runs;

-- Full dashboard with aggregated stats
create or replace view public.dashboard_full as
select
  (select row_to_json(t) from (select * from public.dashboard_counts) t) as counts,
  (select coalesce(avg(seo_score), 0) from public.crawled_pages where seo_score > 0) as avg_seo_score,
  (select coalesce(avg(content_score), 0) from public.crawled_pages where content_score > 0) as avg_content_score,
  (select coalesce(sum(clicks), 0) from public.seo_metrics where measured_on >= current_date - interval '30 days') as clicks_30d,
  (select coalesce(sum(impressions), 0) from public.seo_metrics where measured_on >= current_date - interval '30 days') as impressions_30d,
  (select count(*) from public.pipeline_runs where status = 'completed' and started_at >= current_date - interval '7 days') as runs_last_7d;

-- Latest content actions
create or replace view public.latest_content_actions as
select
  id,
  priority,
  action_type,
  target,
  reason,
  source_url,
  status,
  created_at
from public.content_actions
order by created_at desc
limit 50;

-- Feed items joined with their generated search queries
create or replace view public.feed_items_with_queries as
select
  fi.id,
  fi.source_id,
  fi.title,
  fi.url,
  fi.summary,
  fi.query_ideas,
  fi.collected_at,
  s.name as source_name,
  s.source_type,
  coalesce(
    (select json_agg(json_build_object(
      'id', sq.id,
      'query_text', sq.query_text,
      'query_type', sq.query_type,
      'intent', sq.intent,
      'priority', sq.priority,
      'status', sq.status
    )) from public.search_queries sq where sq.feed_item_id = fi.id),
    '[]'::json
  ) as queries
from public.feed_items fi
left join public.sources s on fi.source_id = s.id
order by fi.collected_at desc;

-- Pipeline run summary with log counts and duration
create or replace view public.pipeline_run_summary as
select
  pr.id,
  pr.status,
  pr.trigger_type,
  pr.sources_processed,
  pr.feed_items_collected,
  pr.pages_crawled,
  pr.chunks_created,
  pr.actions_generated,
  pr.queries_generated,
  pr.error_message,
  pr.started_at,
  pr.completed_at,
  pr.duration_ms,
  coalesce(
    (select count(*) from public.pipeline_logs pl where pl.run_id = pr.id),
    0
  ) as log_count,
  coalesce(
    (select count(*) from public.pipeline_logs pl where pl.run_id = pr.id and pl.level = 'error'),
    0
  ) as error_count
from public.pipeline_runs pr
order by pr.started_at desc;

-- SEO trend grouped by week
create or replace view public.seo_trend as
select
  date_trunc('week', measured_on)::date as week_start,
  sum(clicks) as total_clicks,
  sum(impressions) as total_impressions,
  case when sum(impressions) > 0
    then round((sum(clicks)::numeric / sum(impressions)) * 100, 2)
    else 0
  end as ctr_pct,
  round(avg(average_position), 1) as avg_position,
  count(distinct page_url) as unique_pages,
  count(distinct query) as unique_queries
from public.seo_metrics
group by date_trunc('week', measured_on)
order by week_start desc
limit 52;

-- =========================================================
-- 12. Functions
-- =========================================================

-- Refresh the daily SEO snapshot by aggregating today's seo_metrics
create or replace function public.refresh_seo_snapshot(target_date date default current_date)
returns void
language plpgsql
as $$
declare
  v_clicks integer;
  v_impressions integer;
  v_ctr numeric(10,6);
  v_position numeric(10,4);
  v_pages integer;
  v_queries integer;
begin
  select
    coalesce(sum(clicks), 0),
    coalesce(sum(impressions), 0),
    case when sum(impressions) > 0
      then round((sum(clicks)::numeric / sum(impressions)), 6)
      else 0
    end,
    coalesce(avg(average_position), 0),
    count(distinct page_url),
    count(distinct query)
  into v_clicks, v_impressions, v_ctr, v_position, v_pages, v_queries
  from public.seo_metrics
  where measured_on = target_date;

  insert into public.seo_snapshots (
    snapshot_date, total_clicks, total_impressions,
    average_ctr, average_position, pages_tracked, queries_tracked
  )
  values (target_date, v_clicks, v_impressions, v_ctr, v_position, v_pages, v_queries)
  on conflict (snapshot_date) do update
  set
    total_clicks = excluded.total_clicks,
    total_impressions = excluded.total_impressions,
    average_ctr = excluded.average_ctr,
    average_position = excluded.average_position,
    pages_tracked = excluded.pages_tracked,
    queries_tracked = excluded.queries_tracked;
end;
$$;

-- Auto-refresh snapshot when seo_metrics are inserted
create or replace function public.trg_refresh_seo_snapshot()
returns trigger
language plpgsql
as $$
begin
  perform public.refresh_seo_snapshot(new.measured_on);
  return new;
end;
$$;

drop trigger if exists trg_seo_metrics_snapshot on public.seo_metrics;
create trigger trg_seo_metrics_snapshot
after insert on public.seo_metrics
for each row execute function public.trg_refresh_seo_snapshot();

-- =========================================================
-- 13. Row Level Security (RLS)
-- =========================================================
-- Enable RLS on all tables. Service role key bypasses RLS,
-- so the API can still read/write everything. If you later
-- add user auth, add policies granting access to authenticated users.

alter table public.settings enable row level security;
alter table public.sources enable row level security;
alter table public.pipeline_runs enable row level security;
alter table public.pipeline_logs enable row level security;
alter table public.feed_items enable row level security;
alter table public.search_queries enable row level security;
alter table public.crawled_pages enable row level security;
alter table public.content_chunks enable row level security;
alter table public.semantic_matches enable row level security;
alter table public.keyword_clusters enable row level security;
alter table public.content_briefs enable row level security;
alter table public.content_actions enable row level security;
alter table public.seo_metrics enable row level security;
alter table public.seo_snapshots enable row level security;
alter table public.assets enable row level security;
alter table public.schema_versions enable row level security;

-- Allow service_role full access (this is the default for Supabase service role key)
-- These policies grant full read/write to any authenticated role and service_role.
-- Adjust these if you add a proper user auth system later.

do $$
declare
  tbl text;
begin
  for tbl in
    select unnest(array[
      'settings', 'sources', 'pipeline_runs', 'pipeline_logs',
      'feed_items', 'search_queries', 'crawled_pages', 'content_chunks',
      'semantic_matches', 'keyword_clusters', 'content_briefs',
      'content_actions', 'seo_metrics', 'seo_snapshots', 'assets',
      'schema_versions'
    ])
  loop
    execute format('drop policy if exists %I on public.%I', 'allow_all_' || tbl, tbl);
    execute format(
      'create policy %I on public.%I for all using (true) with check (true)',
      'allow_all_' || tbl, tbl
    );
  end loop;
end;
$$;

-- =========================================================
-- 14. Seed Data
-- =========================================================

insert into public.schema_versions (version, description)
values ('v2', 'Growth Intelligence OS V2 schema — added pipeline tracking, RLS, views, SEO auto-snapshots, search query indexing.')
on conflict (version) do update
set description = excluded.description;

insert into public.settings (
  settings_key,
  workspace_name,
  business_name,
  business_goal,
  target_keywords,
  target_markets,
  brand_entities,
  competitor_domains
)
values (
  'main',
  'Growth Intelligence OS',
  'Growth Intelligence OS',
  'Use RSS, crawling, Jina embeddings, Supabase storage, and SEO metrics to recommend content that grows organic reach.',
  array['AI SEO', 'RSS content intelligence', 'Jina embeddings', 'content reach', 'technical SEO'],
  array['United States', 'India', 'Global'],
  array['Growth Intelligence OS', 'Jina AI', 'Supabase'],
  array['mindstudio.ai', 'crewai.com', 'langchain.com']
)
on conflict (settings_key) do update
set
  workspace_name = excluded.workspace_name,
  business_name = excluded.business_name,
  business_goal = excluded.business_goal,
  target_keywords = excluded.target_keywords,
  target_markets = excluded.target_markets,
  brand_entities = excluded.brand_entities,
  competitor_domains = excluded.competitor_domains,
  updated_at = now();

insert into public.sources (source_type, name, url, tags, crawl_frequency)
values
  ('rss', 'Search Engine Land', 'https://searchengineland.com/feed', array['seo', 'news'], 'manual'),
  ('rss', 'Google AI Blog', 'https://blog.google/technology/ai/rss/', array['ai', 'news'], 'manual'),
  ('url', 'Jina AI Embeddings', 'https://jina.ai/embeddings/', array['embeddings', 'reference'], 'manual'),
  ('url', 'Supabase Docs', 'https://supabase.com/docs', array['database', 'storage', 'reference'], 'manual')
on conflict (url) do update
set
  name = excluded.name,
  tags = excluded.tags,
  updated_at = now();

insert into public.keyword_clusters (name, primary_keyword, secondary_keywords, intent, difficulty, priority, notes)
values
  (
    'AI SEO Intelligence',
    'AI SEO',
    array['generative engine optimization', 'answer engine optimization', 'LLM visibility tracking'],
    'informational',
    'medium',
    'high',
    'Core cluster for search and AI answer visibility.'
  ),
  (
    'RSS Content Intelligence',
    'RSS content intelligence',
    array['RSS to content ideas', 'feed monitoring for SEO', 'news-driven content briefs'],
    'informational',
    'low',
    'high',
    'Early product wedge because feeds are fast and free-friendly.'
  )
on conflict (primary_keyword) do update
set
  secondary_keywords = excluded.secondary_keywords,
  priority = excluded.priority,
  updated_at = now();

commit;
