'use client';

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import {
  BusinessProfile,
  Customer,
  Expense,
  ExpenseCategory,
  LanguageCode,
  NotificationSettings,
  Product,
  Sale,
  ToastItem,
  VoiceDraftAction,
  VoiceMessage,
} from '@/types';
import {
  DEMO_TODAY,
  INITIAL_CUSTOMERS,
  INITIAL_EXPENSES,
  INITIAL_NOTIFICATION_SETTINGS,
  INITIAL_PRODUCTS,
  INITIAL_SALES,
  INITIAL_VOICE_HISTORY,
  SAMPLE_BUSINESSES,
} from '@/data/mockData';
import { formatINR, getLocalDateKey, getTodayISO } from '@/lib/formatters';
import {
  getActiveBusiness,
  getMyBusinesses,
  hasDemoSession,
  SessionExpiredError,
  saveActiveBusiness,
  startDemoSession,
  subscribeToAuthenticatedBusiness,
} from '@/services/auth';
import {
  getProducts,
  getSales,
  getExpenses,
  getCustomers,
  createProduct,
  updateProduct as apiUpdateProduct,
  createSale,
  createExpense,
  createCustomer,
  recordCustomerPayment as apiRecordCustomerPayment,
  getDashboardReport,
  stockAdjust,
  ApiDashboardResponse,
  ApiCustomer,
  ApiExpense,
  ApiProduct,
  ApiSale,
} from '@/services/apiClient';

const STORAGE_KEY = 'vyapaar_saathi_demo_state_v1';

interface PersistedState {
  businesses: BusinessProfile[];
  activeBusinessId: string;
  products: Product[];
  sales: Sale[];
  expenses: Expense[];
  customers: Customer[];
  voiceHistory: VoiceMessage[];
  notifications: NotificationSettings;
}

type BusinessDataStatus = 'idle' | 'loading' | 'ready' | 'error';

function mapApiProduct(product: ApiProduct): Product {
  return {
    id: String(product.id),
    name: product.product_name,
    sku: product.sku || '',
    category: product.category || 'General',
    costPrice: Number(product.purchase_price),
    sellingPrice: Number(product.selling_price),
    quantity: Number(product.current_stock),
    lowStockThreshold: Number(product.low_stock_threshold),
    unit: product.unit,
    updatedAt: product.updated_at,
  };
}

function mapPaymentMethod(method: string | undefined): Sale['paymentMethod'] {
  switch (method?.toLowerCase()) {
    case 'upi':
      return 'UPI';
    case 'bank_transfer':
      return 'Bank Transfer';
    case 'card':
      return 'Card';
    case 'other':
      return 'Other';
    case 'cash':
      return 'Cash';
    default:
      return 'Credit';
  }
}

function mapApiSale(sale: ApiSale): Sale {
  const items = sale.items.map((item) => ({
    productId: String(item.product_id),
    productName: item.product_name_snapshot || 'Product',
    quantity: Number(item.quantity),
    unitPrice: Number(item.unit_price),
    costPrice: Number(item.purchase_price_at_sale),
    subtotal: Number(item.line_total),
  }));
  const paymentStatus =
    sale.payment_status === 'paid'
      ? 'Paid'
      : sale.payment_status === 'partially_paid'
        ? 'Partial'
        : 'Pending';

  return {
    id: sale.invoice_number,
    date: getLocalDateKey(sale.sale_date),
    timeLabel: sale.created_at
      ? new Date(sale.created_at).toLocaleTimeString('en-IN', {
          hour: '2-digit',
          minute: '2-digit',
        })
      : '',
    customerId: sale.customer ? String(sale.customer.id) : undefined,
    customerName: sale.customer?.customer_name || 'Walk-in Customer',
    items,
    totalAmount: Number(sale.total_amount),
    estimatedProfit: sale.items.reduce(
      (sum, item) =>
        sum +
        (Number(item.unit_price) - Number(item.purchase_price_at_sale)) *
          Number(item.quantity),
      0
    ),
    paymentMethod:
      sale.payments.length > 0
        ? mapPaymentMethod(sale.payments[0].payment_method)
        : 'Credit',
    paymentStatus,
    saleStatus: sale.sale_status === 'cancelled' ? 'Cancelled' : 'Completed',
    amountPaid: Number(sale.amount_paid),
    balanceDue: Number(sale.balance_due),
    source: 'manual',
    notes: sale.notes || undefined,
  };
}

