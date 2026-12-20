import type {
  AllocationReport,
  AnnouncementItem,
  AuditItem,
  BedrockAdvice,
  DamageAlert,
  EmergencyRequest,
  EventType,
  FloorTable,
  GiftItem,
  GuestRecord,
  HealthResponse,
  OrganiserUser,
  Role,
  SeatingStats,
  TableCondition,
  UnassignedGuest,
  Wedding,
} from "../types";

// Central API Configuration — points to AWS App Runner HTTPS URL in production via VITE_API_BASE_URL.
// Never hardcode localhost URLs in production builds.
const configuredBase = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/$/, "");
export const API_BASE_URL =
  configuredBase || (import.meta.env.DEV ? "http://127.0.0.1:8080" : "");

// Session tokens kept strictly in sessionStorage (NOT used as the main database).
const TOKEN_KEY = "wedwise_auth_id_token";
const ACCESS_TOKEN_KEY = "wedwise_auth_access_token";

export function getStoredToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredTokens(idToken: string | null, accessToken?: string | null): void {
  try {
    if (idToken) sessionStorage.setItem(TOKEN_KEY, idToken);
    else sessionStorage.removeItem(TOKEN_KEY);
    if (accessToken) sessionStorage.setItem(ACCESS_TOKEN_KEY, accessToken);
    else sessionStorage.removeItem(ACCESS_TOKEN_KEY);
  } catch {
    /* ignore storage restrictions */
  }
}

export function getStoredAccessToken(): string | null {
  try {
    return sessionStorage.getItem(ACCESS_TOKEN_KEY);
  } catch {
    return null;
  }
}

export class ApiError extends Error {
  status: number;
  data: unknown;

  constructor(message: string, status: number, data?: unknown) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  if (!API_BASE_URL && !import.meta.env.DEV) {
    throw new ApiError(
      "VITE_API_BASE_URL is not configured. Set it in AWS Amplify Environment Variables.",
      503
    );
  }
  const token = getStoredToken();
  const headers: Record<string, string> = {
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...((options.headers as Record<string, string>) || {}),
  };

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  const ct = res.headers.get("content-type") || "";
  const data = ct.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) {
    const obj = data && typeof data === "object" ? (data as Record<string, unknown>) : null;
    const detail = obj?.detail;
    let msg = `Request failed (${res.status})`;
    if (typeof detail === "string") msg = detail;
    else if (detail && typeof detail === "object" && "error" in detail) {
      msg = String((detail as Record<string, unknown>).error);
    } else if (typeof obj?.error === "string") {
      msg = obj.error;
    } else if (Array.isArray(detail) && detail[0]?.msg) {
      msg = String(detail[0].msg);
    }
    throw new ApiError(msg, res.status, data);
  }
  return data as T;
}

