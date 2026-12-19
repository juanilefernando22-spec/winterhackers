const TOKEN_KEY_ORG = 'wedwise_org_token';
const TOKEN_KEY_GUEST = 'wedwise_guest_token';

export function getOrganiserToken(): string | null {
  return localStorage.getItem(TOKEN_KEY_ORG);
}
export function setOrganiserToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY_ORG, token);
  else localStorage.removeItem(TOKEN_KEY_ORG);
}

export function getGuestToken(): string | null {
  return localStorage.getItem(TOKEN_KEY_GUEST);
}
export function setGuestToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY_GUEST, token);
  else localStorage.removeItem(TOKEN_KEY_GUEST);
}

export class ApiError extends Error {
  status: number;
  detail: any;
  constructor(message: string, status: number, detail?: any) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  authScope: 'organiser' | 'guest' | 'none' = 'organiser',
): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> | undefined),
  };

  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const token =
    authScope === 'organiser'
      ? getOrganiserToken()
      : authScope === 'guest'
        ? getGuestToken()
        : null;
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(path, { ...options, headers });
  const text = await res.text();
  let data: any = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }

  if (!res.ok) {
    const msg =
      (data && typeof data.detail === 'string' && data.detail) ||
      (data && data.detail && typeof data.detail.message === 'string' && data.detail.message) ||
      `Request failed (${res.status})`;
    throw new ApiError(msg, res.status, data?.detail);
  }
  return data as T;
}

