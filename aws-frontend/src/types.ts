export type Role = "organiser" | "guest";
export type EventType = "reception" | "marriage";
export type TableCondition =
  | "Available"
  | "Occupied"
  | "Damaged"
  | "Under Maintenance"
  | "Unavailable";

export interface Wedding {
  id: number;
  wedding_code: string;
  wedding_name: string;
  couple_names: string;
  wedding_date: string;
  marriage_time: string;
  marriage_venue: string;
  reception_date: string;
  reception_time: string;
  reception_venue: string;
  gift_notes: string;
  total_capacity?: number;
  normal_tables_count?: number;
  seats_per_table?: number;
  wheelchair_spaces?: number;
  emergency_tables_count?: number;
  created_at?: string;
}

export interface AssignmentSummaryTable {
  table_id: number;
  table_code: string;
  label: string;
  row_group: string;
  condition_status: string;
  is_emergency: boolean;
  seat_numbers: number[];
  wheelchair_seats: number[];
}

export interface AssignmentSummary {
  assigned: boolean;
  tables: AssignmentSummaryTable[];
  summary: string;
}

export interface OrganiserUser {
  id: number;
  full_name: string;
  email: string;
  phone: string;
}

export interface GuestRecord {
  id: number;
  wedding_id: number;
  registration_id: string;
  invitation_id: string;
  full_name: string;
  phone: string;
  attending_count: number;
  family_count: number;
  group_name: string;
  family_seating_pref: string;
  food_preference: string;
  priority_seating: boolean;
  is_walk_in: boolean;
  cancelled: boolean;
  has_wheelchair: boolean;
  wheelchair_count: number;
  assistance_count: number;
  accessible_guest_names: string;
  accessibility_notes: string;
  reception_status: string;
  reception_checked_in_at: string | null;
  marriage_status: string;
  marriage_checked_in_at: string | null;
  attendance_status?: string;
  reception_assignment?: AssignmentSummary;
  marriage_assignment?: AssignmentSummary;
  assignment?: AssignmentSummary;
  created_at: string;
}

export interface SeatingStats {
  event_type: EventType;
  total_registered_guests: number;
  total_expected_attendees: number;
  arrived_guests: number;
  arrived_heads: number;
  not_arrived_guests: number;
  occupied_seats: number;
  available_seats: number;
  active_capacity: number;
  wheelchair_required: number;
  wheelchair_capacity: number;
  emergency_seats_available: number;
  additional_guests: number;
  priority_guests: number;
  overflow_seats: number;
  damaged_tables_count: number;
  open_damage_alerts: number;
  pending_emergencies: number;
}

export interface SeatSlot {
  assignment_id?: number;
  seat_id: number;
  seat_number: number;
  status: string;
  is_wheelchair_seat?: boolean;
  is_priority_seat?: boolean;
  guest_id: number | null;
  guest_name?: string;
  registration_id?: string;
  group_name?: string;
  arrived?: boolean;
}

export interface FloorTable {
  id: number;
  event_type: EventType;
  table_code: string;
  label: string;
  row_group: string;
  capacity: number;
  wheelchair_capacity: number;
  occupied_count: number;
  free_count: number;
  is_priority_zone: boolean;
  is_emergency: boolean;
  emergency_approved: boolean;
  condition_status: TableCondition;
  condition_note: string;
  seats: SeatSlot[];
}

export interface UnassignedGuest {
  id: number;
  full_name: string;
  registration_id: string;
  attending_count: number;
  has_wheelchair: boolean;
  wheelchair_count: number;
  priority_seating: boolean;
  group_name: string;
}

export interface AllocationReport {
  event_type: EventType;
  assigned_guests: number;
  assigned_seats: number;
  overflow_seats: number;
  conflicts: Array<{
    guest_id: number;
    guest_name: string;
    missing_regular_seats: number;
    missing_wheelchair_spaces: number;
    reason: string;
  }>;
  suggested_emergencies: Array<{
    table_id: number;
    table_code: string;
    capacity: number;
  }>;
  stats: SeatingStats;
}

export interface EmergencyRequest {
  id: number;
  table_id: number;
  table_code: string;
  capacity: number;
  requested_reason: string;
  status: string;
  created_at: string;
}

export interface DamagePlanItem {
  assignment_id: number;
  guest_id: number;
  guest_name: string;
  is_wheelchair_seat: boolean;
  from_table_id: number;
  from_seat: number;
  to_table_id: number | null;
  to_table_code: string;
  to_seat_id: number | null;
  to_seat: number | null;
  validated: boolean;
}

export interface DamageAlert {
  id: number;
  event_type: EventType;
  table_id: number;
  table_code: string;
  label: string;
  condition_status: string;
  capacity: number;
  severity: string;
  affected_guests_count: number;
  issue_note: string;
  proposed_plan: DamagePlanItem[];
  status: string;
  created_at: string;
  resolved_at: string | null;
}

export interface GiftItem {
  id: number;
  wedding_id: number;
  title: string;
  category: string;
  description: string;
  optional_link: string;
  s3_image_key: string | null;
  image_url: string | null;
  created_at: string;
}

export interface AnnouncementItem {
  id: number;
  event_type: "reception" | "marriage" | "both";
  title: string;
  body: string;
  created_at: string;
}

export interface AuditItem {
  event_type: string;
  actor_role: string;
  action: string;
  details: string;
  created_at: string;
}

export interface BedrockAdvice {
  model_id: string;
  focus: string;
  headline: string;
  explanation: string;
  recommendations: string[];
  warnings: string[];
  constraint_guarantee: string;
}

export interface HealthResponse {
  status: string;
  app: string;
  database_connected: boolean;
  services: {
    environment: string;
    database: string;
    cognito_configured: boolean;
    dev_local_auth: boolean;
    s3_configured: boolean;
    bedrock_configured: boolean;
    cloudwatch_log_group_configured: boolean;
    secrets_manager_configured: boolean;
  };
  gift_categories: string[];
}
