/**
 * Vyapaar Saathi — Real Backend API Client
 * All calls go to FastAPI at NEXT_PUBLIC_API_URL (default http://localhost:8000/api/v1).
 */

import {
  authenticatedFetch,
  getToken,
  handleUnauthorized,
} from './auth';

export const API_V1 = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

// ─── Utility ──────────────────────────────────────────────────────────────────

async function parseJSON<T>(res: Response): Promise<T> {
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    if (typeof data?.detail === 'string') msg = data.detail;
    else if (Array.isArray(data?.detail))
      msg = data.detail.map((d: { msg?: string }) => d.msg || 'Invalid input').join(', ');
    throw new Error(msg);
  }
  return data as T;
}

async function apiGet<T>(path: string): Promise<T> {
  const res = await authenticatedFetch(path);
  return parseJSON<T>(res);
}

async function apiPost<T>(path: string, body: unknown): Promise<T> {
  const res = await authenticatedFetch(path, {
    method: 'POST',
    body: JSON.stringify(body),
  });
  return parseJSON<T>(res);
}

async function apiPatch<T>(path: string, body: unknown): Promise<T> {
  const res = await authenticatedFetch(path, {
    method: 'PATCH',
    body: JSON.stringify(body),
  });
  return parseJSON<T>(res);
}

async function apiDelete<T>(path: string): Promise<T> {
  const res = await authenticatedFetch(path, { method: 'DELETE' });
  return parseJSON<T>(res);
}

// ─── Health ───────────────────────────────────────────────────────────────────

export async function checkBackendHealth(): Promise<{ reachable: boolean; status?: string }> {
  try {
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), 3000);
    const base = API_V1.replace('/api/v1', '');
    const res = await fetch(`${base}/health`, { signal: ctrl.signal });
    clearTimeout(t);
    if (!res.ok) return { reachable: false };
    const data = await res.json();
    return { reachable: true, status: data.status };
  } catch {
    return { reachable: false };
  }
}

// ─── Product types ────────────────────────────────────────────────────────────

