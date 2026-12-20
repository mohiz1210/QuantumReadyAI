import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Alert, Button, Card, Group, Loader, PasswordInput, Stack, Text, TextInput, Title } from '@mantine/core';
import type { Session, SupabaseClient } from '@supabase/supabase-js';
import { ArrowLeft, ArrowRight, FolderGit2, KeyRound, LockKeyhole, ShieldCheck } from 'lucide-react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import './auth.css';

const labels = {
  '/auth/login': ['Sign in', 'Access saved reports and scan public GitHub repositories.'],
  '/auth/signup': ['Create an account', 'Use your email to set up access to QuantumReady AI.'],
  '/auth/forgot': ['Reset your password', 'Enter your account email to request a recovery link.'],
  '/auth/reset': ['Choose a new password', 'Open the recovery link in the browser where you requested it.'],
  '/auth/confirm': ['Confirm your email', 'Complete your signup and open the workspace.'],
  '/account': ['Workspace account', 'Manage your current session.'],
} as const;

export function AuthPage({ client, session, loading }: {
  client: SupabaseClient | null;
  session: Session | null;
  loading: boolean;
}) {
  const location = useLocation();
  const navigate = useNavigate();
  const route = location.pathname as keyof typeof labels;
  const [title, description] = labels[route];
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [canReset, setCanReset] = useState(false);
  const returningTo = location.state?.destination === '/runs' ? '/runs' : '/';
  const exchange = useRef<ReturnType<SupabaseClient['auth']['exchangeCodeForSession']> | null>(null);
  const recoveryEvent = useRef(false);
  const callback = route === '/auth/confirm' || route === '/auth/reset';

  useEffect(() => {
    if (!callback || !client) return;
    const code = new URLSearchParams(location.search).get('code');
    if (!code) {
      if (!exchange.current) setError('This link is missing or expired. Request a new email and try again.');
      return;
    }
    let active = true;
    setBusy(true);
    const { data: listener } = client.auth.onAuthStateChange((event) => {
      if (event === 'PASSWORD_RECOVERY') recoveryEvent.current = true;
    });
    exchange.current ??= client.auth.exchangeCodeForSession(code);
    void exchange.current.then(({ data, error: authError }) => {
      if (!active) return;
      setBusy(false);
      if (authError || !data.session || (route === '/auth/reset' && !recoveryEvent.current)) {
        setError('This link could not be verified. Request a new email in this browser.');
        return;
      }
      if (route === '/auth/confirm') {
        navigate(recoveryEvent.current ? '/auth/forgot' : '/', { replace: true });
        return;
      }
      setCanReset(true);
      navigate('/auth/reset', { replace: true });
    }).catch(() => {
      if (!active) return;
      setBusy(false);
      setError('The link could not be verified. Try requesting a new email.');
    });
    return () => { active = false; listener.subscription.unsubscribe(); };
  }, [callback, client, location.search, navigate, route]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!client || busy) return;
    setError('');
    setNotice('');
    const address = email.trim();
    if ((route === '/auth/signup' || route === '/auth/reset') && password !== confirmation) {
      setError('The passwords do not match.');
      return;
    }

    setBusy(true);
    try {
      if (route === '/auth/login') {
        const { data, error: authError } = await client.auth.signInWithPassword({ email: address, password });
        if (authError || !data.session) throw authError ?? new Error('Sign-in did not return a session.');
        navigate(returningTo, { replace: true });
      } else if (route === '/auth/signup') {
        const { data, error: authError } = await client.auth.signUp({
          email: address, password, options: { emailRedirectTo: `${window.location.origin}/auth/confirm` },
        });
        if (authError) throw authError;
        if (data.session) navigate(returningTo, { replace: true });
        else setNotice('Check your inbox for a confirmation link. Open it in this browser.');
      } else if (route === '/auth/forgot') {
        const { error: authError } = await client.auth.resetPasswordForEmail(address, {
          redirectTo: `${window.location.origin}/auth/reset`,
        });
        if (authError) throw authError;
        setNotice('If an account matches that email, a recovery link will arrive shortly.');
      } else if (route === '/auth/reset' && canReset) {
        const { error: authError } = await client.auth.updateUser({ password });
        if (authError) throw authError;
        navigate('/account', { replace: true, state: { passwordUpdated: true } });
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'The account request could not be completed.');
    } finally {
      setBusy(false);
      setPassword('');
      setConfirmation('');
    }
  }

  async function signOut() {
    if (!client || busy) return;
    setBusy(true);
    setError('');
    try {
      const { error: authError } = await client.auth.signOut({ scope: 'local' });
      if (authError) throw authError;
      navigate('/', { replace: true });
    } catch {
      setError('Sign-out could not be completed. Try again.');
    } finally {
      setBusy(false);
    }
  }

  const passwordField = route === '/auth/login' || route === '/auth/signup' || route === '/auth/reset';
  const newPassword = route === '/auth/signup' || route === '/auth/reset';
  const showForm = route !== '/auth/confirm' && route !== '/account' && (route !== '/auth/reset' || canReset);
  const destinationState = { destination: returningTo };

  return <main className="auth-layout">
    <aside className="auth-aside" aria-label="About the workspace">
      <Link className="auth-brand" to="/"><ShieldCheck size={28} /> QuantumReady AI</Link>
      <div className="auth-aside-content">
        <div className="auth-emblem"><LockKeyhole size={42} strokeWidth={1.2} /></div>
        <Title order={2}>Cryptography workspace</Title>
        <Text c="dimmed" mt="sm">Inventory cryptography, review migration evidence, and keep reports tied to your account.</Text>
        <Stack gap="md" mt="xl">
          <Group gap="sm"><FolderGit2 size={17} /> Repository inventory</Group>
          <Group gap="sm"><KeyRound size={17} /> Account-scoped scan history</Group>
        </Stack>
      </div>
    </aside>
    <section className="auth-content">
      <Link className="auth-back" to="/"><ArrowLeft size={16} /> Back to workspace</Link>
      <Card className="auth-card">
        <Title order={1}>{title}</Title>
        <Text c="dimmed" size="sm" mt="xs" mb="lg">{description}</Text>
        <Stack gap="sm">
          {error && <Alert role="alert">{error}</Alert>}
          {notice && <Alert role="status">{notice}</Alert>}
          {location.state?.passwordUpdated && route === '/account' && <Alert role="status">Password updated.</Alert>}
          {loading && <Loader size="sm" aria-label="Loading account" />}
          {!loading && !client && <Alert>Account access is unavailable. Check the API and Supabase configuration.</Alert>}
          {route === '/account' && session && <Stack>
            <Text fw={600}>{session.user.email}</Text>
            <Button variant="default" loading={busy} onClick={() => void signOut()}>Sign out</Button>
          </Stack>}
          {route === '/account' && !session && !loading &&
            <Button component={Link} to="/auth/login">Sign in</Button>}
          {callback && busy && <Loader size="sm" aria-label="Verifying email link" />}
          {callback && error && <Button variant="default" component={Link} to={route === '/auth/reset' ? '/auth/forgot' : '/auth/signup'}>
            {route === '/auth/reset' ? 'Request another link' : 'Back to signup'}
          </Button>}
          {showForm && <form onSubmit={submit}>
            <Stack>
              {route !== '/auth/reset' && <TextInput label="Email address" type="email" autoComplete="email" required
                value={email} onChange={event => setEmail(event.currentTarget.value)} />}
              {passwordField && <PasswordInput label={newPassword ? 'New password' : 'Password'}
                autoComplete={newPassword ? 'new-password' : 'current-password'}
                minLength={newPassword ? 8 : undefined} required value={password}
                onChange={event => setPassword(event.currentTarget.value)} />}
              {newPassword && <PasswordInput label="Confirm password" autoComplete="new-password"
                required minLength={8} value={confirmation} onChange={event => setConfirmation(event.currentTarget.value)} />}
              <Button className="auth-primary" type="submit" loading={busy} disabled={!client || loading}
                rightSection={<ArrowRight size={16} />}>
                {route === '/auth/forgot' ? 'Send recovery link' : route === '/auth/reset' ? 'Update password' : title}
              </Button>
            </Stack>
          </form>}
          {route === '/auth/login' && <Group justify="space-between">
            <Link to="/auth/signup" state={destinationState}>Create an account</Link>
            <Link to="/auth/forgot" state={destinationState}>Forgot password?</Link>
          </Group>}
          {(route === '/auth/signup' || route === '/auth/forgot') &&
            <Link to="/auth/login" state={destinationState}>Back to sign in</Link>}
        </Stack>
      </Card>
    </section>
  </main>;
}
