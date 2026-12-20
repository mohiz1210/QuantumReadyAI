-- Applied in one transaction by quantumready db-migrate.
-- Prefix objects to avoid colliding with existing application tables.
create table public.qr_repositories (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    name text not null check (length(trim(name)) between 1 and 200),
    created_at timestamptz not null default now(),
    unique (owner_id, name),
    unique (id, owner_id)
);

create table public.qr_scans (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    repository_id uuid not null,
    created_at timestamptz not null default now(),
    files_scanned integer not null check (files_scanned >= 0),
    finding_count integer not null check (finding_count >= 0),
    issue_count integer not null check (issue_count >= 0),
    report jsonb not null check (jsonb_typeof(report) = 'object'),
    foreign key (repository_id, owner_id) references public.qr_repositories(id, owner_id),
    unique (id, owner_id)
);

create table public.qr_findings (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    scan_id uuid not null,
    path text not null,
    line integer not null check (line > 0),
    algorithm text not null,
    symbol text not null,
    evidence_type text not null check (evidence_type in ('import_reference', 'call_reference')),
    foreign key (scan_id, owner_id) references public.qr_scans(id, owner_id) on delete cascade
);

create index qr_scans_owner_created on public.qr_scans(owner_id, created_at desc);
create index qr_scans_repository on public.qr_scans(repository_id);
create index qr_findings_owner_scan on public.qr_findings(owner_id, scan_id);
create index qr_findings_scan on public.qr_findings(scan_id);

alter table public.qr_repositories enable row level security;
alter table public.qr_scans enable row level security;
alter table public.qr_findings enable row level security;

revoke all on public.qr_repositories, public.qr_scans, public.qr_findings from anon, authenticated;
grant select, insert on public.qr_repositories, public.qr_scans, public.qr_findings to authenticated;
-- The repository upsert requires UPDATE, with ownership enforced below.
grant update (name) on public.qr_repositories to authenticated;

create policy qr_repositories_read on public.qr_repositories for select to authenticated
    using ((select auth.uid()) = owner_id);
create policy qr_repositories_insert on public.qr_repositories for insert to authenticated
    with check ((select auth.uid()) = owner_id);
create policy qr_repositories_update on public.qr_repositories for update to authenticated
    using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
create policy qr_scans_read on public.qr_scans for select to authenticated
    using ((select auth.uid()) = owner_id);
create policy qr_scans_insert on public.qr_scans for insert to authenticated
    with check ((select auth.uid()) = owner_id);
create policy qr_findings_read on public.qr_findings for select to authenticated
    using ((select auth.uid()) = owner_id);
create policy qr_findings_insert on public.qr_findings for insert to authenticated
    with check ((select auth.uid()) = owner_id);

create function public.qr_save_scan(repository_name text, scan_report jsonb)
returns uuid
language plpgsql
security invoker
set search_path = ''
as $$
declare
    repository_uuid uuid;
    scan_uuid uuid;
begin
    if auth.uid() is null then
        raise exception 'Authentication required';
    end if;
    if scan_report->>'schema_version' is distinct from '1.0'
       or jsonb_typeof(scan_report->'findings') is distinct from 'array'
       or jsonb_typeof(scan_report->'issues') is distinct from 'array'
       or jsonb_typeof(scan_report->'files_scanned') is distinct from 'number'
       or octet_length(scan_report::text) > 5000000 then
        raise exception 'Invalid or oversized scan report';
    end if;
    insert into public.qr_repositories(name) values (repository_name)
        on conflict (owner_id, name) do update set name = excluded.name
        returning id into repository_uuid;
    insert into public.qr_scans(repository_id, files_scanned, finding_count, issue_count, report)
        values (repository_uuid, (scan_report->>'files_scanned')::integer,
                jsonb_array_length(scan_report->'findings'), jsonb_array_length(scan_report->'issues'),
                scan_report - 'root') returning id into scan_uuid;
    insert into public.qr_findings(scan_id, path, line, algorithm, symbol, evidence_type)
        select scan_uuid, f.path, f.line, f.algorithm, f.symbol, f.evidence_type
        from jsonb_to_recordset(scan_report->'findings')
            as f(path text, line integer, algorithm text, symbol text, evidence_type text);
    return scan_uuid;
end;
$$;

revoke all on function public.qr_save_scan(text, jsonb) from public, anon;
grant execute on function public.qr_save_scan(text, jsonb) to authenticated;
notify pgrst, 'reload schema';
