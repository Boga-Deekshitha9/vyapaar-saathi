
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

const TOKEN_KEY = 'vyapaar_saathi_access_token';
const BUSINESS_KEY = 'vyapaar_saathi_active_business';
const DEMO_SESSION_KEY = 'vyapaar_saathi_demo_session';

let authenticatedBusiness: Business | null = null;
let sessionRedirecting = false;
const authenticatedBusinessListeners = new Set<
  (business: Business | null) => void
>();

export interface AuthUser {
  id: number;
  full_name: string;
  email: string;
  phone: string | null;
  is_active: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user_id: number;
  user: AuthUser;
}

export interface Business {
  id: number;
  business_name: string;
  business_type: string;
  description: string | null;
  contact_name: string | null;
  phone: string | null;
  email: string | null;
  address: string | null;
  city: string | null;
  state: string | null;
  pincode: string | null;
  preferred_language: string;
  currency: string;
  is_active: boolean;
  owner_id: number;
  created_at: string;
}

export class SessionExpiredError extends Error {
  constructor() {
    super('Your session has expired. Please sign in again.');
    this.name = 'SessionExpiredError';
  }
}

function publishAuthenticatedBusiness(business: Business | null): void {
  authenticatedBusiness = business;
  authenticatedBusinessListeners.forEach((listener) => listener(business));
}

export function subscribeToAuthenticatedBusiness(
  listener: (business: Business | null) => void
): () => void {
  authenticatedBusinessListeners.add(listener);
  listener(authenticatedBusiness);
  return () => {
    authenticatedBusinessListeners.delete(listener);
  };
}

export function handleUnauthorized(): SessionExpiredError {
  clearAuth();
  if (typeof window !== 'undefined' && !sessionRedirecting) {
    sessionRedirecting = true;
    if (window.location.pathname !== '/login') {
      window.location.replace('/login');
    }
  }
  return new SessionExpiredError();
}

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
  phone?: string;
}

export interface BusinessPayload {
  business_name: string;
  business_type: string;
  description?: string;
  contact_name?: string;
  phone: string;
  email?: string;
  address?: string;
  city?: string;
  state?: string;
  pincode?: string;
  preferred_language: 'en' | 'hi' | 'te';
  currency: string;
}

async function parseResponse<T>(response: Response): Promise<T> {
  const data = await response.json().catch(() => null);

  if (!response.ok) {
    let message = 'Something went wrong. Please try again.';

    if (typeof data?.detail === 'string') {
      message = data.detail;
    } else if (Array.isArray(data?.detail)) {
      message = data.detail
        .map((item: { msg?: string }) => item.msg || 'Invalid input')
        .join(', ');
    }

    throw new Error(message);
  }

  return data as T;
}

export function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function saveToken(token: string, isDemo = false): void {
  localStorage.setItem(TOKEN_KEY, token);
  if (isDemo) {
    localStorage.setItem(DEMO_SESSION_KEY, 'true');
  } else {
    localStorage.removeItem(DEMO_SESSION_KEY);
  }
  sessionRedirecting = false;
  publishAuthenticatedBusiness(null);
}

export function hasDemoSession(): boolean {
  return typeof window !== 'undefined' &&
    localStorage.getItem(DEMO_SESSION_KEY) === 'true';
}

export function clearAuth(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(BUSINESS_KEY);
  localStorage.removeItem(DEMO_SESSION_KEY);
  publishAuthenticatedBusiness(null);
}

export async function logoutUser(): Promise<void> {
  try {
    await authenticatedFetch('/auth/logout', { method: 'POST' });
  } finally {
    clearAuth();
  }
}

export function saveActiveBusiness(business: Business): void {
  localStorage.setItem(BUSINESS_KEY, JSON.stringify(business));
  publishAuthenticatedBusiness(business);
}

export function getActiveBusiness(): Business | null {
  if (typeof window === 'undefined') return null;

  const value = localStorage.getItem(BUSINESS_KEY);
  if (!value) return null;

  try {
    return JSON.parse(value) as Business;
  } catch {
    localStorage.removeItem(BUSINESS_KEY);
    return null;
  }
}

export async function registerUser(
  payload: RegisterPayload
): Promise<AuthUser> {
  try {
    const response = await fetch(`${API_BASE_URL}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return await parseResponse<AuthUser>(response);
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error(
        `Cannot reach the backend at ${API_BASE_URL}. Confirm FastAPI is running and CORS allows this frontend origin.`
      );
    }
    throw error;
  }
}

export async function loginUser(
  email: string,
  password: string
): Promise<AuthResponse> {
  const response = await fetch(`${API_BASE_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });

  const data = await parseResponse<AuthResponse>(response);
  saveToken(data.access_token);

  return data;
}

export async function startDemoSession(): Promise<AuthResponse> {
  const response = await fetch(`${API_BASE_URL}/auth/demo`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
  });
  const data = await parseResponse<AuthResponse>(response);
  saveToken(data.access_token, true);
  return data;
}

export async function getCurrentUser(): Promise<AuthUser> {
  const response = await authenticatedFetch('/auth/me');
  return parseResponse<AuthUser>(response);
}

export async function getMyBusinesses(): Promise<Business[]> {
  const response = await authenticatedFetch('/businesses/');
  return parseResponse<Business[]>(response);
}

export async function createMyBusiness(
  payload: BusinessPayload
): Promise<Business> {
  const response = await authenticatedFetch('/businesses/', {
    method: 'POST',
    body: JSON.stringify(payload),
  });

  const business = await parseResponse<Business>(response);
  saveActiveBusiness(business);

  return business;
}

export async function authenticatedFetch(
  path: string,
  options: RequestInit = {}
): Promise<Response> {
  const token = getToken();

  if (!token) {
    throw handleUnauthorized();
  }

  const headers = new Headers(options.headers);
  headers.set('Authorization', `Bearer ${token}`);

  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });
  if (response.status === 401) {
    throw handleUnauthorized();
  }
  return response;
}
