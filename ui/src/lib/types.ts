export type ClaimStatus = 'UPLOADED' | 'PROCESSING' | 'SUCCEEDED' | 'NEEDS_REVIEW' | 'FAILED'

export interface Claim {
  document_id: string
  filename: string
  status: ClaimStatus
  created_at: string
  updated_at: string
  size_bytes: number
  page_count: number | null
  text_source: string | null
  patient_name: string | null
  confidence: number | null
  gross_charges: string | null
  patient_responsibility: string | null
  finding_codes: string[]
  error: string | null
  reasons: string[]
}

export interface Extracted {
  patient_name: string | null
  patient_dob: string | null
  codes: string[]
  gross_charges: string | null
  insurance_paid: string | null
  discount: string | null
  patient_responsibility: string | null
  confidence: number
}

export interface Finding {
  severity: 'info' | 'warning' | 'error'
  code: string
  message: string
}

export interface ClaimResult {
  document_id: string
  status: ClaimStatus
  extracted: Extracted | null
  findings: Finding[]
  reasons: string[]
  error: string | null
  page_count: number | null
  text_source: string | null
}

export interface LogEntry {
  ts: string
  level: 'info' | 'warning' | 'error'
  step: string
  message: string
}

export interface Health {
  status: 'ok' | 'degraded'
  checks: Record<string, boolean>
}