function mapApiExpense(expense: ApiExpense): Expense {
  return {
    id: String(expense.id),
    date: getLocalDateKey(expense.expense_date),
    category: (expense.category as ExpenseCategory) || 'Other',
    amount: Number(expense.amount),
    description: expense.description || expense.title || '',
    paymentMethod:
      expense.payment_method?.toLowerCase() === 'upi'
        ? 'UPI'
        : expense.payment_method?.toLowerCase() === 'bank_transfer'
          ? 'Bank Transfer'
          : 'Cash',
    source: 'manual',
  };
}

function mapApiCustomer(customer: ApiCustomer, sales: ApiSale[]): Customer {
  const customerSales = sales.filter(
    (sale) => sale.customer?.id === customer.id
  );
  const totalBilled = Number(customer.total_purchase_value || 0);
  const pendingAmount = Number(customer.total_outstanding_balance || 0);
  const payments = customerSales
    .flatMap((sale) =>
      sale.payments.map((payment) => ({
        id: String(payment.id),
        date: getLocalDateKey(payment.payment_date),
        amount: Number(payment.amount),
        method: mapPaymentMethod(payment.payment_method) === 'Bank Transfer'
          ? 'Bank Transfer' as const
          : mapPaymentMethod(payment.payment_method) === 'UPI'
            ? 'UPI' as const
            : 'Cash' as const,
        note: payment.notes || `Payment for ${sale.invoice_number}`,
      }))
    )
    .sort((a, b) => b.date.localeCompare(a.date));

  return {
    id: String(customer.id),
    name: customer.customer_name,
    phone: customer.phone || '',
    area: customer.city || customer.address || '',
    totalBilled,
    paidAmount: Math.max(0, totalBilled - pendingAmount),
    pendingAmount,
    lastActivity: customer.updated_at.slice(0, 10),
    payments,
  };
}

interface BusinessStoreContextValue {
  isHydrated: boolean;
  businessDataStatus: BusinessDataStatus;
  businessDataError: string | null;
  isDemoSession: boolean;
  businesses: BusinessProfile[];
  activeBusiness: BusinessProfile;
  language: LanguageCode;
  products: Product[];
  sales: Sale[];
  expenses: Expense[];
  customers: Customer[];
  voiceHistory: VoiceMessage[];
  notifications: NotificationSettings;
  toasts: ToastItem[];
  // Summary metrics
  todaySalesTotal: number;
  todayExpensesTotal: number;
  todayEstimatedProfit: number;
  totalPendingPayments: number;
  lowStockProducts: Product[];
  outOfStockProducts: Product[];
  // Actions
  setLanguage: (lang: LanguageCode) => void;
  setActiveBusinessId: (id: string) => void;
  updateBusinessProfile: (updates: Partial<BusinessProfile>) => void;
  completeOnboardingBusiness: (profile: Omit<BusinessProfile, 'id'>) => void;
  updateNotificationSettings: (updates: Partial<NotificationSettings>) => void;
  addProduct: (product: Omit<Product, 'id' | 'updatedAt'>) => void;
  updateProduct: (id: string, updates: Partial<Product>) => void;
  addSale: (sale: Omit<Sale, 'id'>) => Sale;
  addExpense: (expense: Omit<Expense, 'id'>) => Expense;
  addCustomer: (customer: { name: string; phone: string; area: string; initialDue?: number }) => void;
  recordCustomerPayment: (
    customerId: string,
    payment: { amount: number; method: 'Cash' | 'UPI' | 'Bank Transfer'; note: string }
  ) => void;
  appendVoiceMessage: (message: VoiceMessage) => void;
  updateVoiceMessageDraft: (messageId: string, draft: VoiceDraftAction) => void;
  cancelVoiceAction: (messageId: string) => void;
  clearVoiceHistory: () => void;
  resetDemoData: () => Promise<void>;
  refreshInventoryAndSales: () => Promise<void>;
  pushToast: (toast: Omit<ToastItem, 'id'>) => void;
  dismissToast: (id: string) => void;
}

