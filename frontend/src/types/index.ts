export interface IndexItem {
  code: string
  name: string
  scope: string
  route: string | null
  value: number
  unit: string | null
  explanation: string | null
}

export interface RouteItem {
  route: string
  name: string
  value: number
  unit: string | null
  explanation: string | null
}

export interface RecordItem {
  id: number
  raw_input_id: number | null
  fact_type: string
  flight_no: string | null
  flight_date: string | null
  origin: string | null
  dest: string | null
  route: string | null
  awb_no: string | null
  uld_id: string | null
  cargo_type: string | null
  pieces: number | null
  weight_kg: number | null
  chargeable_weight: number | null
  price_100kg: number | null
  price_4t: number | null
  price_5t: number | null
  created_at: string | null
}

export interface TrendPoint {
  code: string
  name: string
  value: number
  created_at: string
}

export interface ApiResponse<T> {
  success: boolean
  data: T
  message?: string
}

export interface ParseJobItem {
  id: number
  raw_input_id: number | null
  detected_template: string | null
  template_confidence: number | null
  status: string
  llm_model_used: string | null
  llm_tokens_used: number | null
  llm_latency_ms: number | null
  validation_passed: boolean
  needs_review: boolean
  review_reason: string | null
  reviewed_by: string | null
  reviewed_at: string | null
  created_at: string | null
}

export interface ParseResultItem {
  id: number
  parse_job_id: number
  raw_input_id: number | null
  fact_type: string
  flight_no: string | null
  flight_date: string | null
  origin: string | null
  dest: string | null
  route: string | null
  awb_no: string | null
  uld_id: string | null
  position: string | null
  cargo_type: string | null
  pieces: number | null
  weight_kg: number | null
  chargeable_weight: number | null
  price_100kg: number | null
  price_4t: number | null
  price_5t: number | null
  field_confidence: string | null
  overall_confidence: number | null
  status: string
  is_imported: boolean
  created_at: string | null
}

export interface ReviewQueueItem {
  id: number
  parse_job_id: number
  parse_result_id: number | null
  field_name: string
  field_value: string | null
  original_value: string | null
  confidence: number | null
  status: string
  suggested_value: string | null
  corrected_value: string | null
  review_notes: string | null
  reviewed_by: string | null
  reviewed_at: string | null
  created_at: string | null
}

export interface GovernanceStats {
  total_jobs: number
  pending_review: number
  approved: number
  rejected: number
  avg_confidence: number
  error_types: Record<string, number>
}
