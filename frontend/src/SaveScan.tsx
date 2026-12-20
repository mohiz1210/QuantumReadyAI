import { useState } from 'react';
import { Alert, Button, Card, Checkbox, Group, Text, TextInput } from '@mantine/core';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { z } from 'zod';
import { request, type Scan } from './api';

export function SaveScan({ scan, accessToken }: { scan: Scan; accessToken: string }) {
  const [name, setName] = useState(scan.name.slice(0, 200));
  const [consent, setConsent] = useState(false);
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: () => request('/scans', z.object({ id: z.uuid() }), {
      method: 'POST',
      body: JSON.stringify({ name: name.trim(), consent, report: scan.report }),
    }, accessToken),
    onSuccess: () => client.invalidateQueries({ queryKey: ['runs'] }),
  });
  return <Card className="panel">
    <Text fw={600}>Save to scan history</Text>
    {save.isSuccess ? <Text mt="xs">Report saved to your account.</Text> : <>
      <Group align="end" mt="sm">
        <TextInput label="Repository label" value={name} maxLength={200}
          onChange={event => setName(event.currentTarget.value)} />
        <Button loading={save.isPending} disabled={!consent || !name.trim()}
          onClick={() => save.mutate()}>Save report</Button>
      </Group>
      <Checkbox mt="sm" label="Store relative paths, API symbols, and scan metadata in my account"
        checked={consent} onChange={event => setConsent(event.currentTarget.checked)} />
      {save.isError && <Alert mt="sm" role="alert">{save.error.message}</Alert>}
    </>}
  </Card>;
}
