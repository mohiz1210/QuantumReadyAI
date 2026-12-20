import { z } from 'zod';

export const Finding = z.object({ path: z.string(), line: z.number().int().positive(), algorithm: z.string(), symbol: z.string(), evidence_type: z.string() });
export const Report = z.object({ schema_version: z.enum(['1.0','1.1']), files_scanned: z.number().int().nonnegative(), manifests_scanned: z.number().int().nonnegative().optional(), findings: z.array(Finding), issues: z.array(z.object({ path: z.string(), reason: z.string() })), limitations: z.array(z.string()).default([]) });
export type Report = z.infer<typeof Report>;
export const Scan = z.object({ name: z.string(), report: Report });
export type Scan = z.infer<typeof Scan>;
export const Assessment = z.object({ assessment_version: z.string(), scope: z.string(), readiness_score: z.null(), priority_counts: z.record(z.string(), z.number()), findings: z.array(Finding.extend({ assessment: z.string(), priority: z.string(), rationale: z.string(), certainty: z.string() })), guidance: z.array(z.string()) });
export type Assessment = z.infer<typeof Assessment>;
export type Source = { id: string; title: string; url: string; publisher: string; published: string | null; reviewed_at: string; status: string };
export type RetrievedSource = Omit<Source, 'id'> & { source_id: string; citation_id: string; chunk_id: string; section: string; text: string; score: number; text_sha256: string };
export type AskResult = { question: string; corpus_version: string; mode: string; notice: string; paragraphs: { text: string; source_ids: string[] }[]; sources: RetrievedSource[]; model?: string };
export type SavedScan = { id: string; repository_id: string; created_at: string; files_scanned: number; finding_count: number; issue_count: number; report?: Report };
export type PublicConfig = { supabase_url: string; supabase_publishable_key: string; scan_root: string; corpus_version: string; sources_count: number; generation_configured: boolean };

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

export async function request<T>(path: string, schema: z.ZodType<T>, options: RequestInit = {}, accessToken?: string): Promise<T> {
  const response = await fetch(`${API_BASE}/api${path}`, { ...options, headers: {
    ...(options.method === 'POST' ? { 'Content-Type': 'application/json', 'X-QuantumReady-Client': '1' } : {}),
    ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}), ...options.headers,
  } });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(typeof error.detail === 'string' ? error.detail : `Request failed (${response.status}).`);
  }
  const parsed = schema.safeParse(await response.json());
  if (!parsed.success) throw new Error('The server returned an unexpected response.');
  return parsed.data;
}

export const ReportSchema = Report;
export const ScanSchema = Scan;
