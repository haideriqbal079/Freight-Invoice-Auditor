import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../services/api'
import { DisputeEmail } from '../types'

export default function Disputes() {
  const [disputes, setDisputes] = useState<DisputeEmail[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('')

  useEffect(() => {
    api.listDisputes({ skip: 0, limit: 100 }).then((data) => {
      setDisputes(data.items)
      setLoading(false)
    }).catch(() => setLoading(false))
  }, [])

  const filteredDisputes = disputes.filter(d => filter === '' || d.status === filter)

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dispute Emails</h1>
          <p className="text-gray-600 text-sm">Review and manage dispute email drafts</p>
        </div>
        <button className="text-sm text-primary-600 hover:text-primary-700 font-medium flex items-center gap-1">
          <svg className="w-4 h-4 flex items-center justify-center rounded-full border border-gray-300">
            <svg className="w-3 h-3 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 10v6m0 0l-3-3m3 3l4-4m5-5h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </svg>
          New Draft
        </button>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-screen">Loading...</div>
      ) : (
        <div className="bg-white rounded-lg border border-gray-200 shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Dispute ID</th>
                  <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Subject</th>
                  <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Status</th>
                  <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Status</th>
                  <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {filteredDisputes.map((d) => (
                  <tr key={d.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-sm text-gray-600 truncate max-w-[100px]">
                      {d.id.slice(0, 8)}...
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-600 truncate max-w-[200px]">
                      {d.draft_subject}
                    </td>
                    <td className="px-4 py-3 text-sm">
                      <span className={`px-2 py-1 rounded text-xs font-semibold ${
                        d.status === 'drafted' ? 'text-yellow-600 bg-yellow-100' :
                        d.status === 'approved' ? 'text-blue-600 bg-blue-100' :
                        d.status === 'sent' ? 'text-green-600 bg-green-100' :
                        'text-red-600 bg-red-100'
                      }`}>
                        {d.status.charAt(0).toUpperCase() + d.status.slice(1)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-sm">
                      <div className="flex gap-2">
                        <Link to={`/findings/${d.finding_id}`} className="text-sm text-primary-600 hover:text-primary-700">
                          View Finding
                        </Link>
                        {d.status === 'drafted' && (
                          <button className="text-sm text-green-600 hover:text-green-800 flex items-center gap-1">
                            <span className="w-3 h-3 flex items-center justify-center rounded-full border border-green-300 text-green-600">
                              <svg className="w-2 h-2 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7" />
                              </svg>
                            </span>
                            <span className="ml-1">Approve</span>
                          </button>
                        )}
                        {d.status === 'drafted' && (
                          <button className="text-sm text-red-600 hover:text-red-800 flex items-center gap-1">
                            <span className="w-3 h-3 flex items-center justify-center rounded-full border border-red-300 text-red-600">
                              <svg className="w-2 h-2 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                              </svg>
                            </span>
                            <span className="ml-1">Reject</span>
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
