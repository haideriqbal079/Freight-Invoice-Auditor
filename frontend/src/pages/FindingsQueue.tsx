import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../services/api'
import { Finding } from '../types'

interface FindingsQueueProps {
  findings?: Finding[]
}

export default function FindingsQueue({ findings: propFindings }: FindingsQueueProps = {}) {
  const [findings, setFindings] = useState<Finding[]>(propFindings ?? [])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState({ type: '', severity: '', status: '' })
  const [search, setSearch] = useState('')

  useEffect(() => {
    loadFindings()
  }, [filter, search])

  async function loadFindings() {
    if (propFindings) {
      let filtered = propFindings
      if (filter.type) filtered = filtered.filter(f => f.finding_type === filter.type)
      if (filter.severity) filtered = filtered.filter(f => f.severity === filter.severity)
      if (filter.status) filtered = filtered.filter(f => f.status === filter.status)
      if (search) filtered = filtered.filter(f => (f.description || '').toLowerCase().includes(search.toLowerCase()))
      setFindings(filtered)
      setLoading(false)
      return
    }
    setLoading(true)
    const params = new URLSearchParams()
    if (filter.type) params.set('finding_type', filter.type)
    if (filter.severity) params.set('severity', filter.severity)
    if (filter.status) params.set('status', filter.status)
    if (search) params.set('search', search)
    
    try {
      const data = await api.listFindings({ skip: 0, limit: 100, ...filter })
      setFindings(data.items.filter(f => search ? (f.description || '').toLowerCase().includes(search.toLowerCase()) : true))
    } catch (e) {
      console.error('Failed to load findings', e)
    } finally {
      setLoading(false)
    }
  }

  const typeOptions = ['wrong_rate', 'wrong_weight', 'unapproved_surcharge', 'miscalculated_surcharge', 'expired_rate', 'duplicate_billing', 'arithmetic_error', 'shipment_not_found']
  const severityOptions = ['low', 'medium', 'high', 'critical']
  const statusOptions = ['open', 'disputed', 'credited', 'rejected']

  if (loading) {
    return <div className="flex items-center justify-center h-screen">Loading findings...</div>
  }

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Findings Review</h1>
          <p className="text-gray-600 text-sm">Review and manage billing discrepancy findings</p>
        </div>
        <Link to="/invoices/upload" className="bg-primary-600 text-white px-4 py-2 rounded-md font-medium hover:bg-primary-700 transition-colors">
          Upload Invoice
        </Link>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-2">
        <select aria-label="Finding type filter" className="border border-gray-300 rounded px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none" value={filter.type} onChange={(e) => setFilter({...filter, type: e.target.value})}>
          <option value="">All Finding Types</option>
          {typeOptions.map((t) => (
            <option key={t} value={t}>{t.replace(/_/g, ' ')}</option>
          ))}
        </select>
        <select className="border border-gray-300 rounded px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none" value={filter.severity} onChange={(e) => setFilter({...filter, severity: e.target.value})}>
          <option value="">All Severities</option>
          {severityOptions.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <select className="border border-gray-300 rounded px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none" value={filter.status} onChange={(e) => setFilter({...filter, status: e.target.value})}>
          <option value="">All Statuses</option>
          {statusOptions.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <input
          type="text"
          placeholder="Search findings..."
          className="border border-gray-300 rounded px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none w-64"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {/* Findings Table */}
      <div className="bg-white rounded-lg border border-gray-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">ID</th>
                <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Type</th>
                <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Severity</th>
                <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Status</th>
                <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">At Risk</th>
                <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {findings.map((f) => (
                <tr key={f.id} className="hover:bg-gray-50/50 cursor-pointer" onClick={() => window.location.href = `/findings/${f.id}`}>
                  <td className="px-4 py-3 text-sm text-gray-600 truncate max-w-[100px]">
                    {f.invoice_id.slice(0, 8)}...
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-700">{f.finding_type.replace(/_/g, ' ')}</td>
                  <td className="px-4 py-3 text-sm">
                    <span className={`px-2 py-1 rounded text-xs font-semibold ${
                      f.severity === 'high' ? 'bg-red-100 text-red-600' :
                      f.severity === 'critical' ? 'bg-red-200 text-red-700' :
                      f.severity === 'medium' ? 'bg-yellow-100 text-yellow-600' :
                      'bg-green-100 text-green-600'
                    }`}>
                      {f.severity.charAt(0).toUpperCase() + f.severity.slice(1)}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600 capitalize">{f.status}</td>
                  <td className="px-4 py-3 text-sm text-gray-700 font-medium">
                    {f.at_risk_amount !== null ? `${f.currency || ''} ${Number(f.at_risk_amount).toLocaleString()}` : '-'}
                  </td>
                  <td className="px-4 py-3 text-sm">
                    <button className="text-primary-600 hover:text-primary-700 font-medium text-sm">View</button>
                  </td>
                </tr>
              ))}
              {findings.length === 0 && (
                <tr>
                  <td colSpan="6" className="px-4 py-4 text-center text-gray-500">
                    No findings found
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
