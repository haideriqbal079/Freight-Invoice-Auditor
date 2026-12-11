import { useState, useEffect } from 'react'
import { api } from '../services/api'
import { AuditLog as AuditLogType } from '../types'

export default function AuditLog() {
  const [logs, setLogs] = useState<AuditLogType[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.listAuditLogs().then((logs) => {
      setLogs(logs.items || logs)
      setLoading(false)
    }).catch(() => setLoading(false))
  }, [])

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Audit Log</h1>
          <p className="text-gray-600 text-sm">Agent activity and decision history</p>
        </div>
      </div>

      <div className="bg-white rounded-lg border border-gray-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Timestamp</th>
                <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Action</th>
                <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Entity</th>
                <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Entity ID</th>
                <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase">User</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {logs.map((log) => (
                <tr key={log.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 text-sm text-gray-600 font-mono">
                    {log.created_at}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-700 font-medium capitalize">
                    {log.action.replace(/_/g, ' ')}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600">
                    {log.entity_type || '-'}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600 font-mono truncate max-w-[120px]">
                    {log.entity_id?.slice(0, 8) || '-'}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600">
                    {log.user_id?.slice(0, 8) || 'System'}
                  </td>
                </tr>
              ))}
              {logs.length === 0 && (
                <tr>
                  <td className="px-4 py-4 text-center text-gray-500" colSpan="5">
                    No audit log entries found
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
