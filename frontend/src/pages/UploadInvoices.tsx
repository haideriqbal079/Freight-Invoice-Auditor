import { useState } from 'react'
import { api } from '../services/api'
import { useNavigate } from 'react-router-dom'

export default function UploadInvoices() {
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState(false)
  const navigate = useNavigate()

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files?.[0]) {
      setFile(e.target.files[0])
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!file) return
    setLoading(true)
    setError('')
    try {
      await api.uploadInvoice(file)
      setSuccess(true)
      setLoading(false)
      setTimeout(() => navigate('/findings'), 1500)
    } catch (err: any) {
      setError(err.message || 'Upload failed')
      setLoading(false)
    }
  }

  return (
    <div className="max-w-2xl mx-auto py-6">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Upload Invoice</h1>
          <p className="text-gray-600 text-sm mt-1">Upload freight invoice PDF or image files for audit</p>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 text-red-600 p-3 rounded mb-4 text-sm">
          {error}
        </div>
      )}

      {success && (
        <div className="bg-green-50 text-green-600 p-3 rounded mb-4 text-sm">
          Invoice uploaded successfully. Redirecting to findings...
        </div>
      )}

      <div className="bg-white rounded-lg border border-gray-200 shadow-sm p-8 text-center">
        <div className="flex flex-col items-center space-y-4">
          {file ? (
            <>
              <div className="flex items-center gap-2 text-sm text-gray-600 mb-4">
                <svg className="w-5 h-5 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
                </svg>
                <span>{file.name}</span>
                <span className="text-xs font-medium text-gray-400">({(file.size / 1024).toFixed(1)} KB)</span>
              </div>
              <button
                onClick={() => setFile(null)}
                className="text-xs text-red-600 hover:text-red-800 underline"
              >
                Change file
              </button>
            </>
          ) : (
            <div className="flex flex-col items-center space-y-3">
              <svg className="w-12 h-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              <button
                onClick={() => document.getElementById('file-input')?.click()}
                className="px-6 py-3 border-2 border-dashed border-gray-300 rounded-lg text-sm text-gray-600 hover:border-primary-500 hover:text-primary-600 transition-all cursor-pointer"
              >
                Click to upload or drag and drop
              </button>
              <input
                id="file-input"
                type="file"
                accept=".pdf,.png,.jpg,.jpeg,.csv"
                className="hidden"
                onChange={handleFileChange}
              />
            </div>
          )}
        </div>
        
        {file && (
          <button
            onClick={handleSubmit}
            disabled={loading}
            className="mt-4 w-full bg-primary-600 hover:bg-primary-700 text-white px-6 py-3 rounded-md font-medium disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {loading ? 'Uploading...' : 'Upload Invoice'}
          </button>
        )}
      </div>
    </div>
  )
}
