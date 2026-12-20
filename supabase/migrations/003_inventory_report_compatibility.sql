alter table public.qr_findings drop constraint qr_findings_evidence_type_check;
alter table public.qr_findings add constraint qr_findings_evidence_type_check
    check (evidence_type in ('import_reference', 'call_reference', 'dependency_reference'));

revoke insert, update, delete on public.qr_knowledge_sources, public.qr_knowledge_passages
    from public, anon, authenticated;

create or replace function public.qr_save_scan(repository_name text, scan_report jsonb)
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
    if coalesce(scan_report->>'schema_version', '') not in ('1.0', '1.1')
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

notify pgrst, 'reload schema';
