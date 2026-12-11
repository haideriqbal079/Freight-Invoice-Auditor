import { useAuth } from '../../hooks/useAuth'
import { Link } from 'react-router-dom'

interface LayoutProps {
  children: React.ReactNode
  user?: any
}

export default function Layout({ children, user }: LayoutProps) {
  const { logout, user: authUser } = useAuth()
  const currentUser = user || authUser

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 bg-white border-r border-gray-200 flex-shrink-0">
        <div className="p-4 flex items-center gap-2">
          <div className="w-8 h-8 bg-primary-600 rounded-lg flex items-center justify-center">
            <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
            </path>
          </div>
          <span className="text-lg font-bold text-gray-900">Freight Auditor</span>
        </div>
        <nav className="mt-6 space-y-1">
          <navLink
            to="/dashboard"
            className="flex items-center gap-3 px-4 py-2 rounded-md text-gray-600 hover:bg-gray-100 hover:text-primary-600 transition-colors"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3a1 1 0 01-1-1v-6a1 1 0 011-1h2a1 1 0 011 1v6a1 1 0 01-1 1H7a1 1 0 01-1-1V3a1 1 0 011-1h2a1 1 0 011 1v10a1 1 0 01-1 1z" />
            </path>
          </span>
          <span className="text-sm font-medium text-gray-900">Dashboard</span>
        </nav>
        <navLink to="/findings" className="flex items-center gap-3 px-4 py-2 rounded-md text-gray-600 hover:bg-gray-100 hover:text-primary-600 transition-colors">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
          </span>
          <span className="text-sm font-medium text-gray-900">Findings</span>
        </nav>
        <navLink to="/disputes" className="flex items-center gap-3 px-4 py-2 rounded-md text-gray-600 hover:bg-gray-100 hover:text-primary-600 transition-colors">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </span>
          <span className="text-sm font-medium text-gray-900">Disputes</span>
        </nav>
        <navLink to="/invoices/upload" className="flex items-center gap-3 px-4 py-2 rounded-md text-gray-600 hover:bg-gray-100 hover:text-primary-600 transition-colors">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
          </span>
          <span className="text-sm font-medium text-gray-900">Upload</span>
        </nav>
        <navLink to="/contracts" className="flex items-center gap-3 px-4 py-2 rounded-md text-gray-600 hover:bg-gray-100 hover:text-primary-600 transition-colors">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </span>
          <span className="text-sm font-medium text-gray-900">Contracts</span>
        </nav>
        <navLink to="/disputes" className="flex items-center gap-3 px-4 py-2 rounded-md text-gray-600 hover:bg-gray-100 hover:text-primary-600 transition-colors">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
          </span>
          <span className="text-sm font-medium text-gray-900">Disputes</span>
        </nav>
        <navLink to="/audit-log" className="flex items-center gap-3 px-4 py-2 rounded-md text-gray-600 hover:bg-gray-100 hover:text-primary-600 transition-colors">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
          </span>
          <span className="text-sm font-medium text-gray-900">Audit Log</span>
        </nav>
      </aside>

      {/* Main Content */}
      <div className="flex-1 overflow-y-auto bg-gray-50 p-6">
        <header className="flex justify-between items-center mb-6">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Freight Invoice Auditor</h1>
            <p className="text-gray-600 text-sm">Agentic AI Freight Invoice Auditor</p>
          </div>
          <div className="flex items-center gap-3">
            <span className="hidden sm:block text-sm text-gray-600">
              {currentUser?.email}
            </span>
            <button
              onClick={logout}
              className="text-sm text-red-600 hover:text-red-800 font-medium"
            >
              Sign out
            </button>
          </div>
        </header>
        {children}
      </div>
    </div>
  )
}

export default Layout
