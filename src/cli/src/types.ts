// Order types
export enum OrderType {
  EXAMINATION = 'examination',
  LAB = 'lab',
  MEDICATION = 'medication',
  SURGERY = 'surgery',
  DIAGNOSIS = 'diagnosis',
  NURSING = 'nursing',
  OTHER = 'other'
}

export enum OrderStatus {
  PENDING = 'pending',
  EXECUTED = 'executed',
  CANCELLED = 'cancelled',
  COMPLETED = 'completed'
}

export enum BreakpointType {
  NO_EXECUTION = 'no_execution',
  NO_RESULT = 'no_result',
  NO_PROGRESSION = 'no_progression',
  TIME_INVERSION = 'time_inversion'
}

export enum Severity {
  CRITICAL = 'critical',
  HIGH = 'high',
  MEDIUM = 'medium',
  LOW = 'low'
}

export enum LinkType {
  PARENT = 'parent',
  SEQUENTIAL = 'sequential',
  THERAPEUTIC = 'therapeutic'
}

// Interfaces
export interface Order {
  id: string;
  patient_id: string;
  doctor_id: string;
  department: string;
  order_type: OrderType;
  order_name: string;
  parent_order_id: string | null;
  created_at: string;
  executed_at: string | null;
  result_recorded_at: string | null;
  status: OrderStatus;
}

export interface CascadeLink {
  from_order_id: string;
  to_order_id: string;
  link_type: LinkType;
}

export interface Breakpoint {
  cascade_id: string;
  from_order_id: string;
  to_order_id: string | null;
  breakpoint_type: BreakpointType;
  severity: Severity;
  description: string;
  detected_at?: string;
}

export interface Cascade {
  id: string;
  patient_id: string;
  root_order_id: string;
  order_ids: string[];
  links: CascadeLink[];
  breakpoints: Breakpoint[];
  created_at: string;
  depth: number;
}

export interface BreakpointsSummary {
  total: number;
  by_type: Record<string, number>;
  by_severity: Record<string, number>;
}

export interface AnalysisReport {
  total_patients: number;
  total_orders: number;
  total_cascades: number;
  cascades_by_type: Record<string, number>;
  breakpoints_summary: BreakpointsSummary;
  severity_summary: Record<string, number>;
  cascades: Cascade[];
  llm_narrative?: string;
  generated_at?: string;
}

// CLI options interfaces
export interface AnalyzeOptions {
  input: string;
  output?: string;
  format: 'json' | 'markdown' | 'html';
  dryRun?: boolean;
  breakpointType?: BreakpointType;
  patientId?: string;
  department?: string;
}

export interface VisualizeOptions {
  input: string;
  output?: string;
}
