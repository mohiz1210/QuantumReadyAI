create table public.qr_knowledge_sources (
    id text primary key check (id ~ '^[a-z0-9][a-z0-9_-]{0,79}$'),
    title text not null check (length(trim(title)) between 1 and 500),
    url text not null check (url ~ '^https://'),
    publisher text not null,
    published date,
    reviewed_at date not null,
    status text not null,
    corpus_version text not null,
    content_sha256 text not null check (content_sha256 ~ '^[a-f0-9]{64}$'),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table public.qr_knowledge_passages (
    id text primary key check (id ~ '^[a-z0-9][a-z0-9_-]{0,79}$'),
    source_id text not null references public.qr_knowledge_sources(id) on delete cascade,
    section text not null,
    tags text[] not null default '{}',
    content text not null check (length(trim(content)) between 1 and 20000),
    content_sha256 text not null check (content_sha256 ~ '^[a-f0-9]{64}$'),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index qr_knowledge_passages_source on public.qr_knowledge_passages(source_id);
-- Runtime search uses a computed tsvector across the passage and its source title.
-- Avoid indexing a text-search expression here because language configurations
-- and concatenation over mutable source metadata are not immutable expressions.

alter table public.qr_knowledge_sources enable row level security;
alter table public.qr_knowledge_passages enable row level security;
revoke all on public.qr_knowledge_sources, public.qr_knowledge_passages from anon, authenticated;
grant select on public.qr_knowledge_sources, public.qr_knowledge_passages to anon, authenticated;
grant insert, update, delete on public.qr_knowledge_sources, public.qr_knowledge_passages to authenticated;

create policy qr_knowledge_sources_public_read on public.qr_knowledge_sources
    for select to anon, authenticated using (true);
create policy qr_knowledge_passages_public_read on public.qr_knowledge_passages
    for select to anon, authenticated using (true);
-- Published knowledge is readable to all. Only authenticated project users can maintain it.
create policy qr_knowledge_sources_owner_insert on public.qr_knowledge_sources
    for insert to authenticated with check ((select auth.uid()) is not null);
create policy qr_knowledge_sources_owner_update on public.qr_knowledge_sources
    for update to authenticated using ((select auth.uid()) is not null)
    with check ((select auth.uid()) is not null);
create policy qr_knowledge_sources_owner_delete on public.qr_knowledge_sources
    for delete to authenticated using ((select auth.uid()) is not null);
create policy qr_knowledge_passages_owner_insert on public.qr_knowledge_passages
    for insert to authenticated with check ((select auth.uid()) is not null);
create policy qr_knowledge_passages_owner_update on public.qr_knowledge_passages
    for update to authenticated using ((select auth.uid()) is not null)
    with check ((select auth.uid()) is not null);
create policy qr_knowledge_passages_owner_delete on public.qr_knowledge_passages
    for delete to authenticated using ((select auth.uid()) is not null);

create function public.qr_knowledge_search(search_query text, result_limit integer default 8)
returns table (
    source_id text, source_title text, source_url text, publisher text, published date,
    reviewed_at date, source_status text, corpus_version text, passage_id text,
    section text, tags text[], content text, content_sha256 text, rank real
)
language sql stable security invoker set search_path = ''
as $$
    select s.id, s.title, s.url, s.publisher, s.published, s.reviewed_at, s.status,
           s.corpus_version, p.id, p.section, p.tags, p.content, p.content_sha256,
           ts_rank_cd(to_tsvector('english', s.title || ' ' || p.section || ' ' ||
                      p.content || ' ' || array_to_string(p.tags, ' ')),
                      websearch_to_tsquery('english', search_query)) as rank
    from public.qr_knowledge_passages p
    join public.qr_knowledge_sources s on s.id = p.source_id
    where to_tsvector('english', s.title || ' ' || p.section || ' ' ||
          p.content || ' ' || array_to_string(p.tags, ' ')) @@ websearch_to_tsquery('english', search_query)
    order by rank desc, s.id, p.id
    limit least(greatest(result_limit, 1), 10)
$$;
revoke all on function public.qr_knowledge_search(text, integer) from public;
grant execute on function public.qr_knowledge_search(text, integer) to anon, authenticated;
notify pgrst, 'reload schema';
