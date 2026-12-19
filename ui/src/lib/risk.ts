import type { Claim } from './types'

export type RiskLevel = 'high' | 'medium' | 'low'

export interface Risk {
  id: string
  level: RiskLevel
  title: string
  detail: string
  category: string
  claim: Claim
}

export const RISK_META: Record<RiskLevel, { label: string; color: string; tone: string }> = {
  high: { label: 'High', color: '#ef4444', tone: 'bg-red-50 text-red-700 ring-red-200' },
  medium: { label: 'Medium', color: '#f59e0b', tone: 'bg-amber-50 text-amber-700 ring-amber-200' },
  low: { label: 'Low', color: '#3b82f6', tone: 'bg-blue-50 text-blue-700 ring-blue-200' },
}

const FINDING_RISKS: Record<string, Omit<Risk, 'id' | 'claim'>> = {
  AMOUNT_MISMATCH: {
    level: 'high',
    category: 'Billing accuracy',
    title: 'Payment arithmetic mismatch',
    detail: 'Gross - insurance paid - discount does not equal patient responsibility. Possible billing error or incorrect balance billing.',
  },
  INSURANCE_EXCEEDS_GROSS: {
    level: 'high',
    category: 'Overpayment',
    title: 'Insurance paid exceeds gross charges',
    detail: 'Possible overpayment or data entry error; needs recoupment review.',
  },
  NEGATIVE_RESPONSIBILITY: {
    level: 'high',
    category: 'Overpayment',
    title: 'Negative patient responsibility',
    detail: 'Patient may be owed a refund, or the amounts were misread.',
  },
  MISSING_CODES: {
    level: 'high',
    category: 'Coding',
    title: 'No NDC / CPT code found',
    detail: 'Claims without procedure or drug codes cannot be adjudicated automatically.',
  },
  MISSING_FIELDS: {
    level: 'medium',
    category: 'Data completeness',
    title: 'Required fields missing',
    detail: 'Patient identity or amount fields are missing; the claim may be denied for incomplete data.',
  },
  LOW_CONFIDENCE: {
    level: 'medium',
    category: 'Extraction quality',
    title: 'Low extraction confidence',
    detail: 'The model was not confident in the extracted values. Verify against the source document.',
  },
  HIGH_VALUE: {
    level: 'medium',
    category: 'High value',
    title: 'High-value claim',
    detail: 'Gross charges exceed the second-reviewer threshold.',
  },
  INVALID_LLM_OUTPUT: {
    level: 'medium',
    category: 'Extraction quality',
    title: 'Extraction output invalid',
    detail: 'The model response did not match the required schema; manual entry required.',
  },
  NO_TEXT: {
    level: 'high',
    category: 'Document quality',
    title: 'No readable text',
    detail: 'The document could not be read. Re-scan at a higher quality.',
  },
}

export function risksFor(claims: Claim[]): Risk[] {
  const risks: Risk[] = []
  const seen = new Map<string, Claim>()

  for (const claim of claims) {
    for (const code of new Set(claim.finding_codes)) {
      const meta = FINDING_RISKS[code]
      if (meta) risks.push({ ...meta, id: `${claim.document_id}:${code}`, claim })
    }
    if (claim.status === 'FAILED') {
      risks.push({
        id: `${claim.document_id}:FAILED`,
        level: 'high',
        category: 'Processing',
        title: 'Processing failed',
        detail: claim.error ?? 'The claim could not be processed.',
        claim,
      })
    }
    if (claim.text_source && claim.text_source !== 'pdf-text' && claim.status !== 'FAILED') {
      risks.push({
        id: `${claim.document_id}:OCR`,
        level: 'low',
        category: 'Document quality',
        title: 'Scanned / image content (OCR)',
        detail: 'Values were read by OCR and are more error-prone than typed text. Spot-check amounts.',
        claim,
      })
    }
    if (claim.patient_responsibility !== null && Number(claim.patient_responsibility) >= 500) {
      risks.push({
        id: `${claim.document_id}:OOP`,
        level: 'low',
        category: 'Patient impact',
        title: 'High patient out-of-pocket amount',
        detail: 'Consider copay assistance or financial counselling follow-up.',
        claim,
      })
    }
    if (claim.patient_name && claim.gross_charges) {
      const key = `${claim.patient_name.toLowerCase()}|${Number(claim.gross_charges)}`
      const first = seen.get(key)
      if (first) {
        risks.push({
          id: `${claim.document_id}:DUP`,
          level: 'medium',
          category: 'Duplicate claim',
          title: 'Possible duplicate claim',
          detail: `Same patient and gross charges as ${first.filename}.`,
          claim,
        })
      } else {
        seen.set(key, claim)
      }
    }
  }
  const order: Record<RiskLevel, number> = { high: 0, medium: 1, low: 2 }
  return risks.sort((a, b) => order[a.level] - order[b.level])
}

export const WATCHLIST = [
  { title: 'PHI / HIPAA exposure', detail: 'Claims contain protected health information. Keep access role-based and audit every view.' },
  { title: 'Upcoding & unbundling', detail: 'Verify CPT codes match the service described; watch for unusual high-cost code patterns.' },
  { title: 'Eligibility & coverage', detail: 'Confirm the patient was covered on the date of service before releasing payment.' },
  { title: 'Timely filing', detail: 'Payers deny claims filed after their deadline; track claim age.' },
  { title: 'Copay-assistance compliance', detail: 'Manufacturer discounts must not exceed the amount remaining after insurance payment.' },
]
