import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useAuth } from './hooks/useAuth'
import Layout from './components/common/Layout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import FindingsQueue from './pages/FindingsQueue'
import FindingDetail from './pages/FindingDetail'
import UploadInvoices from './pages/UploadInvoices'
import Contracts from './pages/Contracts'
import Disputes from './pages/Disputes'
import AuditLog from './pages/AuditLog'

function ProtectedRoute({ children }: { children: React.ReactNode, requireAdmin?: boolean }) {
  const { user, isAuthenticated, isLoading } = useAuth()

  if (isLoading) {
    return <div className="flex items-center justify-center h-screen">Loading...</div>
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace />
  }

  if (requireAdmin && user.role !== 'admin') {
    return <div className="flex items-center justify-center h-screen">
      <div className="text-center">
        <h1 className="text-2xl font-bold text-gray-900">Access Denied</h1>
        <p className="text-gray-600 mt-2">You do not have permission to view this page.</p>
        <button className="mt-4 bg-primary-600 text-white px-4 py-2 rounded-md hover:bg-primary-700" onClick={() => window.location.href='/dashboard'}>
          Back to Dashboard
        </button>
      </div>
    </div>
  }

  return <>{children}</>
}

function App() {
  const { user, isAuthenticated, isLoading } = useAuth()

  if (isLoading) {
    return <div className="flex items-center justify-center h-screen">Loading...</div>
  }

  return (
    <BrowserRouter>
      {!isAuthenticated || !user ? (
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/invite" element={<Navigate to="/login" replace />} />
          <Route path="/" element={<Navigate to="/login" replace />} />
        </Routes>
      ) : (
        <Layout user={user}>
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/findings" element={<FindingsQueue />} />
            <Route path="/findings/:id" element={<FindingDetail />} />
            <Route path="/invoices/upload" element={<UploadInvoices />} />
            <Route path="/contracts" element={<Contracts />} />
            <Route path="/disputes" element={<Disputes />} />
            <Route path="/audit-log" element={
              <ProtectedRoute requireAdmin>
                <AuditLog />
              </ProtectedRoute>
            } />
          </Routes>
        </Layout>
      )}
    </BrowserRouter>
  )
}

export default App