export async function fetchAuthorizedBlobUrl(path: string): Promise<string> {
  const token = getStoredToken();
  const res = await fetch(`${API_BASE_URL}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) throw new ApiError(`Failed to load protected asset (${res.status})`, res.status);
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export async function downloadAuthorizedFile(path: string, filename: string): Promise<void> {
  const url = await fetchAuthorizedBlobUrl(path);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const api = {
  health: () => request<HealthResponse>("/health"),

  validateWeddingCode: (code: string) =>
    request<{ valid: boolean; wedding: Wedding }>(
      `/api/weddings/validate-code?code=${encodeURIComponent(code)}`
    ),

  // Authentication
  organiserRegister: (payload: Record<string, unknown>) =>
    request<{
      role: "organiser";
      auth_provider: string;
      user: OrganiserUser;
      wedding: Wedding | null;
      tokens: { id_token: string; access_token?: string };
    }>("/auth/organiser/register", { method: "POST", body: JSON.stringify(payload) }),

  guestRegister: (payload: Record<string, unknown>) =>
    request<{
      role: "guest";
      auth_provider: string;
      guest: GuestRecord;
      wedding: Wedding;
      tokens: { id_token: string; access_token?: string };
    }>("/auth/guest/register", { method: "POST", body: JSON.stringify(payload) }),

  login: (payload: {
    role: Role;
    email?: string;
    identifier?: string;
    wedding_code?: string;
    password: string;
  }) =>
    request<{
      role: Role;
      auth_provider: string;
      user: OrganiserUser | GuestRecord;
      wedding: Wedding | null;
      weddings?: Wedding[];
      tokens: { id_token: string; access_token?: string };
    }>("/auth/login", { method: "POST", body: JSON.stringify(payload) }),

  logout: () => {
    const access = getStoredAccessToken();
    return request<{ ok: boolean }>("/auth/logout", {
      method: "POST",
      headers: access ? { "X-Cognito-Access-Token": access } : {},
    });
  },

  me: () =>
    request<{
      authenticated: boolean;
      role: Role;
      auth_provider: string;
      user: OrganiserUser | GuestRecord;
      wedding: Wedding | null;
      weddings?: Wedding[];
    }>("/auth/me"),

  // Weddings
  createWedding: (payload: Record<string, unknown>) =>
    request<{ wedding: Wedding }>("/api/weddings", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listWeddings: () => request<{ weddings: Wedding[] }>("/api/weddings"),

  getWedding: (weddingId: number, eventType: EventType = "reception") =>
    request<{
      wedding: Wedding;
      stats?: SeatingStats;
      reception_stats?: SeatingStats;
      marriage_stats?: SeatingStats;
      audit?: AuditItem[];
      announcements: AnnouncementItem[];
    }>(`/api/weddings/${weddingId}?event_type=${eventType}`),

  updateWedding: (weddingId: number, payload: Record<string, unknown>) =>
    request<{ wedding: Wedding }>(`/api/weddings/${weddingId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // Guests
  listGuests: (weddingId: number, params: Record<string, string> = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request<{ guests: GuestRecord[]; stats: SeatingStats }>(
      `/api/weddings/${weddingId}/guests${qs ? `?${qs}` : ""}`
    );
  },

  getGuest: (guestId: number) =>
    request<{ guest: GuestRecord; wedding: Wedding }>(`/api/guests/${guestId}`),

  updateGuest: (guestId: number, payload: Record<string, unknown>) =>
    request<{ guest: GuestRecord }>(`/api/guests/${guestId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  addWalkIn: (weddingId: number, payload: Record<string, unknown>) =>
    request<{ ok: boolean; registration_id: string; allocation: AllocationReport }>(
      `/api/weddings/${weddingId}/walk-in`,
      { method: "POST", body: JSON.stringify(payload) }
    ),

  exportGuestsCsv: (weddingId: number) =>
    downloadAuthorizedFile(`/api/weddings/${weddingId}/export-guests`, "wedwise-guests.csv"),

  // Seating & Bedrock AI
  getSeating: (weddingId: number, eventType: EventType = "reception") =>
    request<{
      event_type: EventType;
      tables: FloorTable[];
      unassigned_guests: UnassignedGuest[];
      stats: SeatingStats;
    }>(`/api/weddings/${weddingId}/seating?event_type=${eventType}`),

  allocateSeating: (weddingId: number, eventType: EventType, preserveExisting = true) =>
    request<AllocationReport>(`/api/weddings/${weddingId}/allocate-seating`, {
      method: "POST",
      body: JSON.stringify({ event_type: eventType, preserve_existing: preserveExisting }),
    }),

  recalculateSeating: (weddingId: number, eventType: EventType) =>
    request<AllocationReport>(`/api/weddings/${weddingId}/recalculate-seating`, {
      method: "POST",
      body: JSON.stringify({ event_type: eventType, preserve_existing: false }),
    }),

  moveGuest: (weddingId: number, eventType: EventType, guestId: number, targetTableId: number) =>
    request<{ ok: boolean; table_code: string; seats: number[] }>(
      `/api/weddings/${weddingId}/move-guest`,
      {
        method: "POST",
        body: JSON.stringify({
          event_type: eventType,
          guest_id: guestId,
          target_table_id: targetTableId,
        }),
      }
    ),

  getBedrockAdvice: (
    weddingId: number,
    focus: "seating" | "gifts" | "emergency" | "damage",
    eventType: EventType = "reception",
    question = ""
  ) =>
    request<BedrockAdvice>(`/api/weddings/${weddingId}/ai-recommendations`, {
      method: "POST",
      body: JSON.stringify({ focus, event_type: eventType, question }),
    }),

  // QR Check-in
  checkinSearch: (weddingId: number, q: string, eventType: EventType = "reception") =>
    request<{ results: GuestRecord[] }>(
      `/api/weddings/${weddingId}/checkin/search?q=${encodeURIComponent(q)}&event_type=${eventType}`
    ),

  checkinScan: (eventType: EventType, qrPayload: string) =>
    request<{ ok: boolean; guest: GuestRecord; assignment: { summary: string } }>(
      "/api/checkin/scan",
      { method: "POST", body: JSON.stringify({ event_type: eventType, qr_payload: qrPayload }) }
    ),

  checkinManual: (eventType: EventType, guestId?: number, registrationId?: string) =>
    request<{ ok: boolean; guest: GuestRecord; assignment: { summary: string } }>(
      "/api/checkin/manual",
      {
        method: "POST",
        body: JSON.stringify({
          event_type: eventType,
          ...(guestId ? { guest_id: guestId } : {}),
          ...(registrationId ? { registration_id: registrationId } : {}),
        }),
      }
    ),

  // Tables, Emergencies, Damage
  createTable: (payload: Record<string, unknown>) =>
    request<{ table: Record<string, unknown> }>("/api/tables", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateTableStatus: (tableId: number, conditionStatus: TableCondition, conditionNote: string) =>
    request<{ ok: boolean; condition_status: TableCondition; alert: DamageAlert | null }>(
      `/api/tables/${tableId}/status`,
      {
        method: "PUT",
        body: JSON.stringify({ condition_status: conditionStatus, condition_note: conditionNote }),
      }
    ),

  getEmergencies: (weddingId: number, eventType: EventType = "reception") =>
    request<{
      event_type: EventType;
      stats: SeatingStats;
      emergency_tables: Array<{
        id: number;
        table_code: string;
        label: string;
        capacity: number;
        emergency_approved: boolean;
        condition_note: string;
      }>;
      requests: EmergencyRequest[];
    }>(`/api/weddings/${weddingId}/emergencies?event_type=${eventType}`),

  getDamageAlerts: (weddingId: number, eventType: EventType = "reception") =>
    request<{
      event_type: EventType;
      alerts: DamageAlert[];
      tables: Array<{
        id: number;
        table_code: string;
        label: string;
        capacity: number;
        condition_status: TableCondition;
        condition_note: string;
      }>;
    }>(`/api/weddings/${weddingId}/damage-alerts?event_type=${eventType}`),

  emergencySeating: (weddingId: number, payload: Record<string, unknown>) =>
    request<{ ok: boolean; decision?: string; moved_seats?: number; allocation?: AllocationReport }>(
      `/api/weddings/${weddingId}/emergency-seating`,
      { method: "POST", body: JSON.stringify(payload) }
    ),

  // Gifts (S3 presigned uploads)
  getGifts: (weddingId: number) =>
    request<{
      gift_notes: string;
      categories: string[];
      s3_configured: boolean;
      gifts: GiftItem[];
    }>(`/api/weddings/${weddingId}/gifts`),

  presignGiftUpload: (
    weddingId: number,
    filename: string,
    contentType: string,
    fileSizeBytes: number
  ) =>
    request<{ upload_url: string; s3_key: string; content_type: string; expires_in: number }>(
      `/api/weddings/${weddingId}/gifts/presign-upload`,
      {
        method: "POST",
        body: JSON.stringify({
          filename,
          content_type: contentType,
          file_size_bytes: fileSizeBytes,
        }),
      }
    ),

  createGift: (weddingId: number, payload: Record<string, unknown>) =>
    request<{ gift: GiftItem }>(`/api/weddings/${weddingId}/gifts`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateGift: (giftId: number, payload: Record<string, unknown>) =>
    request<{ gift: GiftItem }>(`/api/gifts/${giftId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteGift: (giftId: number) =>
    request<{ ok: boolean }>(`/api/gifts/${giftId}`, { method: "DELETE" }),

  // Announcements
  getAnnouncements: (weddingId: number) =>
    request<{ announcements: AnnouncementItem[] }>(`/api/weddings/${weddingId}/announcements`),

  createAnnouncement: (weddingId: number, payload: Record<string, unknown>) =>
    request<{ announcement: AnnouncementItem }>(`/api/weddings/${weddingId}/announcements`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteAnnouncement: (annId: number) =>
    request<{ ok: boolean }>(`/api/announcements/${annId}`, { method: "DELETE" }),
};