export const api = {
  // Public
  lookupWedding: (code: string) =>
    request<any>(`/api/auth/wedding-lookup/${encodeURIComponent(code)}`, {}, 'none'),
  organiserRegister: (body: any) =>
    request<any>('/api/auth/organiser/register', { method: 'POST', body: JSON.stringify(body) }, 'none'),
  organiserLogin: (body: any) =>
    request<any>('/api/auth/organiser/login', { method: 'POST', body: JSON.stringify(body) }, 'none'),
  guestRegister: (body: any) =>
    request<any>('/api/auth/guest/register', { method: 'POST', body: JSON.stringify(body) }, 'none'),
  guestLogin: (body: any) =>
    request<any>('/api/auth/guest/login', { method: 'POST', body: JSON.stringify(body) }, 'none'),

  // Organiser session
  organiserMe: () => request<any>('/api/auth/organiser/me', {}, 'organiser'),
  getWeddingDetails: () => request<any>('/api/wedding/details'),
  updateWeddingDetails: (body: any) =>
    request<any>('/api/wedding/details', { method: 'PUT', body: JSON.stringify(body) }),
  getDashboard: (section: string) =>
    request<any>(`/api/wedding/dashboard?event_section=${section}`),

  // Guests
  listGuests: (params: Record<string, string>) => {
    const qs = new URLSearchParams(params).toString();
    return request<any[]>(`/api/guests?${qs}`);
  },
  getGuestDetail: (id: number, section = 'RECEPTION') =>
    request<any>(`/api/guests/${id}?event_section=${section}`),
  addWalkInGuest: (body: any) =>
    request<any>('/api/guests/walk-in', { method: 'POST', body: JSON.stringify(body) }),
  updateGuest: (id: number, body: any) =>
    request<any>(`/api/guests/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  togglePriority: (id: number, is_priority: boolean, priority_reason = '') =>
    request<any>(`/api/guests/${id}/priority`, {
      method: 'PATCH',
      body: JSON.stringify({ is_priority, priority_reason }),
    }),
  deleteGuest: (id: number) => request<any>(`/api/guests/${id}`, { method: 'DELETE' }),

  // Tables
  listTables: (section: string) => request<any[]>(`/api/tables?event_section=${section}`),
  createTable: (body: any) => request<any>('/api/tables', { method: 'POST', body: JSON.stringify(body) }),
  updateTable: (id: number, body: any) =>
    request<any>(`/api/tables/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  updateTableCondition: (id: number, body: any) =>
    request<any>(`/api/tables/${id}/condition`, { method: 'POST', body: JSON.stringify(body) }),
  listDamageReports: (section?: string) =>
    request<any[]>(`/api/tables/damage-reports${section ? `?event_section=${section}` : ''}`),
  approveReassignment: (tableId: number, section: string) =>
    request<any>(`/api/tables/${tableId}/approve-reassignment`, {
      method: 'POST',
      body: JSON.stringify({ event_section: section }),
    }),
  deleteTable: (id: number) => request<any>(`/api/tables/${id}`, { method: 'DELETE' }),

  // AI Seating & Overflow
  runAllocation: (section: string, preserve_locked = true, include_active_emergency = true) =>
    request<any>('/api/seating/allocate', {
      method: 'POST',
      body: JSON.stringify({ event_section: section, preserve_locked, include_active_emergency }),
    }),
  manualAssign: (body: any) =>
    request<any>('/api/seating/manual-assign', { method: 'POST', body: JSON.stringify(body) }),
  moveGuest: (body: any) =>
    request<any>('/api/seating/move-guest', { method: 'POST', body: JSON.stringify(body) }),
  getEmergencyStatus: (section: string) =>
    request<any>(`/api/seating/emergency-status?event_section=${section}`),
  decideEmergency: (id: number, decision: 'APPROVED' | 'REJECTED') =>
    request<any>(`/api/seating/emergency-suggestions/${id}/decide`, {
      method: 'POST',
      body: JSON.stringify({ decision }),
    }),
  toggleEmergencyTable: (tableId: number, activate: boolean) =>
    request<any>(`/api/seating/emergency-tables/${tableId}/toggle?activate=${activate}`, {
      method: 'POST',
    }),
  getAuditLogs: (limit = 40) => request<any[]>(`/api/seating/audit-logs?limit=${limit}`),

  // Check-in
  searchCheckIn: (q: string, section = 'RECEPTION') =>
    request<any[]>(`/api/checkin/search?q=${encodeURIComponent(q)}&event_section=${section}`),
  checkInQR: (qr_data: string, section = 'RECEPTION', actual_arrived_count?: number) =>
    request<any>('/api/checkin/qr', {
      method: 'POST',
      body: JSON.stringify({ qr_data, event_section: section, actual_arrived_count }),
    }),
  checkInManual: (guest_id: number, section = 'RECEPTION', actual_arrived_count?: number) =>
    request<any>('/api/checkin/manual', {
      method: 'POST',
      body: JSON.stringify({ guest_id, event_section: section, actual_arrived_count }),
    }),
  recentCheckIns: (section = 'RECEPTION') =>
    request<any[]>(`/api/checkin/recent?event_section=${section}`),

  // Announcements
  listAnnouncements: (section?: string) =>
    request<any[]>(`/api/wedding/announcements${section ? `?event_section=${section}` : ''}`),
  createAnnouncement: (body: any) =>
    request<any>('/api/wedding/announcements', { method: 'POST', body: JSON.stringify(body) }),
  deleteAnnouncement: (id: number) =>
    request<any>(`/api/wedding/announcements/${id}`, { method: 'DELETE' }),

  // Gifts
  listGifts: () => request<{ gift_intro_note: string; items: any[] }>('/api/gifts'),
  createGift: (formData: FormData) =>
    request<any>('/api/gifts', { method: 'POST', body: formData }),
  updateGift: (id: number, body: any) =>
    request<any>(`/api/gifts/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteGift: (id: number) => request<any>(`/api/gifts/${id}`, { method: 'DELETE' }),
  publicGifts: (code: string) => request<any>(`/api/gifts/public/${encodeURIComponent(code)}`, {}, 'none'),

  // Guest Portal (strictly isolated)
  guestPortal: () => request<any>('/api/auth/guest/portal', {}, 'guest'),
};
