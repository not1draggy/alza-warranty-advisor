export type Verdict =
  | "recommended"
  | "neutral"
  | "not_recommended"
  | "insufficient_evidence"
  | "service_unavailable";

export type RiskBand = "low" | "moderate" | "high" | "severe";
export type ConfidenceBand = "high" | "medium" | "low";
export type EvidenceLevel = "verified" | "partial" | "modelled" | "none";
export type ValueOrigin = "sourced" | "derived" | "estimated";

export type SourceType =
  | "manufacturer"
  | "authorized_service"
  | "repair_professional"
  | "parts_catalog"
  | "reliability_report"
  | "community"
  | "retailer"
  | "unknown";

export interface Citation {
  source_id: string;
  url: string;
  domain: string;
  title: string | null;
  source_type: SourceType;
  quality_score: number;
  retrieved_at: string;
  quote: string | null;
}

export interface MoneyRange {
  currency: string;
  minimum: number;
  typical: number;
  maximum: number;
  origin: ValueOrigin;
}

export interface FailureMode {
  slug: string;
  name: string;
  component: string | null;
  description: string | null;
  annual_probability: number;
  window_probability: number;
  probability_origin: ValueOrigin;
  cost: MoneyRange;
  repair_difficulty: string | null;
  typical_repair_days: number | null;
  parts_availability: string | null;
  confidence: number;
  citations: Citation[];
}

export type Criticality = "critical" | "major" | "minor";
export type Severity = "low" | "moderate" | "high" | "critical";

export interface ComponentFailureView {
  name: string;
  description: string | null;
  /** null means unknown — never render it as 0. */
  annual_probability: number | null;
  window_probability: number | null;
  probability_origin: ValueOrigin;
  severity: Severity;
  repair_difficulty: string | null;
  cost: MoneyRange | null;
  citations: Citation[];
}

export interface ComponentView {
  slug: string;
  name: string;
  role: string;
  criticality: Criticality;
  failures: ComponentFailureView[];
  /** null when the component carries no usable numbers. */
  risk_score: number | null;
  failure_probability: number | null;
  cost: MoneyRange | null;
  confidence: number;
  notes: string | null;
  citations: Citation[];
}

export interface Economics {
  currency: string;
  /** null everywhere means unknown. Rendering these as 0 would claim the repair
   *  is free and the failure never happens. */
  expected_repair_cost: number | null;
  average_repair_cost: number | null;
  worst_case_repair_cost: number | null;
  failure_probability: number | null;
  warranty_price: number;
  net_value: number | null;
  value_ratio: number | null;
  break_even_probability: number | null;
}

export interface RiskAssessment {
  /** null means unknown — a 0 here would read as "this product is safe". */
  score: number | null;
  band: RiskBand | null;
  drivers: string[];
  /** Share of the product, weighted by criticality, the score rests on. */
  coverage: number;
  unknown_components: string[];
}

export interface ConfidenceAssessment {
  score: number;
  band: ConfidenceBand;
  evidence_level: EvidenceLevel;
  source_count: number;
  independent_domains: number;
  drivers: string[];
  uncertainties: string[];
}

export interface ProductView {
  display_name: string;
  product_category: string;
  technology: string | null;
  architecture_notes: string | null;
  manufacturer: string | null;
  category: string | null;
  model_number: string | null;
  release_year: number | null;
  specifications: Record<string, string>;
  aliases: string[];
  identification_confidence: number;
  alternatives: string[];
}

export interface TimelinePoint {
  year: number;
  cumulative_failure_probability: number;
  cumulative_expected_cost: number;
}

export interface VerdictView {
  decision: Verdict;
  headline: string;
  summary: string;
  reasons: string[];
}

export interface AnalysisResult {
  id: string;
  generated_at: string;
  from_cache: boolean;
  query: string;
  warranty_years: number;
  product: ProductView;
  components: ComponentView[];
  verdict: VerdictView;
  economics: Economics;
  risk: RiskAssessment;
  confidence: ConfidenceAssessment;
  failure_modes: FailureMode[];
  timeline: TimelinePoint[];
  sources: Citation[];
  assumptions: string[];
  warnings: string[];
}

export interface AnalysisStage {
  stage: string;
  label: string;
  status: "running" | "done" | "failed";
  detail: string | null;
  progress: number;
}

export interface AnalysisRequest {
  query: string;
  warranty_years: number;
  warranty_price: number;
  currency: string;
  product_price?: number | null;
  refresh?: boolean;
  session_id?: string | null;
}

export interface HistoryEntry {
  id: string;
  created_at: string;
  query: string;
  warranty_years: number;
  warranty_price: number;
  currency: string;
  analysis_id: string | null;
  verdict: Verdict | null;
  risk_score: number | null;
  confidence: number | null;
  product_name: string | null;
}

export interface HistoryPage {
  items: HistoryEntry[];
  total: number;
}

export interface Capabilities {
  environment: string;
  llm: {
    configured: boolean;
    providers: string[];
    status: "unknown" | "ok" | "failing";
    /** Present once a call has actually failed. */
    problem?: {
      reason: string;
      detail: string;
      needs_configuration: boolean;
    };
  };
  search: { configured: boolean; providers: string[] };
  embeddings: { configured: boolean };
  analysis_available: boolean;
}

export interface ApiError {
  code: string;
  message: string;
  request_id?: string;
  details?: Record<string, unknown>;
}
