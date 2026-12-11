import { useState, useEffect } from 'react'
import { api } from '../services/api'

interface Agreement {
  id: string
  client_id: string
  original_filename: string
  file_path: string
  file_type: string
  status: string
  extracted_fields: any
  confidence_score: string | null
  raw_extraction: any
  created_at: string | null
}

export default function Contracts() {
  const [agreements, setAgreements] = useState<Agreement[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    // Try to fetch agreements, but this endpoint may not be fully implemented yet
    // For now, show placeholder state
    setLoading(false)
  }, [])

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Rate Agreements</h1>
          <p className="text-gray-600 text-sm">Review and confirm contract rate agreements</p>
        </div>
        <button className="text-sm text-primary-600 hover:text-primary-700 font-medium flex items-center gap-1">
          <svg className="w-4 h-4 flex items-center justify-center rounded-full border border-gray-300">
            <svg className="w-3 h-3 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 6v6m0 0v6m0-6h6m-6 0H6" />
            </svg>
          </svg>
          <span className="ml-1">Upload Rate Agreement</span>
        </button>
      </div>

      <div className="bg-white rounded-lg border border-gray-200 shadow-sm p-6">
        {agreements.length === 0 ? (
          <div className="text-center py-8">
            <div className="w-12 h-12 bg-gray-200 rounded flex items-center justify-center mx-auto mb-4">
              <svg className="w-6 h-6 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2-5h2a2 2 0 012 2v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4a2 2 0 012-2z" />
              </svg>
            </div>
            <p className="text-gray-600 text-sm">No rate agreements found.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Contract ID</th>
                  <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Filename</th>
                  <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Status</th>
                  <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {agreements.map((a) => (
                  <tr key={a.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-sm text-gray-600 truncate max-w-[120px]">{a.contract_id}</td>
                    <td className="px-4 py-3 text-sm text-gray-600 truncate">{a.original_filename}</td>
                    <td className="px-4 py-3 text-sm">
                      <span className={`px-2 py-1 rounded text-xs font-semibold ${
                        a.status === 'confirmed' ? 'text-green-600 bg-green-100' :
                        a.status === 'rejected' ? 'text-red-600 bg-red-100' :
                        'text-yellow-600 bg-yellow-100'
                      }`}>
                        {finding.status.replace(/_/g, ' ')}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-sm">
                      <button className="text-primary-600 hover:text-primary-700 text-sm">
                        View Details
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
