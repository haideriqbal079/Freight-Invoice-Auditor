import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import Dashboard from './Dashboard'

describe('Dashboard', () => {
  const mockSummary = {
    total_invoices: 100,
    total_findings: 40,
    open_findings: 10,
    disputed_findings: 5,
    credited_findings: 20,
    rejected_findings: 5,
    total_at_risk: '50000.00',
    findings_by_type: {
      wrong_rate: 10,
      wrong_weight: 5,
      unapproved_surcharge: 8,
      miscalculated_surcharge: 7,
      expired_rate: 3,
      duplicate_billing: 3,
      arithmetic_error: 2,
      shipment_not_found: 2,
    },
    findings_by_severity: {
      low: 10,
      medium: 15,
      high: 10,
      critical: 5,
    },
    recent_findings: [
      {
        id: '1',
        invoice_id: 'inv-1',
        finding_type: 'wrong_rate',
        severity: 'high',
        at_risk_amount: '200.00',
        currency: 'USD',
        status: 'open',
        created_at: '2026-02-15T10:00:00Z',
      },
    ],
    invoices_by_status: {
      uploaded: 30,
      extracted: 40,
      matched: 20,
      findings_review: 5,
      disputed: 3,
      archived: 2,
    },
    monthly_trend: [
      { date: '2026-01', count: 5 },
      { date: '2026-02', count: 10 },
      { date: '2026-03', count: 15 },
      { date: '2026-04', count: 8 },
      { date: '2026-05', count: 12 },
      { date: '2026-06', count: 20 },
    ],
  }

  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders dashboard summary cards', () => {
    const { getByText } = render(<Dashboard summary={mockSummary} />)
    expect(getByText('Dashboard')).toBeInTheDocument()
    expect(getByText('Total Invoices')).toBeInTheDocument()
    expect(getByText('Total Findings')).toBeInTheDocument()
    expect(getByText('Open Findings')).toBeInTheDocument()
    expect(getByText('At Risk')).toBeInTheDocument()
  })

  it('displays findings by type', () => {
    const { getByText } = render(<Dashboard summary={mockSummary} />)
    expect(getByText('wrong rate')).toBeInTheDocument()
    expect(getByText('wrong weight')).toBeInTheDocument()
    expect(getByText('unapproved surcharge')).toBeInTheDocument()
  })

  it('displays invoices by status', () => {
    const { getByText } = render(<Dashboard summary={mockSummary} />)
    expect(getByText('uploaded')).toBeInTheDocument()
    expect(getByText('extracted')).toBeInTheDocument()
    expect(getByText('matched')).toBeInTheDocument()
  })
})