export interface ApiProduct {
  id: number;
  business_id: number;
  product_name: string;
  description: string | null;
  category: string | null;
  sku: string | null;
  purchase_price: string;
  selling_price: string;
  current_stock: string;
  low_stock_threshold: string;
  unit: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ApiProductListResponse {
  items: ApiProduct[];
  total: number;
  skip: number;
  limit: number;
}

export interface ApiProductCreate {
  product_name: string;
  description?: string;
  category?: string;
  sku?: string;
  unit?: string;
  purchase_price: number;
  selling_price: number;
  current_stock?: number;
  low_stock_threshold?: number;
}

// ─── Product API ──────────────────────────────────────────────────────────────

export function getProducts(
  businessId: number,
  params?: { skip?: number; limit?: number; search?: string; category?: string; active_only?: boolean }
): Promise<ApiProductListResponse> {
  const q = new URLSearchParams({ skip: '0', limit: '200' });
  if (params?.search) q.set('search', params.search);
  if (params?.category) q.set('category', params.category);
  if (params?.active_only !== undefined) q.set('active_only', String(params.active_only));
  return apiGet(`/businesses/${businessId}/products/?${q}`);
}

export function createProduct(businessId: number, payload: ApiProductCreate): Promise<ApiProduct> {
  return apiPost(`/businesses/${businessId}/products/`, payload);
}

export function updateProduct(
  businessId: number, productId: number, payload: Partial<ApiProductCreate>
): Promise<ApiProduct> {
  return apiPatch(`/businesses/${businessId}/products/${productId}`, payload);
}

export function deactivateProduct(
  businessId: number, productId: number
): Promise<{ message: string }> {
  return apiDelete(`/businesses/${businessId}/products/${productId}`);
}

// ─── Inventory / Stock Movement ────────────────────────────────────────────────

export interface StockOperationResult {
  product: ApiProduct;
  movement: {
    id: number;
    movement_type: string;
    quantity_change: string;
    quantity_before: string;
    quantity_after: string;
    notes: string | null;
    created_at: string;
  };
}

export interface LowStockItem {
  product_id: number;
  product_name: string;
  current_stock: string;
  low_stock_threshold: string;
  unit: string;
  category: string | null;
}

export function stockIn(
  businessId: number, productId: number,
  payload: { quantity: number; notes?: string; reference_type?: string }
): Promise<StockOperationResult> {
  return apiPost(`/businesses/${businessId}/products/${productId}/stock/in`, payload);
}

export function stockOut(
  businessId: number, productId: number,
  payload: { quantity: number; notes?: string }
): Promise<StockOperationResult> {
  return apiPost(`/businesses/${businessId}/products/${productId}/stock/out`, payload);
}

export function stockAdjust(
  businessId: number, productId: number,
  payload: { new_quantity: number; notes?: string }
): Promise<StockOperationResult> {
  return apiPost(`/businesses/${businessId}/products/${productId}/stock/adjust`, payload);
}

export function getStockMovements(
  businessId: number, productId: number,
  params?: { skip?: number; limit?: number }
): Promise<{ items: unknown[]; total: number }> {
  const q = new URLSearchParams({ skip: '0', limit: '50' });
  if (params?.skip !== undefined) q.set('skip', String(params.skip));
  if (params?.limit !== undefined) q.set('limit', String(params.limit));
  return apiGet(`/businesses/${businessId}/products/${productId}/movements?${q}`);
}

export function getLowStockProducts(businessId: number): Promise<LowStockItem[]> {
  return apiGet(`/businesses/${businessId}/inventory/low-stock`);
}

export function getInventorySummary(businessId: number): Promise<unknown> {
  return apiGet(`/businesses/${businessId}/inventory/summary`);
}

// ─── Sale types ───────────────────────────────────────────────────────────────

export interface ApiSaleItemCreate {
  product_id: number;
  quantity: number;
  unit_selling_price?: number;
  discount_amount?: number;
  tax_amount?: number;
}

export interface ApiSaleCreate {
  customer_id?: number;
  items: ApiSaleItemCreate[];
  sale_date?: string;
  amount_paid?: number;
  payment_method?: string;
  payment_reference?: string;
  notes?: string;
  discount_amount?: number;
  tax_amount?: number;
}

export interface ApiSaleItem {
  id: number;
  sale_id: number;
  product_id: number;
  product_name_snapshot: string | null;
  unit_snapshot: string | null;
  quantity: string;
  unit_price: string;
  purchase_price_at_sale: string;
  discount_amount: string;
  tax_amount: string;
  line_total: string;
}

export interface ApiCustomerInSale {
  id: number;
  customer_name: string;
  phone: string | null;
  email: string | null;
}

export interface ApiPayment {
  id: number;
  sale_id?: number;
  amount: string;
  payment_method: string;
  payment_date: string;
  payment_reference: string | null;
  notes: string | null;
  created_at: string;
}

export interface ApiSale {
  id: number;
  business_id: number;
  customer_id: number | null;
  invoice_number: string;
  subtotal: string;
  discount_amount: string;
  tax_amount: string;
  total_amount: string;
  amount_paid: string;
  balance_due: string;
  payment_status: string;
  sale_status: string;
  notes: string | null;
  cancelled_at: string | null;
  cancellation_reason: string | null;
  sale_date: string;
  created_at: string;
  customer: ApiCustomerInSale | null;
  items: ApiSaleItem[];
  payments: ApiPayment[];
}

export interface ApiSaleListResponse {
  items: ApiSale[];
  total: number;
  skip: number;
  limit: number;
}

export interface ApiSalesSummary {
  total_sales: number;
  total_sales_revenue: string;
  total_amount_collected: string;
  total_pending_amount: string;
  total_discounts: string;
  total_tax_collected: string;
  total_cost_of_goods_sold: string;
  gross_profit: string;
}

// ─── Sales API ────────────────────────────────────────────────────────────────

export function getSales(
  businessId: number,
  params?: {
    skip?: number; limit?: number; date_from?: string; date_to?: string;
    customer_id?: number; payment_status?: string; invoice_search?: string;
  }
): Promise<ApiSaleListResponse> {
  const q = new URLSearchParams({
    skip: String(params?.skip ?? 0),
    limit: String(params?.limit ?? 50),
  });
  if (params?.date_from) q.set('date_from', params.date_from);
  if (params?.date_to) q.set('date_to', params.date_to);
  if (params?.customer_id) q.set('customer_id', String(params.customer_id));
  if (params?.payment_status) q.set('payment_status', params.payment_status);
  if (params?.invoice_search) q.set('invoice_search', params.invoice_search);
  return apiGet(`/businesses/${businessId}/sales/?${q}`);
}

export function createSale(businessId: number, payload: ApiSaleCreate): Promise<ApiSale> {
  return apiPost(`/businesses/${businessId}/sales/`, payload);
}

export function getSalesSummary(
  businessId: number,
  params?: { date_from?: string; date_to?: string }
): Promise<ApiSalesSummary> {
  const q = new URLSearchParams();
  if (params?.date_from) q.set('date_from', params.date_from);
  if (params?.date_to) q.set('date_to', params.date_to);
  const qs = q.toString();
  return apiGet(`/businesses/${businessId}/sales/summary${qs ? `?${qs}` : ''}`);
}

export function cancelSale(
  businessId: number, saleId: number, reason: string
): Promise<ApiSale> {
  return apiPost(`/businesses/${businessId}/sales/${saleId}/cancel`, { reason });
}

export function recordSalePayment(
  businessId: number, saleId: number,
  payload: { amount: number; payment_method: string; payment_reference?: string }
): Promise<ApiPayment> {
  return apiPost(`/businesses/${businessId}/sales/${saleId}/payments`, payload);
}

// ─── Customer types ───────────────────────────────────────────────────────────

export interface ApiCustomer {
  id: number;
  business_id: number;
  customer_name: string;
  phone: string | null;
  email: string | null;
  address: string | null;
  city: string | null;
  state: string | null;
  pincode: string | null;
  notes: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  // from CustomerListItem (may be present):
  total_completed_sales?: number;
  total_purchase_value?: string;
  total_outstanding_balance?: string;
}

export interface ApiCustomerListResponse {
  items: ApiCustomer[];
  total: number;
  skip: number;
  limit: number;
}

export interface ApiCustomerCreate {
  customer_name: string;
  phone?: string;
  email?: string;
  address?: string;
  city?: string;
  state?: string;
  pincode?: string;
  notes?: string;
}

// ─── Customer API ─────────────────────────────────────────────────────────────

export function getCustomers(
  businessId: number,
  params?: { skip?: number; limit?: number; search?: string; active_only?: boolean }
): Promise<ApiCustomerListResponse> {
  const q = new URLSearchParams({ skip: '0', limit: '200' });
  if (params?.search) q.set('search', params.search);
  if (params?.active_only !== undefined) q.set('active_only', String(params.active_only));
  return apiGet(`/businesses/${businessId}/customers/?${q}`);
}

export function createCustomer(
  businessId: number, payload: ApiCustomerCreate
): Promise<ApiCustomer> {
  return apiPost(`/businesses/${businessId}/customers/`, payload);
}

export function updateCustomer(
  businessId: number, customerId: number, payload: Partial<ApiCustomerCreate>
): Promise<ApiCustomer> {
  return apiPatch(`/businesses/${businessId}/customers/${customerId}`, payload);
}

export function getCustomerBalance(
  businessId: number, customerId: number
): Promise<unknown> {
  return apiGet(`/businesses/${businessId}/customers/${customerId}/balance`);
}

export function getCustomerPurchaseHistory(
  businessId: number, customerId: number
): Promise<unknown> {
  return apiGet(`/businesses/${businessId}/customers/${customerId}/purchase-history`);
}

export function getCustomerPaymentHistory(
  businessId: number, customerId: number
): Promise<unknown> {
  return apiGet(`/businesses/${businessId}/customers/${customerId}/payments`);
}

export function recordCustomerPayment(
  businessId: number, customerId: number,
  payload: { amount: number; payment_method: string; payment_reference?: string; notes?: string }
): Promise<unknown> {
  return apiPost(`/businesses/${businessId}/customers/${customerId}/payments`, payload);
}

// ─── Expense types ────────────────────────────────────────────────────────────

export interface ApiExpense {
  id: number;
  business_id: number;
  title: string | null;
  category: string;
  description: string | null;
  amount: string;
  expense_date: string;
  payment_method: string | null;
  vendor_name: string | null;
  notes: string | null;
  status: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ApiExpenseListResponse {
  items: ApiExpense[];
  total: number;
  skip: number;
  limit: number;
}

export interface ApiExpenseCreate {
  title: string;        // required by backend
  category: string;
  amount: number;
  description?: string;
  payment_method?: string;
  expense_date?: string;
  vendor_name?: string;
  notes?: string;
}

// ─── Expense API ──────────────────────────────────────────────────────────────

export function getExpenses(
  businessId: number,
  params?: { skip?: number; limit?: number; date_from?: string; date_to?: string; category?: string }
): Promise<ApiExpenseListResponse> {
  const q = new URLSearchParams({ skip: '0', limit: '200' });
  if (params?.date_from) q.set('date_from', params.date_from);
  if (params?.date_to) q.set('date_to', params.date_to);
  if (params?.category) q.set('category', params.category);
  return apiGet(`/businesses/${businessId}/expenses/?${q}`);
}

export function createExpense(
  businessId: number, payload: ApiExpenseCreate
): Promise<ApiExpense> {
  return apiPost(`/businesses/${businessId}/expenses/`, payload);
}

export function updateExpense(
  businessId: number, expenseId: number, payload: Partial<ApiExpenseCreate>
): Promise<ApiExpense> {
  return apiPatch(`/businesses/${businessId}/expenses/${expenseId}`, payload);
}

export function cancelExpense(
  businessId: number, expenseId: number, reason: string
): Promise<ApiExpense> {
  return apiPost(`/businesses/${businessId}/expenses/${expenseId}/cancel`, { reason });
}

// ─── Reports API ──────────────────────────────────────────────────────────────

export interface DashboardSalesInfo {
  total_completed_sales: string;
  completed_orders_count: number;
  total_sales_revenue: string;
  average_order_value: string;
  total_discounts: string;
  total_tax_collected: string;
}

export interface DashboardPaymentInfo {
  total_amount_collected: string;
  total_outstanding_customer_balances: string;
  unpaid_invoices_count: number;
  partially_paid_invoices_count: number;
  fully_paid_invoices_count: number;
}

export interface DashboardExpenseInfo {
  total_expenses: string;
  expenses_count: number;
  by_category: Array<{ category: string; count: number; total_amount: string }>;
}

export interface DashboardProfitInfo {
  cost_of_goods_sold: string;
  gross_profit: string;
  total_operating_expenses: string;
  estimated_operating_profit: string;
}

export interface DashboardInventoryInfo {
  total_active_products: number;
  low_stock_product_count: number;
  out_of_stock_product_count: number;
  total_inventory_purchase_value: string;
}

export interface DashboardCustomerInfo {
  total_active_customers: number;
  new_customers_in_period: number;
  repeat_customers: number;
  customers_with_outstanding_balances: number;
}

export interface ApiDashboardResponse {
  period_start: string;
  period_end: string;
  sales: DashboardSalesInfo;
  payments: DashboardPaymentInfo;
  expenses: DashboardExpenseInfo;
  profit: DashboardProfitInfo;
  inventory: DashboardInventoryInfo;
  customers: DashboardCustomerInfo;
}

export interface DashboardDateRange {
  start_date: string;
  end_date: string;
}

export function getDashboardReport(
  businessId: number,
  periodOrRange?: string | DashboardDateRange
): Promise<ApiDashboardResponse> {
  const q = new URLSearchParams();
  if (typeof periodOrRange === 'string') {
    q.set('period', periodOrRange);
  } else if (periodOrRange) {
    q.set('start_date', periodOrRange.start_date);
    q.set('end_date', periodOrRange.end_date);
  }
  const qs = q.toString();
  return apiGet(`/businesses/${businessId}/reports/dashboard${qs ? `?${qs}` : ''}`);
}

export function getFinancialReport(
  businessId: number, params?: { period?: string; start_date?: string; end_date?: string }
): Promise<unknown> {
  const q = new URLSearchParams();
  if (params?.period) q.set('period', params.period);
  if (params?.start_date) q.set('start_date', params.start_date);
  if (params?.end_date) q.set('end_date', params.end_date);
  const qs = q.toString();
  return apiGet(`/businesses/${businessId}/reports/financial${qs ? `?${qs}` : ''}`);
}

export function getSalesAnalytics(
  businessId: number, params?: { period?: string; start_date?: string; end_date?: string }
): Promise<unknown> {
  const q = new URLSearchParams();
  if (params?.period) q.set('period', params.period);
  if (params?.start_date) q.set('start_date', params.start_date);
  if (params?.end_date) q.set('end_date', params.end_date);
  const qs = q.toString();
  return apiGet(`/businesses/${businessId}/reports/sales${qs ? `?${qs}` : ''}`);
}

export function getExpenseAnalytics(
  businessId: number, params?: { period?: string; start_date?: string; end_date?: string }
): Promise<unknown> {
  const q = new URLSearchParams();
  if (params?.period) q.set('period', params.period);
  if (params?.start_date) q.set('start_date', params.start_date);
  if (params?.end_date) q.set('end_date', params.end_date);
  const qs = q.toString();
  return apiGet(`/businesses/${businessId}/reports/expenses${qs ? `?${qs}` : ''}`);
}

export function getInventoryAnalytics(businessId: number): Promise<unknown> {
  return apiGet(`/businesses/${businessId}/reports/inventory`);
}

// ─── Voice API ────────────────────────────────────────────────────────────────

export interface VoiceAssistantResponse {
  conversation_id: string;
  transcribed_text: string;
  detected_language: string;
  response_language: string;
  recognized_intent: string | null;
  assistant_response: string;
  requires_clarification: boolean;
  confirmation_pending: boolean;
  confirmation_id: string | null;
  pending_action_summary: Record<string, unknown> | null;
  action_executed: boolean;
  action_result: Record<string, unknown> | null;
  audio_base64: string | null;
  audio_content_type: string | null;
  tts_error: string | null;
  stage_timings_ms: Record<string, number>;
}

export interface VoiceTranscriptionResponse {
  text: string;
  detected_language: string;
  duration_seconds: number | null;
  metadata: Record<string, unknown>;
  stage_timings_ms: Record<string, number>;
}

function audioFilenameForType(type: string): string {
  if (type.includes('ogg')) return 'recording.ogg';
  if (type.includes('mp4')) return 'recording.mp4';
  if (type.includes('wav')) return 'recording.wav';
  if (type.includes('flac')) return 'recording.flac';
  if (type.includes('mpeg') || type.includes('mp3')) return 'recording.mp3';
  return 'recording.webm';
}

export function transcribeVoiceAudio(
  payload: {
    businessId: number;
    audioBlob: Blob;
    languageHint?: string | null;
  },
  onUploadComplete: () => void
): Promise<VoiceTranscriptionResponse> {
  const token = getToken();
  if (!token) return Promise.reject(handleUnauthorized());

  const form = new FormData();
  form.append('business_id', String(payload.businessId));
  form.append(
    'audio',
    payload.audioBlob,
    audioFilenameForType(payload.audioBlob.type)
  );
  if (payload.languageHint) form.append('language_hint', payload.languageHint);

  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open('POST', `${API_V1}/voice/transcribe`);
    request.setRequestHeader('Authorization', `Bearer ${token}`);
    request.timeout = 120_000;
    request.upload.addEventListener('load', onUploadComplete, { once: true });
    request.addEventListener('load', () => {
      if (request.status === 401) {
        reject(handleUnauthorized());
        return;
      }
      let data: { detail?: string } & Partial<VoiceTranscriptionResponse>;
      try {
        data = JSON.parse(request.responseText);
      } catch {
        reject(new Error(`HTTP ${request.status}: invalid server response`));
        return;
      }
      if (request.status < 200 || request.status >= 300) {
        reject(
          new Error(
            typeof data.detail === 'string'
              ? data.detail
              : `HTTP ${request.status}`
          )
        );
        return;
      }
      resolve(data as VoiceTranscriptionResponse);
    });
    request.addEventListener('error', () =>
      reject(new Error('Audio upload failed. Check your connection and retry.'))
    );
    request.addEventListener('timeout', () =>
      reject(new Error('Transcription timed out. Please retry the recording.'))
    );
    request.send(form);
  });
}

