export type EventSection = 'RECEPTION' | 'MARRIAGE';
export type UserRole = 'ORGANISER' | 'GUEST';

export interface WeddingPublic {
  id: number;
  organiser_code: string;
  wedding_name: string;
  couple_names: string;
  wedding_date: string;
  wedding_time: string;
  reception_date: string;
  reception_time: string;
  reception_venue: string;
  reception_address?: string;
  marriage_venue: string;
  marriage_address?: string;
  gift_intro_note?: string;
}

export interface OrganiserInfo {
  id: number;
  full_name: string;
  email: string;
  phone?: string;
}

export interface AccessibilityInfo {
  requires_accessibility: boolean;
  wheelchair_users_count: number;
  assistance_needed_count: number;
  affected_guest_names: string;
  additional_requirements: string;
}

export interface AssignedTableInfo {
  table_id?: number;
  table_code: string;
  table_label: string;
  zone: string;
  is_accessible?: boolean;
  is_priority_zone?: boolean;
  is_locked?: boolean;
  seats: Array<{
    seat_id?: number;
    seat_number: number;
    seat_label?: string;
    is_wheelchair?: boolean;
    is_wheelchair_seat?: boolean;
    occupant_name?: string;
  }>;
}

export interface GuestItem {
  id: number;
  registration_id: string;
  invitation_id: string;
  full_name: string;
  mobile_number: string;
  email?: string;
  attendees_count: number;
  family_members_count: number;
  family_group_name: string;
  attending_reception: boolean;
  attending_marriage: boolean;
  food_preference: string;
  seating_preference: string;
  is_priority: boolean;
  priority_reason: string;
  attendance_status: string;
  marriage_attendance_status: string;
  actual_arrived_count: number;
  checked_in_at: string | null;
  is_walk_in: boolean;
  notes: string;
  accessibility: AccessibilityInfo;
  assigned_tables: AssignedTableInfo[];
  assigned_seats_count: number;
  qr_payload?: string;
  qr_data_url?: string;
  created_at: string;
}

export interface SeatItem {
  id: number;
  seat_number: number;
  seat_label: string;
  seat_type: 'STANDARD' | 'PRIORITY' | 'WHEELCHAIR' | 'EMERGENCY';
  is_reserved_wheelchair: boolean;
  is_occupied: boolean;
  occupant_name: string | null;
  guest_id: number | null;
  is_locked: boolean;
}

export interface TableAssignedGuest {
  guest_id: number;
  full_name: string;
  invitation_id: string;
  mobile_number: string;
  is_priority: boolean;
  attendance_status: string;
  family_group_name: string;
  is_locked: boolean;
  seats: Array<{
    seat_id: number;
    seat_number: number;
    seat_label: string;
    is_wheelchair_seat: boolean;
    occupant_name: string;
  }>;
}

export interface TableItem {
  id: number;
  event_section: EventSection;
  table_number: number;
  table_code: string;
  label: string;
  zone: string;
  capacity: number;
  wheelchair_slots: number;
  wheelchair_reserved_free: number;
  occupied_count: number;
  available_count: number;
  is_front_row: boolean;
  is_priority_zone: boolean;
  is_accessible: boolean;
  is_emergency: boolean;
  is_active: boolean;
  condition: 'AVAILABLE' | 'OCCUPIED' | 'DAMAGED' | 'UNDER_MAINTENANCE' | 'UNAVAILABLE';
  condition_note: string;
  pos_x: number;
  pos_y: number;
  shape: 'ROUND' | 'RECT';
  seats: SeatItem[];
  assigned_guests: TableAssignedGuest[];
}

export interface GiftItem {
  id: number;
  name: string;
  category: string;
  description: string;
  estimated_price: string;
  external_link: string;
  image_url: string;
  created_at?: string;
}

export interface AnnouncementItem {
  id: number;
  event_section: EventSection;
  title: string;
  message: string;
  priority: 'INFO' | 'IMPORTANT';
  created_at: string;
}

export interface DashboardData {
  event_section: EventSection;
  stats: {
    total_registered_guests: number;
    total_expected_attendees: number;
    guests_arrived_parties: number;
    guests_arrived_headcount: number;
    guests_not_arrived_parties: number;
    guests_not_arrived_headcount: number;
    total_capacity: number;
    normal_capacity: number;
    available_seats: number;
    available_regular_seats: number;
    occupied_seats: number;
    wheelchair_spaces_required: number;
    wheelchair_spaces_reserved: number;
    wheelchair_spaces_available: number;
    priority_guests: number;
    emergency_seats_available: number;
    emergency_seats_active: number;
    additional_guests: number;
    overflow_guests: number;
    walk_in_headcount: number;
    damaged_tables_count: number;
    unseated_headcount: number;
  };
  alerts: {
    damage_alerts: Array<{
      id: number;
      table_id: number;
      table_code: string;
      table_label: string;
      condition: string;
      reason: string;
      affected_guests_count: number;
      created_at: string;
    }>;
    emergency_suggestions: Array<{
      id: number;
      table_id: number | null;
      overflow_count: number;
      seats_needed: number;
      message: string;
      status: string;
      created_at: string;
    }>;
  };
  charts: {
    zone_utilization: Array<{ zone: string; capacity: number; occupied: number; available: number }>;
    food_preferences: Array<{ name: string; value: number }>;
    attendance_breakdown: Array<{ name: string; value: number }>;
    seat_allocation: Array<{ name: string; value: number }>;
  };
}
