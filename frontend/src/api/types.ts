// Mirrors the Pydantic response models in backend/foodbridge/api/schemas.py.

export type Role = 'donor' | 'charity' | 'administrator';

export type DonationStatus =
  'available' | 'partially_requested' | 'fully_requested' | 'completed' | 'expired';

export type RequestStatus = 'pending' | 'approved' | 'rejected' | 'completed';

export interface Choice {
  value: string;
  label: string;
}

export interface User {
  id: string;
  role: Role;
  role_label: string;
  name: string;
  email: string;
  phone: string;
  city: string;
  address: string;
  created_at: string;
  donor_type: string | null;
  donor_type_label: string | null;
  registration_number: string | null;
  permissions: string[];
  is_demo_account: boolean;
}

export interface Party {
  id: string;
  name: string;
  city: string;
  detail: string;
}

export interface Contact {
  name: string;
  phone: string;
  email: string;
  address: string;
}

export interface TimelineEvent {
  at: string;
  action: string;
  message: string;
}

export interface Donation {
  id: string;
  food_name: string;
  category: string;
  category_label: string;
  unit: string;
  unit_label: string;
  quantity: number;
  allocated_quantity: number;
  delivered_quantity: number;
  pending_quantity: number;
  available_quantity: number;
  donation_date: string;
  expiry_date: string;
  days_until_expiry: number;
  status: DonationStatus;
  status_label: string;
  description: string;
  expiry_note: string;
  donor: Party;
  request_count: number;
  pending_request_count: number;
  created_at: string;
  updated_at: string;
  actions: {
    can_edit: boolean;
    can_delete: boolean;
    can_expire: boolean;
    can_request: boolean;
  };
}

export interface DonationDetail extends Donation {
  pickup_address: string | null;
  donor_contact: Contact | null;
  requests: FoodRequest[];
  timeline: TimelineEvent[];
}

export interface FoodRequest {
  id: string;
  donation_id: string;
  food_name: string;
  category: string;
  category_label: string;
  unit: string;
  quantity: number;
  quantity_label: string;
  note: string;
  status: RequestStatus;
  status_label: string;
  closed_automatically: boolean;
  decision_note: string;
  created_at: string;
  decided_at: string | null;
  completed_at: string | null;
  charity: Party;
  donor: Party;
  donation: {
    status: DonationStatus;
    status_label: string;
    available_quantity: number;
    expiry_date: string;
    days_until_expiry: number;
  } | null;
  actions: { can_approve: boolean; can_reject: boolean; can_complete: boolean };
}

export interface RequestDetail extends FoodRequest {
  timeline: TimelineEvent[];
  pickup_address: string | null;
  donor_contact: Contact | null;
  charity_contact: Contact | null;
}

export interface AutoClosed {
  id: string;
  charity_name: string;
  quantity_label: string;
  reason: string;
}

export interface RequestActionResult {
  request: RequestDetail;
  auto_closed: AutoClosed[];
}

export interface DonationActionResult {
  donation: DonationDetail;
  auto_closed: AutoClosed[];
}

export interface CharityDonationView {
  donation: DonationDetail;
  my_requests: FoodRequest[];
  can_request: boolean;
}

export interface UserActivity {
  user: User;
  donations: Donation[];
  requests: FoodRequest[];
}

export interface Count {
  value: string;
  label: string;
  count: number;
}

export interface Quantity {
  unit: string;
  label: string;
  amount: number;
  formatted: string;
}

export interface UnitTotals {
  unit: string;
  label: string;
  listed: number;
  allocated: number;
  delivered: number;
  available: number;
  expired: number;
}

export interface Overview {
  total_users: number;
  total_donations: number;
  total_requests: number;
  users_by_role: Count[];
  donations_by_status: Count[];
  requests_by_status: Count[];
}

export interface Activity {
  at: string;
  action: string;
  message: string;
  subject_type: 'donation' | 'request';
  subject_id: string;
  subject_label: string;
}

export interface DonorDashboard {
  role: 'donor';
  total_donations: number;
  active_donations: number;
  pending_requests: number;
  awaiting_handover: number;
  completed_handovers: number;
  status_counts: Count[];
  delivered: Quantity[];
  expiring_soon: Donation[];
  recent_requests: FoodRequest[];
}

export interface CharityDashboard {
  role: 'charity';
  open_donations: number;
  request_counts: Count[];
  received: Quantity[];
  recommended: Donation[];
  recent_requests: FoodRequest[];
}

export interface AdminDashboard {
  role: 'administrator';
  overview: Overview;
  awaiting_review: FoodRequest[];
  awaiting_handover: FoodRequest[];
  expiring_soon: Donation[];
  recent_activity: Activity[];
  unit_totals: UnitTotals[];
}

export interface CategoryStat {
  category: string;
  label: string;
  donations: number;
  requests: number;
  completed_requests: number;
}

export interface WeeklyActivity {
  week_start: string;
  donations: number;
  requests: number;
  completed: number;
}

export interface Leader {
  user_id: string;
  name: string;
  city: string;
  activity_count: number;
  handover_count: number;
  delivered: Quantity[];
}

export interface Analytics {
  generated_at: string;
  overview: Overview;
  unit_totals: UnitTotals[];
  categories: CategoryStat[];
  weekly: WeeklyActivity[];
  performance: {
    total: number;
    pending: number;
    approved: number;
    completed: number;
    rejected_by_admin: number;
    closed_automatically: number;
    approval_rate: number | null;
    average_decision_hours: number | null;
    average_handover_hours: number | null;
  };
  top_donors: Leader[];
  top_charities: Leader[];
}

export interface PublicImpact {
  meals_delivered: number;
  kilograms_delivered: number;
  litres_delivered: number;
  items_delivered: number;
  handovers_completed: number;
  donations_listed: number;
  open_donations: number;
  donors: number;
  charities: number;
  cities: number;
}

export interface PublicDonation {
  id: string;
  food_name: string;
  category_label: string;
  available_label: string;
  donor_type_label: string;
  city: string;
  expiry_date: string;
  days_until_expiry: number;
  listed_at: string;
}

export interface DemoAccount {
  role: Role;
  role_label: string;
  name: string;
  email: string;
  password: string;
}

export interface AppConfig {
  app_name: string;
  version: string;
  demo_mode: boolean;
  demo_accounts: DemoAccount[];
  categories: Choice[];
  units: Choice[];
  donor_types: Choice[];
  donation_statuses: Choice[];
  request_statuses: Choice[];
  limits: Record<string, number>;
}