export async function sendVoiceAudio(payload: {
  businessId: number;
  audioBlob: Blob;
  conversationId?: string | null;
  languageHint?: string | null;
  idempotencyKey?: string | null;
}): Promise<VoiceAssistantResponse> {
  const token = getToken();
  if (!token) throw handleUnauthorized();

  const form = new FormData();
  form.append('business_id', String(payload.businessId));
  form.append(
    'audio',
    payload.audioBlob,
    audioFilenameForType(payload.audioBlob.type)
  );
  if (payload.conversationId) form.append('conversation_id', payload.conversationId);
  if (payload.languageHint) form.append('language_hint', payload.languageHint);
  if (payload.idempotencyKey) form.append('idempotency_key', payload.idempotencyKey);

  const res = await fetch(`${API_V1}/voice/process`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  if (res.status === 401) throw handleUnauthorized();
  return parseJSON<VoiceAssistantResponse>(res);
}

export function sendVoiceChat(payload: {
  businessId: number;
  message: string;
  conversationId?: string | null;
  language?: string | null;
  idempotencyKey?: string | null;
}): Promise<VoiceAssistantResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 90_000);
  return authenticatedFetch('/voice/chat', {
    method: 'POST',
    body: JSON.stringify({
      business_id: payload.businessId,
      message: payload.message,
      conversation_id: payload.conversationId || null,
      language: payload.language || null,
      idempotency_key: payload.idempotencyKey || null,
    }),
    signal: controller.signal,
  })
    .then((response) => parseJSON<VoiceAssistantResponse>(response))
    .catch((error: unknown) => {
      if (controller.signal.aborted) {
        throw new Error('Voice processing timed out. Please retry.');
      }
      throw error;
    })
    .finally(() => clearTimeout(timeout));
}

export function confirmVoiceAction(payload: {
  businessId: number;
  conversationId: string;
  confirmationId: string;
  confirmed: boolean;
  idempotencyKey?: string | null;
}): Promise<VoiceAssistantResponse> {
  return apiPost('/voice/confirm', {
    business_id: payload.businessId,
    conversation_id: payload.conversationId,
    confirmation_id: payload.confirmationId,
    confirmed: payload.confirmed,
    idempotency_key: payload.idempotencyKey || null,
  });
}

export function listVoiceConversations(businessId: number): Promise<unknown[]> {
  return apiGet(`/voice/conversations?business_id=${businessId}`);
}
