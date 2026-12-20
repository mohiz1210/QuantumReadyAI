import { useState } from 'react';
import { Alert, Badge, Button, Card, Checkbox, Code, Group, Stack, Text, TextInput, Title } from '@mantine/core';
import { useMutation } from '@tanstack/react-query';
import { z } from 'zod';
import { Assessment, request, type Report } from './api';

const Review = z.object({
  assessment: Assessment,
  tasks: z.array(z.object({
    algorithm: z.string(),
    priority: z.string(),
    rationale: z.string(),
    steps: z.array(z.string()),
    citations: z.array(z.object({ id: z.string(), title: z.string(), url: z.url() })),
    evidence: Assessment.shape.findings,
  })),
  relationships: z.array(z.object({ path: z.string(), algorithms: z.array(z.string()) })),
  graph_evidence: z.array(z.object({
    algorithm: z.string(), evidence: Assessment.shape.findings, match: z.string().optional(),
    sources: z.array(z.object({ id: z.string(), title: z.string(), url: z.url() })),
  })),
  retrieval: z.object({
    retrieval_mode: z.string().optional(), retrieval_notice: z.string().nullish(),
    sources: z.array(z.object({
    chunk_id: z.string(), title: z.string(), url: z.url(), text: z.string(),
  })) }).nullable(),
  stages: z.array(z.object({ name: z.string(), status: z.string() })),
});

export function MigrationReview({ report }: { report: Report }) {
  const [question, setQuestion] = useState('');
  const [semantic, setSemantic] = useState(false);
  const [patchTarget, setPatchTarget] = useState('');
  const patch = useMutation({
    mutationFn: (target: string) => request('/patch-draft', z.object({ patch: z.string(), marker: z.string() }), {
      method: 'POST',
      body: JSON.stringify({ target }),
    }),
  });
  const review = useMutation({
    mutationFn: () => request('/migration-review', Review, {
      method: 'POST',
      body: JSON.stringify({ report, question, semantic }),
    }),
  });
  const result = review.data;
  return <Stack>
    <Card className="panel">
      <Group justify="space-between">
        <Title order={3}>Migration review</Title>
        <Button onClick={() => review.mutate()} loading={review.isPending}>Prepare review</Button>
      </Group>
      <Text c="dimmed" size="sm" mt="xs">Build a standards-based plan from the current scan.</Text>
      <TextInput mt="md" label="Evidence to trace" maxLength={1500} value={question}
        onChange={event => setQuestion(event.currentTarget.value)}
        placeholder="Search for an algorithm, path, or API symbol" />
      <Checkbox mt="sm" checked={semantic} onChange={event => setSemantic(event.currentTarget.checked)}
        label="Use local semantic search" />
    </Card>
    {review.isError && <Alert role="alert">{review.error.message}</Alert>}
    {result && <>
      {result.retrieval && <Card className="panel">
        <Title order={4}>Related evidence</Title>
        <Text size="sm" c="dimmed">
          {result.retrieval.retrieval_mode === 'hybrid' ? 'Semantic and keyword matches' : 'Keyword matches'}
        </Text>
        {result.retrieval.retrieval_notice && <Alert mt="sm">{result.retrieval.retrieval_notice}</Alert>}
        {result.graph_evidence.length === 0 && <Text size="sm">No matching inventory relationships.</Text>}
        {result.graph_evidence.map(match => <details key={match.algorithm}>
          <summary>{match.algorithm} · {match.evidence.length} references{match.match && ` · ${match.match}`}</summary>
          <ul>{match.evidence.map((finding, index) =>
            <li key={index}>{finding.path}:{finding.line} · {finding.symbol}</li>
          )}</ul>
          {match.sources.map(source => <Text key={source.id} size="sm">
            <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
          </Text>)}
        </details>)}
        {result.retrieval.sources.map(source => <Stack key={source.chunk_id} gap="xs" mt="sm">
          <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
          <Text size="sm">{source.text}</Text>
        </Stack>)}
      </Card>}
      <Card className="panel">
        <Title order={4}>Workflow status</Title>
        <Group my="sm">{result.stages.map(stage =>
          <Badge key={stage.name} color="gray">{stage.name} · {stage.status}</Badge>
        )}</Group>
        <Text size="sm" c="dimmed">{result.assessment.scope}</Text>
      </Card>
      {result.tasks.map(task => <Card className="panel" key={task.algorithm}>
        <Group justify="space-between">
          <Title order={4}>{task.algorithm}</Title>
          <Badge color="gray">{task.priority}</Badge>
        </Group>
        <Text size="sm" mt="sm">{task.rationale}</Text>
        <ol>{task.steps.map(step => <li key={step}>{step}</li>)}</ol>
        <Stack gap="xs">
          {task.citations.map(source => <a key={source.id} href={source.url} target="_blank" rel="noreferrer">
            <Text size="sm" td="underline">{source.title}</Text>
          </a>)}
        </Stack>
        <details>
          <summary>{task.evidence.length} evidence records</summary>
          <ul>{task.evidence.map((finding, index) =>
            <li key={index}>{finding.path}:{finding.line} · {finding.symbol}</li>
          )}</ul>
        </details>
      </Card>)}
      <Card className="panel">
        <Title order={4}>File relationships</Title>
        {result.relationships.length ? <ul>{result.relationships.map(file =>
          <li key={file.path}>{file.path} → {file.algorithms.join(', ')}</li>
        )}</ul> : <Text size="sm" mt="xs">No relationships in this scan.</Text>}
      </Card>
    </>}
    <Card className="panel">
      <Title order={4}>Draft an ML-KEM-768 adapter patch</Title>
      <Text size="sm" mt="xs">Create a Python stub containing this single line, then enter its repository-relative path.</Text>
      <Code block mt="sm"># quantumready: generate mlkem768-adapter</Code>
      <Group align="end" mt="md">
        <TextInput label="Python stub path" placeholder="src/mlkem_adapter.py" value={patchTarget}
          maxLength={240} onChange={event => { setPatchTarget(event.currentTarget.value); patch.reset(); }} />
        <Button disabled={!patchTarget.trim()} loading={patch.isPending}
          onClick={() => patch.mutate(patchTarget.trim())}>Draft patch</Button>
        {patch.data && <Button component="a" variant="default" download="migration.patch"
          href={`data:text/plain;charset=utf-8,${encodeURIComponent(patch.data.patch)}`}>Download patch</Button>}
      </Group>
      {patch.isError && <Alert mt="sm" role="alert">{patch.error.message}</Alert>}
      {patch.data && <Code block mt="sm" style={{ maxHeight: 300, overflow: 'auto' }}>{patch.data.patch}</Code>}
    </Card>
  </Stack>;
}