const BusinessStoreContext = createContext<BusinessStoreContextValue | null>(null);

function getDefaultState(): PersistedState {
  return {
    businesses: SAMPLE_BUSINESSES,
    activeBusinessId: SAMPLE_BUSINESSES[0].id,
    products: INITIAL_PRODUCTS,
    sales: INITIAL_SALES,
    expenses: INITIAL_EXPENSES,
    customers: INITIAL_CUSTOMERS,
    voiceHistory: INITIAL_VOICE_HISTORY,
    notifications: INITIAL_NOTIFICATION_SETTINGS,
  };
}

export function BusinessStoreProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<PersistedState>(getDefaultState);
  const [liveDashboardReport, setLiveDashboardReport] = useState<ApiDashboardResponse | null>(null);
  const [isHydrated, setIsHydrated] = useState(false);
  const [businessDataStatus, setBusinessDataStatus] =
    useState<BusinessDataStatus>('idle');
  const [businessDataError, setBusinessDataError] = useState<string | null>(null);
  const [isDemoSession, setIsDemoSession] = useState(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const loadedBusinessId = useRef<number | null>(null);
  const requestGeneration = useRef(0);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as Partial<PersistedState>;
        if (parsed && parsed.businesses && parsed.products && parsed.sales) {
          setState((prev) => ({
            ...prev,
            ...parsed,
          }));
        }
      }
    } catch {
      // Ignore storage errors and keep defaults
    } finally {
      setIsHydrated(true);
    }
  }, []);

  useEffect(() => {
    if (!isHydrated) return;
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      // Ignore quota errors
    }
  }, [state, isHydrated]);

  useEffect(() => {
    if (!isHydrated) return;
    return subscribeToAuthenticatedBusiness((numericBusiness) => {
      if (!numericBusiness) {
        loadedBusinessId.current = null;
        requestGeneration.current += 1;
        setIsDemoSession(false);
        setBusinessDataStatus('idle');
        setBusinessDataError(null);
        setLiveDashboardReport(null);
        return;
      }

      const businessId = numericBusiness.id;
      if (loadedBusinessId.current === businessId) return;
      loadedBusinessId.current = businessId;
      setIsDemoSession(hasDemoSession());
      const generation = ++requestGeneration.current;
      setBusinessDataStatus('loading');
      setBusinessDataError(null);
      const now = new Date();
      const dayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
      const dayEnd = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1);
      setLiveDashboardReport(null);
      const category = ['saree', 'boutique', 'grocery', 'jewellery', 'tailoring', 'handicrafts', 'food'].includes(
        numericBusiness.business_type.toLowerCase()
      )
        ? (numericBusiness.business_type.toLowerCase() as BusinessProfile['category'])
        : 'other';

      setState((prev) => ({
        ...prev,
        businesses: [
          {
            id: String(businessId),
            name: numericBusiness.business_name,
            category,
            ownerName: numericBusiness.contact_name || 'Business Owner',
            location: [numericBusiness.city, numericBusiness.state].filter(Boolean).join(', '),
            currency: 'INR',
            contactPhone: numericBusiness.phone || '',
            language: numericBusiness.preferred_language as LanguageCode,
          },
        ],
        activeBusinessId: String(businessId),
        products: [],
        sales: [],
        expenses: [],
        customers: [],
      }));

      Promise.all([
        getProducts(businessId),
        getSales(businessId),
        getExpenses(businessId),
        getCustomers(businessId),
        getDashboardReport(businessId, {
          start_date: dayStart.toISOString(),
          end_date: new Date(dayEnd.getTime() - 1).toISOString(),
        }),
      ]).then(([productData, saleData, expenseData, customerData, dashboardReport]) => {
        if (generation !== requestGeneration.current) return;
        setLiveDashboardReport(dashboardReport);
        setState((prev) => ({
          ...prev,
          products: productData.items.map(mapApiProduct),
          sales: saleData.items.map(mapApiSale),
          expenses: expenseData.items.map(mapApiExpense),
          customers: customerData.items.map((customer) =>
            mapApiCustomer(customer, saleData.items)
          ),
        }));
        setBusinessDataStatus('ready');
      }).catch((error) => {
        if (
          generation !== requestGeneration.current ||
          error instanceof SessionExpiredError
        ) {
          return;
        }
        console.error('Could not load live business data', error);
        setBusinessDataError(
          error instanceof Error ? error.message : 'Unable to load business records.'
        );
        setBusinessDataStatus('error');
      });
    });
  }, [isHydrated]);

  const refreshInventoryAndSales = useCallback(async () => {
    const business = getActiveBusiness();
    if (!business) return;

    const businessId = business.id;
    const generation = requestGeneration.current;
    setBusinessDataStatus('loading');
    setBusinessDataError(null);
    const now = new Date();
    const dayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const dayEnd = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1);
    try {
      const [productData, saleData, expenseData, customerData, dashboardReport] =
        await Promise.all([
          getProducts(businessId),
          getSales(businessId),
          getExpenses(businessId),
          getCustomers(businessId),
          getDashboardReport(businessId, {
            start_date: dayStart.toISOString(),
            end_date: new Date(dayEnd.getTime() - 1).toISOString(),
          }),
        ]);

      if (
        generation !== requestGeneration.current ||
        loadedBusinessId.current !== businessId
      ) {
        return;
      }

      setLiveDashboardReport(dashboardReport);
      setState((prev) => ({
        ...prev,
        products: productData.items.map(mapApiProduct),
        sales: saleData.items.map(mapApiSale),
        expenses: expenseData.items.map(mapApiExpense),
        customers: customerData.items.map((customer) =>
          mapApiCustomer(customer, saleData.items)
        ),
      }));
      setBusinessDataStatus('ready');
    } catch (error) {
      setBusinessDataError(
        error instanceof Error ? error.message : 'Unable to refresh business records.'
      );
      setBusinessDataStatus('error');
      throw error;
    }
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushToast = useCallback(
    (toast: Omit<ToastItem, 'id'>) => {
      const id = `toast-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
      setToasts((prev) => [...prev, { ...toast, id }]);
      setTimeout(() => {
        dismissToast(id);
      }, 4200);
    },
    [dismissToast]
  );

  const activeBusiness = useMemo(() => {
    return (
      state.businesses.find((b) => b.id === state.activeBusinessId) ||
      state.businesses[0]
    );
  }, [state.businesses, state.activeBusinessId]);

  const setLanguage = useCallback(
    (lang: LanguageCode) => {
      setState((prev) => ({
        ...prev,
        businesses: prev.businesses.map((b) =>
          b.id === prev.activeBusinessId ? { ...b, language: lang } : b
        ),
      }));
      const names: Record<LanguageCode, string> = {
        te: 'Telugu (తెలుగు)',
        hi: 'Hindi (हिन्दी)',
        en: 'English',
      };
      pushToast({
        title: `Language switched to ${names[lang]}`,
        description: 'Voice prompts and greetings updated.',
        variant: 'info',
      });
    },
    [pushToast]
  );

  const setActiveBusinessId = useCallback(
    (id: string) => {
      setState((prev) => {
        const found = prev.businesses.find((b) => b.id === id);
        if (!found) return prev;
        return { ...prev, activeBusinessId: id };
      });
      pushToast({
        title: 'Switched business workspace',
        description: 'Dashboard context updated.',
        variant: 'info',
      });
    },
    [pushToast]
  );

  const updateBusinessProfile = useCallback(
    (updates: Partial<BusinessProfile>) => {
      setState((prev) => ({
        ...prev,
        businesses: prev.businesses.map((b) =>
          b.id === prev.activeBusinessId ? { ...b, ...updates } : b
        ),
      }));
      pushToast({
        title: 'Business settings saved',
        description: 'Your changes have been saved locally for this demo.',
        variant: 'success',
      });
    },
    [pushToast]
  );

  const completeOnboardingBusiness = useCallback(
    (profile: Omit<BusinessProfile, 'id'>) => {
      const newId = `biz-${Date.now()}`;
      const newBiz: BusinessProfile = { id: newId, ...profile };
      setState((prev) => ({
        ...prev,
        businesses: [newBiz, ...prev.businesses],
        activeBusinessId: newId,
      }));
      pushToast({
        title: `Welcome, ${profile.ownerName}!`,
        description: `${profile.name} is ready to manage with voice.`,
        variant: 'success',
      });
    },
    [pushToast]
  );

  const updateNotificationSettings = useCallback(
    (updates: Partial<NotificationSettings>) => {
      setState((prev) => ({
        ...prev,
        notifications: { ...prev.notifications, ...updates },
      }));
      pushToast({
        title: 'Notification preferences updated',
        variant: 'success',
      });
    },
    [pushToast]
  );

  const addProduct = useCallback(
    (product: Omit<Product, 'id' | 'updatedAt'>) => {
      const business = getActiveBusiness();
      if (!business) return;
      void createProduct(business.id, {
        product_name: product.name,
        sku: product.sku,
        category: product.category,
        purchase_price: product.costPrice,
        selling_price: product.sellingPrice,
        current_stock: product.quantity,
        low_stock_threshold: product.lowStockThreshold,
        unit: product.unit,
      }).then((created) => {
        setState((prev) => ({
          ...prev,
          products: [{
            id: String(created.id),
            name: created.product_name,
            sku: created.sku || '',
            category: created.category || 'General',
            costPrice: Number(created.purchase_price),
            sellingPrice: Number(created.selling_price),
            quantity: Number(created.current_stock),
            lowStockThreshold: Number(created.low_stock_threshold),
            unit: created.unit,
            updatedAt: created.updated_at,
          }, ...prev.products],
        }));
        pushToast({
          title: 'Product added to inventory',
          description: `${created.product_name} (${created.current_stock} ${created.unit})`,
          variant: 'success',
        });
        void refreshInventoryAndSales().catch((error) =>
          console.error('Product was saved, but business data refresh failed', error)
        );
      }).catch((error) => {
        pushToast({ title: 'Could not add product', description: error instanceof Error ? error.message : 'Please try again.', variant: 'error' });
      });
    },
    [pushToast, refreshInventoryAndSales]
  );

  const updateProduct = useCallback(
    (id: string, updates: Partial<Product>) => {
      const business = getActiveBusiness();
      if (!business) return;
      const currentProduct = state.products.find((product) => product.id === id);
      if (!currentProduct) return;
      const productChanges = {
        ...(updates.name ? { product_name: updates.name } : {}),
        ...(updates.sku ? { sku: updates.sku } : {}),
        ...(updates.category ? { category: updates.category } : {}),
        ...(updates.costPrice !== undefined ? { purchase_price: updates.costPrice } : {}),
        ...(updates.sellingPrice !== undefined ? { selling_price: updates.sellingPrice } : {}),
        ...(updates.lowStockThreshold !== undefined ? { low_stock_threshold: updates.lowStockThreshold } : {}),
        ...(updates.unit ? { unit: updates.unit } : {}),
      };
      void (async () => {
        if (Object.keys(productChanges).length > 0) {
          await apiUpdateProduct(business.id, Number(id), productChanges);
        }
        if (updates.quantity !== undefined && updates.quantity !== currentProduct.quantity) {
          await stockAdjust(business.id, Number(id), {
            new_quantity: updates.quantity,
            notes: 'Stock updated from inventory editor',
          });
        }
        await refreshInventoryAndSales();
        pushToast({ title: 'Product updated', variant: 'success' });
      })().catch((error) => {
        pushToast({ title: 'Could not update product', description: error instanceof Error ? error.message : 'Please try again.', variant: 'error' });
      });
    },
    [pushToast, refreshInventoryAndSales, state.products]
  );

  const addSale = useCallback(
    (saleInput: Omit<Sale, 'id'>): Sale => {
      const newSale: Sale = {
        ...saleInput,
        id: `SL-${Math.floor(2044 + Math.random() * 7900)}`,
      };
      const business = getActiveBusiness();
      if (business) {
        const amountPaid = saleInput.amountPaid ?? (saleInput.paymentStatus === 'Paid'
          ? saleInput.totalAmount
          : saleInput.paymentStatus === 'Partial'
            ? saleInput.totalAmount / 2
            : 0);
        void createSale(business.id, {
          customer_id: saleInput.customerId ? Number(saleInput.customerId) : undefined,
          sale_date: new Date(`${saleInput.date}T12:00:00`).toISOString(),
          amount_paid: amountPaid,
          payment_method: saleInput.paymentMethod === 'Credit' ? 'Credit' : saleInput.paymentMethod,
          notes: saleInput.notes,
          items: saleInput.items.map((item) => ({
            product_id: Number(item.productId),
            quantity: item.quantity,
            unit_selling_price: item.unitPrice,
          })),
        }).then((created) => {
          const recorded = { ...saleInput, id: created.invoice_number, totalAmount: Number(created.total_amount) };
          setState((prev) => ({ ...prev, sales: [recorded, ...prev.sales] }));
          pushToast({
            title: `Sale recorded: ${formatINR(recorded.totalAmount)}`,
            description: `${recorded.items.map((i) => `${i.quantity}x ${i.productName}`).join(', ')}`,
            variant: 'success',
          });
          void refreshInventoryAndSales().catch((error) =>
            console.error('Sale was saved, but business data refresh failed', error)
          );
        }).catch((error) => {
          pushToast({ title: 'Could not record sale', description: error instanceof Error ? error.message : 'Please try again.', variant: 'error' });
        });
      }

      return newSale;
    },
    [pushToast, refreshInventoryAndSales]
  );

  const addExpense = useCallback(
    (expenseInput: Omit<Expense, 'id'>): Expense => {
      const newExpense: Expense = {
        ...expenseInput,
        id: `EXP-${Math.floor(104 + Math.random() * 890)}`,
      };
      const business = getActiveBusiness();
      if (business) {
        void createExpense(business.id, {
          title: expenseInput.description || expenseInput.category,
          category: expenseInput.category,
          amount: expenseInput.amount,
          description: expenseInput.description,
          payment_method: expenseInput.paymentMethod,
          expense_date: expenseInput.date,
        }).then((created) => {
          setState((prev) => ({ ...prev, expenses: [{
            ...expenseInput,
            id: String(created.id),
          }, ...prev.expenses] }));
          pushToast({
            title: `Expense logged: ${formatINR(expenseInput.amount)}`,
            description: `${expenseInput.category} • ${expenseInput.description}`,
            variant: 'success',
          });
          void refreshInventoryAndSales().catch((error) =>
            console.error('Expense was saved, but business data refresh failed', error)
          );
        }).catch((error) => {
          pushToast({ title: 'Could not log expense', description: error instanceof Error ? error.message : 'Please try again.', variant: 'error' });
        });
      }
      return newExpense;
    },
    [pushToast, refreshInventoryAndSales]
  );

  const addCustomer = useCallback(
    (customerInput: {
      name: string;
      phone: string;
      area: string;
      initialDue?: number;
    }) => {
      const due = customerInput.initialDue || 0;
      const business = getActiveBusiness();
      if (!business) return;
      void createCustomer(business.id, {
        customer_name: customerInput.name,
        phone: customerInput.phone,
        address: customerInput.area,
      }).then((created) => {
        const newCustomer: Customer = {
          id: String(created.id),
          name: created.customer_name,
          phone: created.phone || '',
          area: created.address || '',
          totalBilled: due,
          paidAmount: 0,
          pendingAmount: due,
          lastActivity: DEMO_TODAY,
          payments: [],
        };
        setState((prev) => ({ ...prev, customers: [newCustomer, ...prev.customers] }));
        pushToast({ title: `Customer added: ${newCustomer.name}`, variant: 'success' });
        void refreshInventoryAndSales().catch((error) =>
          console.error('Customer was saved, but business data refresh failed', error)
        );
      }).catch((error) => {
        pushToast({ title: 'Could not add customer', description: error instanceof Error ? error.message : 'Please try again.', variant: 'error' });
      });
    },
    [pushToast, refreshInventoryAndSales]
  );

  const recordCustomerPayment = useCallback(
    (
      customerId: string,
      payment: { amount: number; method: 'Cash' | 'UPI' | 'Bank Transfer'; note: string }
    ) => {
      const business = getActiveBusiness();
      if (!business) return;
      void apiRecordCustomerPayment(business.id, Number(customerId), {
        amount: payment.amount,
        payment_method: payment.method,
        notes: payment.note,
      }).then(() => {
        setState((prev) => ({
          ...prev,
          customers: prev.customers.map((c) => {
            if (c.id !== customerId) return c;
            const newPending = Math.max(0, c.pendingAmount - payment.amount);
            return {
              ...c,
              paidAmount: c.paidAmount + payment.amount,
              pendingAmount: newPending,
              lastActivity: DEMO_TODAY,
              payments: [{
                id: `pay-${Date.now()}`,
                date: DEMO_TODAY,
                amount: payment.amount,
                method: payment.method,
                note: payment.note || 'Payment received',
              }, ...c.payments],
            };
          }),
        }));
        pushToast({
          title: `Payment recorded: ${formatINR(payment.amount)}`,
          description: `Via ${payment.method}`,
          variant: 'success',
        });
        void refreshInventoryAndSales().catch((error) =>
          console.error('Payment was saved, but business data refresh failed', error)
        );
      }).catch((error) => {
        pushToast({ title: 'Could not record payment', description: error instanceof Error ? error.message : 'Please try again.', variant: 'error' });
      });
    },
    [pushToast, refreshInventoryAndSales]
  );

  const appendVoiceMessage = useCallback((message: VoiceMessage) => {
    setState((prev) => ({
      ...prev,
      voiceHistory: [...prev.voiceHistory, message],
    }));
  }, []);

  const updateVoiceMessageDraft = useCallback(
    (messageId: string, draft: VoiceDraftAction) => {
      setState((prev) => ({
        ...prev,
        voiceHistory: prev.voiceHistory.map((m) =>
          m.id === messageId ? { ...m, draftAction: draft } : m
        ),
      }));
    },
    []
  );

  const cancelVoiceAction = useCallback(
    (messageId: string) => {
      setState((prev) => ({
        ...prev,
        voiceHistory: prev.voiceHistory.map((m) =>
          m.id === messageId ? { ...m, actionStatus: 'cancelled' } : m
        ),
      }));
      pushToast({
        title: 'Voice entry discarded',
        description: 'You can speak again or try another command.',
        variant: 'info',
      });
    },
    [pushToast]
  );

  const clearVoiceHistory = useCallback(() => {
    setState((prev) => ({
      ...prev,
      voiceHistory: [
        {
          id: `vm-reset-${Date.now()}`,
          role: 'assistant',
          text: `Hello ${activeBusiness.ownerName}! How can I help with ${activeBusiness.name} today?`,
          localizedSubtitle:
            activeBusiness.language === 'te'
              ? 'నమస్కారం! ఈరోజు మీ వ్యాపారంలో నేను ఎలా సహాయపడగలను?'
              : activeBusiness.language === 'hi'
              ? 'नमस्ते! आज मैं आपके व्यापार में क्या मदद कर सकता हूँ?'
              : undefined,
          timestamp: 'Just now',
          language: activeBusiness.language,
          isSimulated: true,
        },
      ],
    }));
  }, [activeBusiness.ownerName, activeBusiness.name, activeBusiness.language]);

  const resetDemoData = useCallback(() => {
    return (async () => {
      if (!hasDemoSession()) {
        pushToast({
          title: 'Demo reset is only available in a demo session',
          variant: 'error',
        });
        return;
      }

      try {
        await startDemoSession();
        const businesses = await getMyBusinesses();
        const demoBusiness = businesses.find((business) => business.is_active);
        if (!demoBusiness) {
          throw new Error('The fresh demo session has no active business.');
        }
        saveActiveBusiness(demoBusiness);
        pushToast({
          title: 'Fresh demo session ready',
          description: 'Opened a new isolated sample business.',
          variant: 'success',
        });
      } catch (error) {
        console.error('Could not start a fresh demo session', error);
        pushToast({
          title: 'Could not reset demo data',
          description: error instanceof Error ? error.message : 'Please try again.',
          variant: 'error',
        });
      }
    })();
  }, [pushToast]);

  const today = getTodayISO();
  const todaySalesTotal = liveDashboardReport
    ? Number(liveDashboardReport.sales.total_sales_revenue)
    : state.sales
      .filter((s) => s.date === today)
      .reduce((acc, s) => acc + s.totalAmount, 0);

  const todayExpensesTotal = liveDashboardReport
    ? Number(liveDashboardReport.expenses.total_expenses)
    : state.expenses
      .filter((e) => e.date === today)
      .reduce((acc, e) => acc + e.amount, 0);

  const todayEstimatedProfit = liveDashboardReport
    ? Number(liveDashboardReport.profit.gross_profit)
    : state.sales
      .filter((s) => s.date === today)
      .reduce((acc, s) => acc + s.estimatedProfit, 0);

  const totalPendingPayments = liveDashboardReport
    ? Number(liveDashboardReport.payments.total_outstanding_customer_balances)
    : state.customers.reduce((acc, c) => acc + c.pendingAmount, 0);

  const lowStockProducts = useMemo(
    () =>
      state.products.filter(
        (p) => p.quantity > 0 && p.quantity <= p.lowStockThreshold
      ),
    [state.products]
  );

  const outOfStockProducts = useMemo(
    () => state.products.filter((p) => p.quantity === 0),
    [state.products]
  );

  const value: BusinessStoreContextValue = {
    isHydrated,
    businessDataStatus,
    businessDataError,
    isDemoSession,
    businesses: state.businesses,
    activeBusiness,
    language: activeBusiness.language,
    products: state.products,
    sales: state.sales,
    expenses: state.expenses,
    customers: state.customers,
    voiceHistory: state.voiceHistory,
    notifications: state.notifications,
    toasts,
    todaySalesTotal,
    todayExpensesTotal,
    todayEstimatedProfit,
    totalPendingPayments,
    lowStockProducts,
    outOfStockProducts,
    setLanguage,
    setActiveBusinessId,
    updateBusinessProfile,
    completeOnboardingBusiness,
    updateNotificationSettings,
    addProduct,
    updateProduct,
    addSale,
    addExpense,
    addCustomer,
    recordCustomerPayment,
    appendVoiceMessage,
    updateVoiceMessageDraft,
    cancelVoiceAction,
    clearVoiceHistory,
    resetDemoData,
    refreshInventoryAndSales,
    pushToast,
    dismissToast,
  };

  return (
    <BusinessStoreContext.Provider value={value}>
      {children}
    </BusinessStoreContext.Provider>
  );
}

export function useBusinessStore() {
  const ctx = useContext(BusinessStoreContext);
  if (!ctx) {
    throw new Error('useBusinessStore must be used inside BusinessStoreProvider');
  }
  return ctx;
}
