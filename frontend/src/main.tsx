import React from 'react';
import ReactDOM from 'react-dom/client';
import { MantineProvider, createTheme } from '@mantine/core';
import { Notifications } from '@mantine/notifications';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter } from 'react-router-dom';
import '@mantine/core/styles.css';
import '@mantine/notifications/styles.css';
import './styles.css';
import { App } from './ui';

const theme = createTheme({ primaryColor: 'gray', defaultRadius: 'md', fontFamily: 'Inter, ui-sans-serif, system-ui, sans-serif', headings: { fontFamily: 'Inter, ui-sans-serif, system-ui, sans-serif', fontWeight: '650' }, colors: { gray: ['#f5f5f5','#d8d8d8','#bdbdbd','#a2a2a2','#888888','#707070','#585858','#414141','#2a2a2a','#171717'] } });
const queries = new QueryClient({ defaultOptions: { queries: { staleTime: 30_000, retry: 1, refetchOnWindowFocus: false } } });
ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><MantineProvider theme={theme} defaultColorScheme="dark"><Notifications position="top-right" /><QueryClientProvider client={queries}><BrowserRouter><App /></BrowserRouter></QueryClientProvider></MantineProvider></React.StrictMode>);
