import '@fontsource-variable/bricolage-grotesque/index.css'
import '@fontsource-variable/figtree/index.css'
import './index.css'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { ApiError } from './api'
import { AuthProvider, RequireAuth } from './auth'
import { Layout } from './components/Layout'
import { AuthCallback } from './pages/AuthCallback'
import { CreatorDashboard } from './pages/CreatorDashboard'
import { Dashboard } from './pages/Dashboard'
import { Home } from './pages/Home'
import { Login } from './pages/Login'
import { NotFound } from './pages/NotFound'
import { SessionDetailPage } from './pages/SessionDetail'
import { SessionForm } from './pages/SessionForm'
import { Welcome } from './pages/Welcome'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      // Retrying a 4xx would only repeat the same answer.
      retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
    },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <Routes>
            <Route element={<Layout />}>
              <Route index element={<Home />} />
              <Route path="sessions/:id" element={<SessionDetailPage />} />
              <Route path="login" element={<Login />} />
              <Route path="auth/callback/:provider" element={<AuthCallback />} />
              <Route path="welcome" element={<RequireAuth><Welcome /></RequireAuth>} />
              <Route path="dashboard" element={<RequireAuth><Dashboard /></RequireAuth>} />
              <Route path="creator" element={<RequireAuth creator><CreatorDashboard /></RequireAuth>} />
              <Route path="creator/sessions/new" element={<RequireAuth creator><SessionForm /></RequireAuth>} />
              <Route path="creator/sessions/:id/edit" element={<RequireAuth creator><SessionForm /></RequireAuth>} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
