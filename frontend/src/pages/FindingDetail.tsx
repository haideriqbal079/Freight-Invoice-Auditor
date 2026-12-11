import { useState, useEffect } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { api } from '../services/api'
import { Finding } from '../types'

export default function FindingDetail() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [finding, setFinding] = useState<Finding | null>(null)
  const [loading, setLoading] = useState(true)
  const [actionLoading, setActionLoading] = useState(false)

  useEffect(() => {
    api.getFinding(id).then(setFinding).finally(() => setLoading(false))
  }, [id])

  async function review(status: 'open' | 'disputed' | 'credited' | 'rejected') {
    setActionLoading(true)
    try {
      const updated = await api.reviewFinding(id, status)
      setFinding(updated)
    } catch (err) {
      alert('Failed to update finding')
    } finally {
      setActionLoading(false)
    }
  }

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>
  if (!finding) return <div className="flex items-center justify-center h-screen">Finding not found</div>

  return (
    <div className="max-w-7xl mx-auto py-6 px-4">
      <div className="flex justify-between items-start">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Finding Details</h1>
          <p className="text-gray-600 text-sm mt-1">Review evidence and take action</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => navigate('/findings')}
            className="text-gray-600 hover:text-primary-600 text-sm flex items-center gap-1"
          >
            <span className="w-4 h-4 flex items-center justify-center rounded-full border border-gray-300">
              <svg className="w-3 h-3 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10 19l-7-7m0 0l7-7m-7 7v18" />
              </svg>
            </span>
            <span className="ml-1">Back</span>
          </button>
          <button
            onClick={() => review('rejected')}
            disabled={actionLoading}
            className="text-sm font-medium text-red-600 hover:text-red-800 flex items-center gap-1 disabled:opacity-50"
          >
            <span className="w-4 h-4 flex items-center justify-center rounded-full border border-red-300 text-red-600">
              <svg className="w-3 h-3 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </span>
            <span className="ml-1">Reject</span>
          </button>
          <button
            onClick={() => review('credited')}
            disabled={actionLoading}
            className="text-sm font-medium text-green-600 hover:text-green-800 flex items-center gap-1 disabled:opacity-50"
          >
            <span className="w-4 h-4 flex items-center justify-center rounded-full border border-green-300 text-green-600">
              <svg className="w-3 h-3 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7" />
              </svg>
            </span>
            <span className="ml-1">Credit</span>
          </button>
          <button
            onClick={() => review('disputed')}
            disabled={actionLoading}
            className="text-sm font-medium text-blue-600 hover:text-blue-800 flex items-center gap-1 disabled:opacity-50"
          >
            <span className="w-4 h-4 flex items-center justify-center rounded-full border border-blue-300 text-blue-600">
              <svg className="w-3 h-3 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            </span>
            <span className="ml-1">Dispute</span>
          </button>
        </div>
      </div>

      <div className="mt-8 grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Invoice Details */}
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-white rounded-lg border border-gray-200 shadow-sm p-6">
            <h3 className="text-sm font-semibold text-gray-900 mb-4 flex items-center gap-2">
              <svg className="w-4 h-4 text-primary-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
              </svg>
              Invoice Details
            </h3>
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <p className="text-xs font-medium text-gray-500 uppercase">Invoice ID</p>
                <p className="text-sm font-medium text-gray-900">{finding.invoice_id.slice(0, 8)}...</p>
              </div>
              <div className="space-y-2">
                <p className="text-xs font-medium text-gray-500 uppercase">Line Item</p>
                <p className="text-sm font-medium text-gray-900">{finding.invoice_line_ref?.line_number || 'N/A'}</p>
              </div>
              <div className="space-y-2">
                <p className="text-xs font-medium text-gray-500 uppercase">Description</p>
                <p className="text-sm font-medium text-gray-900">{finding.invoice_line_ref?.description || 'N/A'}</p>
              </div>
              <div className="space-y-2">
                <p className="text-xs font-medium text-gray-500 uppercase">Weight</p>
                <p className="text-sm font-medium text-gray-900">{finding.invoice_line_ref?.weight || 'N/A'} kg</p>
              </div>
              <div className="space-y-2">
                <p className="text-xs font-medium text-gray-500 uppercase">Rate</p>
                <p className="text-sm font-medium text-gray-900">{finding.invoice_line_ref?.rate !== undefined ? `$${finding.invoice_line_ref.rate}` : 'N/A'}</p>
              </div>
              <div className="space-y-2">
                <p className="text-xs font-medium text-gray-500 uppercase">Billed Amount</p>
                <p className="text-sm font-medium text-gray-900">{finding.currency || ''} {Number(finding.billed_amount || 0).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}</p>
              </div>
            </div>
          </div>
        </div>

        {/* Shipment Details */}
        <div className="bg-white rounded-lg border border-gray-200 shadow-sm p-6">
          <h3 className="text-sm font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <svg className="w-4 h-4 text-primary-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17.657 16.657l13.514 13.514a2 2 0 012.828 0l1.414-1.414a2 2 0 000-2.828zM15 11a3 3 0 11-6 0 3 3 0 016 0zM6.22 6.22l1.414-1.414a1 1 0 011.414 0l2.828 2.828a1 1 0 011.414 1.414l1.414 1.414a1 1 0 01-1.414 1.414L6 9.586l-1.414-1.414a1 1 0 010-1.414z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10 10l2 2m0 0l2 2M8 13l1 1m0 0l2 2M4 5a1 1 0 011-1h4a1 1 0 011 1v3a1 1 0 01-1 1H5a1 1 0 01-1-1V5zm0 4h6v4H4V9zM16 14l1 1m0 0l2 2m-2-2l-2-2m-2 2l-2-2m4 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            Shipment Details
          </h3>
          <div className="space-y-2">
            <div className="flex items-center justify-between py-2 border-b border-gray-100">
              <span className="text-sm text-gray-600">Shipment ID</span>
              <span className="text-sm font-medium text-gray-900">{finding.shipment_ref?.shipment_id || 'N/A'}</span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-gray-100">
              <span className="text-sm text-gray-600">Lane</span>
              <p className="text-sm font-medium text-gray-900">{'NYC → LON'}</p>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-gray-100">
              <span className="text-sm text-gray-600">Weight</span>
              <p className="text-sm font-medium text-gray-900">{finding.shipment_ref?.weight_kg || 'N/A'} kg</p>
            </div>
            <div className="flex items-center justify-between py-2">
              <span className="text-sm text-gray-600">Delivery Date</span>
              <p className="text-sm font-medium text-gray-900">{finding.shipment_ref?.delivery_date || 'N/A'}</p>
            </div>
          </div>
        </div>
      </div>

      {/* Finding Details */}
      <div className="lg:col-span-1 space-y-6">
        <div className="bg-white rounded-lg border border-gray-200 shadow-sm p-6">
          <h3 className="text-sm font-semibold text-gray-900 mb-4">Finding Details</h3>
          <div className="space-y-4">
            <div className="flex items-center justify-between py-2 border-b border-gray-100">
              <span className="text-sm text-gray-600">Finding Type</span>
              <span className="text-sm font-medium text-gray-900 capitalize">{finding.finding_type.replace(/_/g, ' ')}</span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-gray-100">
              <span className="text-sm text-gray-600">Severity</span>
              <span className={`text-sm font-medium ${finding.severity === 'high' ? 'text-red-600' : finding.severity === 'medium' ? 'text-yellow-600' : 'text-gray-600'}`}>
                {finding.severity.charAt(0).toUpperCase() + finding.severity.slice(1)}
              </span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-gray-100">
              <span className="text-sm text-gray-600">Status</span>
              <span className={`text-sm font-medium ${finding.status === 'open' ? 'text-gray-600' : finding.status === 'disputed' ? 'text-yellow-600' : finding.status === 'credited' ? 'text-green-600' : 'text-red-600'}`}>
                {finding.status.charAt(0).toUpperCase() + finding.status.slice(1)}
              </span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-gray-100">
              <span className="text-sm text-gray-600">Confidence</span>
              <span className="text-sm font-medium text-gray-900">
                {finding.confidence !== null ? `${Number(finding.confidence).toFixed(0)}%` : 'N/A'}
              </span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-gray-100">
              <span className="text-sm text-gray-600">Expected Amount</span>
              <span className="text-sm font-medium text-gray-900">
                {finding.expected_amount !== null ? `${finding.currency || ''} ${Number(finding.expected_amount).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : 'N/A'}
              </span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-gray-100">
              <span className="text-sm text-gray-600">Billed Amount</span>
              <span className="text-sm font-medium text-gray-900 text-red-600">
                {finding.billed_amount !== null ? `${finding.currency || ''} ${Number(finding.billed_amount).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : 'N/A'}
              </span>
            </div>
            <div className="flex items-center justify-between py-2">
              <span className="text-sm text-gray-600">At Risk</span>
              <span className="text-sm font-medium text-red-600">
                {finding.at_risk_amount !== null ? `${finding.currency || ''} ${Number(finding.at_risk_amount).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : 'N/A'}
              </span>
            </div>
          </div>
          <div className="mt-4 pt-4 border-t border-gray-100">
            <h4 className="text-xs font-semibold text-gray-500 uppercase mb-2">Explanation</h4>
            <p className="text-sm text-gray-700">{finding.explanation}</p>
          </div>
        </div>
      </div>
    </div>
  )
}
