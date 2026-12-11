import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import FindingsQueue from './FindingsQueue'

describe('Findings Queue', () => {
  const mockFindings = [
    {
      id: '1',
      invoice_id: 'inv-1',
      invoice_line_id: null,
      shipment_id: 'ship-1',
      finding_type: 'wrong_rate',
      severity: 'high',
      expected_amount: '1000.00',
      billed_amount: '1200.00',
      at_risk_amount: '200.00',
      currency: 'USD',
      contract_clause: 'Lane rate clause',
      invoice_line_ref: { line_number: 1, description: 'Freight lane A', weight: '1000', rate: '9.00', amount: '9000.00' },
      shipment_ref: { shipment_id: 'SHIP-001', lane: 'LANE-A', origin: 'NYC', destination: 'LON' },
      explanation: 'Rate mismatch on lane LANE-US-EU',
      confidence: '1.0000',
      status: 'open',
      reviewed_by_user_id: null,
      reviewed_at: null,
      created_at: '2026-01-15T10:00:00Z',
    },
    {
      id: '2',
      invoice_id: 'inv-2',
      invoice_line_id: null,
      shipment_id: 'ship-2',
      finding_type: 'wrong_weight',
      severity: 'medium',
      expected_amount: '500.00',
      billed_amount: '550.00',
      at_risk_amount: '50.00',
      currency: 'USD',
      contract_clause: 'Weight break clause',
      invoice_line_ref: { line_number: 2, description: 'Freight lane B', weight: '500', rate: '10.00', amount: '5000.00' },
      shipment_ref: { shipment_id: 'SHIP-002', lane: 'LANE-B', origin: 'LON', destination: 'SIN' },
      explanation: 'Weight discrepancy on lane LANE-EU-APAC',
      confidence: '0.9500',
      status: 'open',
      reviewed_by_user_id: null,
      reviewed_at: null,
      created_at: '2026-02-15T10:00:00Z',
    },
  ]

  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders findings table', () => {
    const { getByText } = render(
      <MemoryRouter>
        <FindingsQueue findings={mockFindings} />
      </MemoryRouter>
    )
    expect(getByText('Findings Review')).toBeInTheDocument()
    // Check finding types appear in table rows (not select options)
    const tableRows = screen.getAllByRole('row')
    const types = tableRows.map(r => r.textContent).join(' | ')
    expect(types).toContain('wrong rate')
    expect(types).toContain('wrong weight')
  })

  it('filters findings by type', () => {
    const { getByLabelText } = render(
      <MemoryRouter>
        <FindingsQueue findings={mockFindings} />
      </MemoryRouter>
    )
    
    // Select wrong_rate filter
    const filterSelect = getByLabelText(/finding type/i)
    fireEvent.change(filterSelect, { target: { value: 'wrong_rate' } })
    
    const tableRows = screen.getAllByRole('row')
    const types = tableRows.map(r => r.textContent).join(' | ')
    expect(types).toContain('wrong rate')
    expect(types).not.toContain('wrong weight')
  })
})
