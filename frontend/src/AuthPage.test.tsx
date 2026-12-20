import { MantineProvider } from '@mantine/core';
import type { SupabaseClient } from '@supabase/supabase-js';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { StrictMode } from 'react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { AuthPage } from './AuthPage';

function renderAuth(path: string, auth: object, destination?: string) {
  const client = { auth } as SupabaseClient;
  return render(<StrictMode><MantineProvider>
    <MemoryRouter initialEntries={[{ pathname: path.split('?')[0],
      search: path.includes('?') ? `?${path.split('?')[1]}` : '', state: { destination } }]}>
      <Routes>
        <Route path="/auth/*" element={<AuthPage client={client} session={null} loading={false} />} />
        <Route path="/runs" element={<h1>Private scan history</h1>} />
        <Route path="/account" element={<h1>Account page</h1>} />
      </Routes>
    </MemoryRouter>
  </MantineProvider></StrictMode>);
}

describe('Supabase account pages', () => {
  it('signs in and returns to the requested history page', async () => {
    const signInWithPassword = vi.fn().mockResolvedValue({ data: { session: {} }, error: null });
    renderAuth('/auth/login', { signInWithPassword }, '/runs');
    fireEvent.change(screen.getByLabelText(/^Email address/), { target: { value: 'person@example.test' } });
    fireEvent.change(screen.getByLabelText(/^Password/), { target: { value: 'example-password' } });
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByRole('heading', { name: 'Private scan history' })).toBeInTheDocument();
    expect(signInWithPassword).toHaveBeenCalledWith({ email: 'person@example.test', password: 'example-password' });
  });

  it('waits for a verified password recovery event and exchanges the code once', async () => {
    const listeners = new Set<(event: string) => void>();
    const onAuthStateChange = vi.fn((listener: (event: string) => void) => {
      listeners.add(listener);
      return { data: { subscription: { unsubscribe: () => listeners.delete(listener) } } };
    });
    const exchangeCodeForSession = vi.fn(async () => {
      await Promise.resolve();
      listeners.forEach(listener => listener('PASSWORD_RECOVERY'));
      return { data: { session: {} }, error: null };
    });
    const updateUser = vi.fn().mockResolvedValue({ error: null });
    renderAuth('/auth/reset?code=fixture', { onAuthStateChange, exchangeCodeForSession, updateUser });
    fireEvent.change(await screen.findByLabelText(/^New password/), { target: { value: 'new-example-password' } });
    fireEvent.change(screen.getByLabelText(/^Confirm password/), { target: { value: 'new-example-password' } });
    fireEvent.click(screen.getByRole('button', { name: 'Update password' }));
    await waitFor(() => expect(updateUser).toHaveBeenCalledWith({ password: 'new-example-password' }));
    expect(await screen.findByRole('heading', { name: 'Account page' })).toBeInTheDocument();
    expect(exchangeCodeForSession).toHaveBeenCalledTimes(1);
  });
});
