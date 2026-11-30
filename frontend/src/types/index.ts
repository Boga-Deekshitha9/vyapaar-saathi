export type LanguageCode = 'te' | 'hi' | 'en';

export type BusinessCategory =
  | 'saree'
  | 'boutique'
  | 'grocery'
  | 'jewellery'
  | 'tailoring'
  | 'handicrafts'
  | 'food'
  | 'other';

export interface BusinessProfile {
  id: string;
  name: string;
  category: BusinessCategory;
  ownerName: string;
  location: string;
  currency: 'INR';
  contactPhone: string;
  language: LanguageCode;
  gstNumber?: string;
}

export interface Product {
  id: string;
  name: string;
  sku: string;
  category: string;
  costPrice: number;
  sellingPrice: number;
  quantity: number;
  lowStockThreshold: number;
  unit: string;
  updatedAt: string;
}

export interface SaleItem {
  productId: string;
  productName: string;
  quantity: number;
  unitPrice: number;
  costPrice: number;
  subtotal: number;
}

export type PaymentMethod =
  | 'Cash'
  | 'UPI'
  | 'Credit'
  | 'Bank Transfer'
  | 'Card'
  | 'Other';

export interface Sale {
  id: string;
  date: string; // YYYY-MM-DD
  timeLabel: string;
  customerId?: string;
  customerName: string;
  items: SaleItem[];
  totalAmount: number;
  estimatedProfit: number;
  paymentMethod: PaymentMethod;
  paymentStatus: 'Paid' | 'Pending' | 'Partial';
  saleStatus?: 'Completed' | 'Cancelled';
  amountPaid?: number;
  balanceDue?: number;
  source: 'voice' | 'manual';
  notes?: string;
}

export type ExpenseCategory =
  | 'Stock purchase'
  | 'Transport'
  | 'Rent'
  | 'Electricity'
  | 'Packaging'
  | 'Marketing'
  | 'Other';

export interface Expense {
  id: string;
  date: string; // YYYY-MM-DD
  category: ExpenseCategory;
  amount: number;
  description: string;
  paymentMethod: 'Cash' | 'UPI' | 'Bank Transfer';
  source?: 'voice' | 'manual';
}

export interface CustomerPayment {
  id: string;
  date: string;
  amount: number;
  method: 'Cash' | 'UPI' | 'Bank Transfer';
  note: string;
}

export interface Customer {
  id: string;
  name: string;
  phone: string;
  area: string;
  totalBilled: number;
  paidAmount: number;
  pendingAmount: number;
  lastActivity: string;
  payments: CustomerPayment[];
}

export type VoiceIntentType =
  | 'record_sale'
  | 'add_inventory'
  | 'record_expense'
  | 'query_sales'
  | 'query_low_stock'
  | 'query_pending_payments'
  | 'general';

export interface VoiceSaleDraft {
  intent: 'record_sale';
  productId?: string;
  productName: string;
  quantity: number;
  unitPrice: number;
  totalAmount: number;
  date: string;
  paymentMethod: 'Cash' | 'UPI' | 'Credit';
  customerName: string;
}

export interface VoiceExpenseDraft {
  intent: 'record_expense';
  category: ExpenseCategory;
  amount: number;
  description: string;
  date: string;
  paymentMethod: 'Cash' | 'UPI' | 'Bank Transfer';
}

export interface VoiceInventoryDraft {
  intent: 'add_inventory';
  productId?: string;
  productName: string;
  quantityToAdd: number;
  unitPrice: number;
  category: string;
  date: string;
}

export type VoiceDraftAction =
  | VoiceSaleDraft
  | VoiceExpenseDraft
  | VoiceInventoryDraft;

export interface VoiceMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  localizedSubtitle?: string;
  timestamp: string;
  language: LanguageCode;
  isSimulated?: boolean;
  draftAction?: VoiceDraftAction;
  actionStatus?: 'pending' | 'confirmed' | 'cancelled';
}

export interface ToastItem {
  id: string;
  title: string;
  description?: string;
  variant: 'success' | 'warning' | 'error' | 'info';
}

export interface NotificationSettings {
  lowStockAlerts: boolean;
  dailyVoiceSummary: boolean;
  pendingPaymentReminders: boolean;
  whatsappDigest: boolean;
}
