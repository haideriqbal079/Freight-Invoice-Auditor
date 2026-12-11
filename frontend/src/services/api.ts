import { API_BASE_URL } from '../config'

const API_BASE = API_BASE_URL || 'http://localhost:8000'

async function request<T>(
  method: string,
  path: string,
  body?: any,
  headers: Record<string, string> = {}
): Promise<T> {
  const token = localStorage.getItem('access_token')
  const headersObj: Record<string, string> = {
    ...(body ? { 'Content-Type': 'application/json' } : {}),
    ...headers,
  }
  if (token) {
    headersObj['Authorization'] = `Bearer ${token}`
  }

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers: headersObj,
    body: body ? JSON.stringify(body) : undefined,
  })

  if (!res.ok) {
    const errorText = await res.text()
    throw new Error(errorText || `Request failed: ${res.status}`)
  }

  if (res.status === 204) {
    return undefined as any
  }

  return res.json()
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    request<{ access_token: string; token_type: string }>('/auth/token', 'POST', { email, password }),
  me: () => request<User>('/auth/me', 'GET'),

  // Clients
  listClients: () => request<User[]>('/clients', 'GET'),

  // Invoices
  listInvoices: (params?: { skip?: number; limit?: number; status?: string }) => {
    const searchParams = new URLSearchParams()
    if (params?.skip) searchParams.set('skip', String(params.skip))
    if (params?.limit) searchParams.set('limit', String(params.limit))
    if (params?.status) searchParams.set('status', params.status)
    return request<{ items: Invoice[]; total: number; skip: number; limit: number }>(
      `/invoices?${searchParams.toString()}`,
      'GET'
    )
  },
  getInvoice: (id: string) => request<Invoice>(`/invoices/${id}`, 'GET'),
  getInvoiceLines: (invoiceId: string) => request<InvoiceLine[]>(`/invoices/${invoice_id}/lines`, 'GET'),

  // Findings
  listFindings: (params?: { skip?: number; limit?: number; finding_type?: string; severity?: string; status?: string }) => {
    const searchParams = new URLSearchParams()
    if (params?.skip) searchParams.set('skip', String(params.skip))
    if (params?.limit) searchParams.set('limit', String(params.limit))
    if (params?.finding_type) searchParams.set('finding_type', params.finding_type)
    if (params?.severity) searchParams.set('severity', params.severity)
    if (params?.status) searchParams.set('status', params.status)
    return request<{ items: Finding[]; total: number; skip: number; limit: number }>(
      `/findings?${searchParams.toString()}`,
      'GET'
    )
  },
  getFinding: (id: string) => request<Finding>(`/findings/${id}`, 'GET'),
  reviewFinding: (id: string, status: string, notes?: string) =>
    request<Finding>(`/findings/${id}/review`, 'POST', { status, reviewer_notes: notes }),

  // Disputes
  listDisputes: (params?: { skip?: number; limit?: number; status?: string }) => {
    const searchParams = new URLSearchParams()
    if (params?.skip) searchParams.set('skip', String(params.skip))
    if (params?.limit) searchParams.set('limit', String(params.limit))
    if (params?.status) searchParams.set('status', params.status)
    return request<{ items: DisputeEmail[]; total: number; skip: number; limit: number }>(
      `/disputes?${searchParams.toString()}`,
      'GET'
    )
  },
  getDispute: (id: string) => request<DisputeEmail>(`/disputes/${id}`, 'GET'),
  approveDispute: (id: string, status: string, notes?: string) =>
    request<DisputeEmail>(`/disputes/${id}/approve`, 'POST', { status, reviewer_notes: notes }),
  rejectDispute: (id: string, status: string, notes?: string) =>
    request<DisputeEmail>(`/disputes/${id}/reject`, 'POST', { status, reviewer_notes: notes }),
  editDispute: (id: string, draft_subject: string, draft_body: string) =>
    request<DisputeEmail>(`/disputes/${id}/edit`, 'POST', { draft_subject, draft_body }),

  // Upload
  uploadInvoice: (file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return request<Invoice>('/invoices', 'POST', formData, { 'Content-Type': 'multipart/form-data' })
  },

  // Dashboard
  getDashboardSummary: () => request<DashboardSummary>('/dashboard/summary', 'GET'),

  // Audit log
  listAuditLogs: (skip?: number, limit?: number) => {
    const searchParams = new URLSearchParams()
    if (skip) searchParams.set('skip', String(skip))
    if (limit) searchParams.set('limit', String(limit))
    return request<AuditLog[]>(`/audit?${searchParams.toString()}`, 'GET')
  },
}

import type { User } from '../types'
import type { Invoice } from '../types'
import type { Finding } from '../types'
import type { DisputeEmail } from '../types'
import type { AuditLog } from '../types'
import type { DashboardSummary } from '../types'

export default api
