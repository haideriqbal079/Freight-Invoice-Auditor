export interface User {
  id: string
  email: string
  role: 'admin' | 'auditor' | 'viewer'
  is_active: boolean
  client_id: string
}

export interface Finding {
  id: string
  client_id: string
  invoice_id: string
  invoice_line_id: string | null
  shipment_id: string | null
  finding_type: string
  severity: string
  expected_amount: string | null
  billed_amount: string | null
  at_risk_amount: string | null
  currency: string | null
  contract_clause: string | null
  invoice_line_ref: any
  shipment_ref: any
  explanation: string | null
  confidence: string | null
  status: string
  reviewed_by_user_id: string | null
  reviewed_at: string | null
  created_at: string | null
}

export interface Invoice {
  id: string
  client_id: string
  agreement_id: string | null
  original_filename: string
  file_path: string
  file_type: string
  status: string
  extracted_fields: any
  confidence_score: string | null
  raw_extraction: any
  created_at: string | null
}

export interface DisputeEmail {
  id: string
  finding_id: string
  invoice_id: string
  draft_subject: string
  draft_body: string
  status: string
  approved_by_user_id: string | null
  approved_at: string | null
  sent_at: string | null
  created_at: string | null
}

export interface AuditLog {
  id: string
  client_id: string
  user_id: string | null
  action: string
  entity_type: string | null
  entity_id: string | null
  old_value: any
  new_value: any
  created_at: string | null
}

export interface DashboardSummary {
  total_invoices: number
  total_findings: number
  open_findings: number
  disputed_findings: number
  credited_findings: number
  rejected_findings: number
  total_at_risk: string
  findings_by_type: Record<string, number>
  findings_by_severity: Record<string, number>
  recent_findings: any[]
  invoices_by_status: Record<string, number>
  monthly_trend: any[]
}

export interface AuthState {
  user: User | null
  token: string | null
  isAuthenticated: boolean
}
