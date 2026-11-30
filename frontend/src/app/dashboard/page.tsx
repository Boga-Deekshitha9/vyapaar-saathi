'use client';

import React, { useMemo, useState } from 'react';
import Link from 'next/link';
import {
  Mic,
  TrendingUp,
  Receipt,
  IndianRupee,
  Clock,
  AlertTriangle,
  ArrowRight,
  Sparkles,
  Plus,
  Package,
  Users,
  Calendar,
  Store,
} from 'lucide-react';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import {
  SalesOverviewChart,
  RevenueExpenseChart,
  DailySeriesPoint,
} from '@/components/dashboard/DashboardCharts';
import { formatINR, formatMonthDay, formatShortDate, getTodayISO } from '@/lib/formatters';
import { UI_TRANSLATIONS } from '@/lib/i18n';

export default function DashboardPage() {
  const {
    businesses,
    activeBusiness,
    language,
    sales,
    expenses,
    products,
    customers,
    todaySalesTotal,
    todayExpensesTotal,
    todayEstimatedProfit,
    totalPendingPayments,
    lowStockProducts,
    outOfStockProducts,
    setActiveBusinessId,
  } = useBusinessStore();

  const [rangeFilter, setRangeFilter] = useState<'7d' | 'all'>('7d');

  const t = UI_TRANSLATIONS[language];
  const today = getTodayISO();
  const completedSales = sales.filter((sale) => sale.saleStatus !== 'Cancelled');
  const totalSalesRevenue = completedSales.reduce(
    (sum, sale) => sum + sale.totalAmount,
    0
  );
  const totalAmountReceived = completedSales.reduce(
    (sum, sale) =>
      sum +
      (sale.amountPaid ??
        (sale.paymentStatus === 'Paid' ? sale.totalAmount : 0)),
    0
  );
  const totalExpenses = expenses.reduce((sum, expense) => sum + expense.amount, 0);
  const estimatedNetProfit =
    completedSales.reduce((sum, sale) => sum + sale.estimatedProfit, 0) -
    totalExpenses;
  const monthStart = `${today.slice(0, 7)}-01`;
  const recentStart =
    rangeFilter === '7d'
      ? (() => {
          const date = new Date(`${today}T00:00:00`);
          date.setDate(date.getDate() - 6);
          return [
            date.getFullYear(),
            String(date.getMonth() + 1).padStart(2, '0'),
            String(date.getDate()).padStart(2, '0'),
          ].join('-');
        })()
      : monthStart;

  // Build a rolling 7-day series ending on the user's local date.
  const dailySeries: DailySeriesPoint[] = useMemo(() => {
    const todayDate = new Date(`${today}T00:00:00`);
    const days = Array.from({ length: 7 }, (_, index) => {
      const date = new Date(todayDate);
      date.setDate(todayDate.getDate() - 6 + index);
      return [
        date.getFullYear(),
        String(date.getMonth() + 1).padStart(2, '0'),
        String(date.getDate()).padStart(2, '0'),
      ].join('-');
    });
    return days.map((iso) => {
      const daySales = completedSales
        .filter((s) => s.date === iso)
        .reduce((sum, s) => sum + s.totalAmount, 0);
      const dayProfit = completedSales
        .filter((s) => s.date === iso)
        .reduce((sum, s) => sum + s.estimatedProfit, 0);
      const dayExpenses = expenses
        .filter((e) => e.date === iso)
        .reduce((sum, e) => sum + e.amount, 0);
      return {
        dateLabel: formatMonthDay(iso),
        sales: daySales,
        expenses: dayExpenses,
        profit: dayProfit,
      };
    });
  }, [completedSales, expenses, today]);

  const bestSellingProducts = useMemo(() => {
    const map = new Map<string, { name: string; qty: number; revenue: number }>();
    completedSales.forEach((sale) => {
      sale.items.forEach((item) => {
        const existing = map.get(item.productName) || {
          name: item.productName,
          qty: 0,
          revenue: 0,
        };
        existing.qty += item.quantity;
        existing.revenue += item.subtotal;
        map.set(item.productName, existing);
      });
    });
    return Array.from(map.values())
      .sort((a, b) => b.revenue - a.revenue)
      .slice(0, 4);
  }, [completedSales]);

  const pendingCustomers = useMemo(
    () =>
      customers
        .filter((c) => c.pendingAmount > 0)
        .sort((a, b) => b.pendingAmount - a.pendingAmount),
    [customers]
  );

  const recentSales = useMemo(
    () =>
      completedSales
        .filter((sale) => sale.date >= recentStart && sale.date <= today)
        .sort((a, b) => b.date.localeCompare(a.date) || b.id.localeCompare(a.id))
        .slice(0, 5),
    [completedSales, recentStart, today]
  );

  const stockAlerts = [...outOfStockProducts, ...lowStockProducts].slice(0, 5);

  const recentBusinessActivity = useMemo(() => {
    const activities = [
      ...completedSales.map((sale) => ({
        id: `sale-${sale.id}`,
        date: sale.date,
        label: `Sale ${sale.id} · ${sale.items.map((item) => item.productName).join(', ')}`,
        detail: sale.customerName,
        amount: sale.totalAmount,
        kind: 'Sale',
      })),
      ...expenses.map((expense) => ({
        id: `expense-${expense.id}`,
        date: expense.date,
        label: expense.description,
        detail: expense.category,
        amount: expense.amount,
        kind: 'Expense',
      })),
      ...customers.flatMap((customer) =>
        customer.payments.map((payment) => ({
          id: `payment-${payment.id}`,
          date: payment.date,
          label: payment.note,
      detail: customer.name,
          amount: payment.amount,
          kind: 'Payment',
        }))
      ),
    ];
    return activities
      .sort((a, b) => b.date.localeCompare(a.date) || b.id.localeCompare(a.id))
      .slice(0, 6);
  }, [completedSales, expenses, customers]);

  const todayNetAfterExpenses = todayEstimatedProfit - todayExpensesTotal;

  return (
    <div className="space-y-6">
      {/* Header Row */}
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#20332F]">
            {t.greetingMorning}, {activeBusiness.ownerName}
          </h1>
          <p className="mt-1 text-sm text-[#718078]">{t.dashboardSubtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {/* Business Selector */}
          <div className="flex items-center gap-2 rounded-lg border border-[#E7E9E3] bg-white px-3 py-2 text-xs">
            <Store className="h-4 w-4 text-[#164E4A]" />
            <label htmlFor="dash-biz-select" className="sr-only">
              Active business
            </label>
            <select
              id="dash-biz-select"
              value={activeBusiness.id}
              onChange={(e) => setActiveBusinessId(e.target.value)}
              className="bg-transparent font-medium text-[#20332F] focus:outline-none cursor-pointer"
            >
              {businesses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </div>

          {/* Date Display */}
          <div className="flex items-center gap-2 rounded-lg border border-[#E7E9E3] bg-white px-3 py-2 text-xs font-medium text-[#20332F]">
            <Calendar className="h-4 w-4 text-[#718078]" />
            <span>{formatShortDate(today)}</span>
          </div>

          {/* Range Filter */}
          <div className="flex rounded-lg border border-[#E7E9E3] bg-white p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setRangeFilter('7d')}
              className={`rounded-md px-2.5 py-1 font-medium cursor-pointer ${
                rangeFilter === '7d'
                  ? 'bg-[#164E4A] text-white'
                  : 'text-[#718078] hover:text-[#20332F]'
              }`}
            >
              Last 7 days
            </button>
            <button
              type="button"
              onClick={() => setRangeFilter('all')}
              className={`rounded-md px-2.5 py-1 font-medium cursor-pointer ${
                rangeFilter === 'all'
                  ? 'bg-[#164E4A] text-white'
                  : 'text-[#718078] hover:text-[#20332F]'
              }`}
            >
              This month
            </button>
          </div>
        </div>
      </div>

      {/* Prominent Voice Assistant Hero Banner */}
      <div className="flex flex-col justify-between gap-4 rounded-2xl border border-[#164E4A]/15 bg-[#164E4A] p-5 text-white shadow-sm sm:flex-row sm:items-center">
        <div className="flex items-start gap-4">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-white/10 ring-1 ring-white/15">
            <Mic className="h-6 w-6 text-[#E6A23C]" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-bold">
                Record sales, stock or expenses with your voice
              </h2>
              <span className="rounded-md bg-white/15 px-2 py-0.5 text-[11px] font-medium text-[#E5F0E9]">
                {t.languageBadge}
              </span>
            </div>
            <p className="mt-1 text-xs text-[#E5F0E9]/85 sm:text-sm">
              Try saying: “{t.sampleTeluguPhrase}”
            </p>
          </div>
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-2.5">
          <Link
            href="/dashboard/voice"
            className="inline-flex h-10 items-center gap-2 rounded-xl bg-[#E6A23C] px-4 text-sm font-semibold text-[#20332F] hover:bg-[#d8932d] transition-colors"
          >
            <Mic className="h-4 w-4" />
            Speak to Assistant
          </Link>
        </div>
      </div>

      {/* Top 4 Metric Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#718078]">
              Today’s Sales (Revenue)
            </span>
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#E5F0E9] text-[#164E4A]">
              <IndianRupee className="h-4 w-4" />
            </span>
          </div>
          <p className="mt-2 text-2xl font-bold text-[#20332F] tabular-nums">
            {formatINR(todaySalesTotal)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            Gross billed sales today • Not net profit
          </p>
        </Card>

        <Card>
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#718078]">
              Today’s Expenses
            </span>
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#FEF7EA] text-[#D99A38]">
              <Receipt className="h-4 w-4" />
            </span>
          </div>
          <p className="mt-2 text-2xl font-bold text-[#20332F] tabular-nums">
            {formatINR(todayExpensesTotal)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            Recorded expenses today
          </p>
        </Card>

        <Card>
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#718078]">
              Estimated Profit (Today)
            </span>
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#E5F0E9] text-[#36845B]">
              <TrendingUp className="h-4 w-4" />
            </span>
          </div>
          <p className="mt-2 text-2xl font-bold text-[#36845B] tabular-nums">
            {formatINR(todayEstimatedProfit)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            Est. gross margin • Net after expenses: {formatINR(todayNetAfterExpenses)}
          </p>
        </Card>

        <Card>
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#718078]">
              Pending Payments
            </span>
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#FDF1F0] text-[#C85B52]">
              <Clock className="h-4 w-4" />
            </span>
          </div>
          <p className="mt-2 text-2xl font-bold text-[#20332F] tabular-nums">
            {formatINR(totalPendingPayments)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            Across {pendingCustomers.length} credit customers
          </p>
        </Card>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-6">
        <Card>
          <p className="text-xs font-medium text-[#718078]">Total Sales Revenue</p>
          <p className="mt-1.5 text-xl font-bold text-[#20332F] tabular-nums">
            {formatINR(totalSalesRevenue)}
          </p>
          <p className="mt-1 text-[11px] text-[#718078]">Completed sales</p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-[#718078]">Amount Received</p>
          <p className="mt-1.5 text-xl font-bold text-[#36845B] tabular-nums">
            {formatINR(totalAmountReceived)}
          </p>
          <p className="mt-1 text-[11px] text-[#718078]">Recorded sale payments</p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-[#718078]">Total Expenses</p>
          <p className="mt-1.5 text-xl font-bold text-[#C85B52] tabular-nums">
            {formatINR(totalExpenses)}
          </p>
          <p className="mt-1 text-[11px] text-[#718078]">Active expense records</p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-[#718078]">Estimated Net Balance</p>
          <p className="mt-1.5 text-xl font-bold text-[#164E4A] tabular-nums">
            {formatINR(estimatedNetProfit)}
          </p>
          <p className="mt-1 text-[11px] text-[#718078]">
            Gross margin estimate − expenses
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-[#718078]">Total Products</p>
          <p className="mt-1.5 text-xl font-bold text-[#20332F] tabular-nums">
            {products.length}
          </p>
          <p className="mt-1 text-[11px] text-[#718078]">Active inventory items</p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-[#718078]">Low-Stock Products</p>
          <p className="mt-1.5 text-xl font-bold text-[#D99A38] tabular-nums">
            {lowStockProducts.length}
          </p>
          <p className="mt-1 text-[11px] text-[#718078]">At/below threshold</p>
        </Card>
      </div>

      {/* Quick Actions + AI Business Insight */}
      <div className="grid gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-7 border-[#164E4A]/15 bg-[#E5F0E9]/45">
          <div className="flex items-start gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#164E4A] text-[#E6A23C]">
              <Sparkles className="h-4 w-4" />
            </div>
            <div className="flex-1">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold uppercase tracking-wide text-[#164E4A]">
                  Current Stock Watch
                </span>
                <Badge variant="teal">Live inventory</Badge>
              </div>
              <p className="mt-1.5 text-sm font-medium text-[#20332F] leading-relaxed">
                {stockAlerts.length > 0
                  ? stockAlerts
                      .map((product) =>
                        product.quantity === 0
                          ? `${product.name}: out of stock`
                          : `${product.name}: ${product.quantity} ${product.unit} left (threshold ${product.lowStockThreshold})`
                      )
                      .join(' · ')
                  : 'No products are currently low or out of stock.'}
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Link
                  href="/dashboard/inventory"
                  className="text-xs font-semibold text-[#164E4A] hover:underline"
                >
                  Review Low-Stock Items →
                </Link>
                <span className="text-[#718078]">•</span>
                <Link
                  href="/dashboard/reports"
                  className="text-xs font-semibold text-[#164E4A] hover:underline"
                >
                  Open Full Insights →
                </Link>
              </div>
            </div>
          </div>
        </Card>

        <Card className="lg:col-span-5">
          <h2 className="text-sm font-semibold text-[#20332F]">Quick Actions</h2>
          <p className="mt-0.5 text-xs text-[#718078]">
            Jump directly to frequent counter tasks
          </p>
          <div className="mt-3 grid grid-cols-2 gap-2.5">
            <Link href="/dashboard/voice">
              <Button variant="primary" fullWidth size="sm">
                <Mic className="h-3.5 w-3.5 text-[#E6A23C]" />
                Voice Entry
              </Button>
            </Link>
            <Link href="/dashboard/sales">
              <Button variant="secondary" fullWidth size="sm">
                <Plus className="h-3.5 w-3.5" />
                Add Sale
              </Button>
            </Link>
            <Link href="/dashboard/inventory">
              <Button variant="outline" fullWidth size="sm">
                <Package className="h-3.5 w-3.5" />
                Update Stock
              </Button>
            </Link>
            <Link href="/dashboard/expenses">
              <Button variant="outline" fullWidth size="sm">
                <Receipt className="h-3.5 w-3.5" />
                Log Expense
              </Button>
            </Link>
          </div>
        </Card>
      </div>

      {/* Charts Section */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-[#20332F]">
                Sales Overview
              </h2>
              <p className="text-xs text-[#718078]">
                Daily sales revenue in ₹ INR · Last 7 days
              </p>
            </div>
            <Link
              href="/dashboard/reports"
              className="text-xs font-semibold text-[#164E4A] hover:underline"
            >
              Details
            </Link>
          </div>
          <SalesOverviewChart data={dailySeries} />
        </Card>

        <Card>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-[#20332F]">
                Revenue vs. Expenses
              </h2>
              <p className="text-xs text-[#718078]">
                Daily comparison to keep costs visible
              </p>
            </div>
            <Link
              href="/dashboard/expenses"
              className="text-xs font-semibold text-[#164E4A] hover:underline"
            >
              View Expenses
            </Link>
          </div>
          <RevenueExpenseChart data={dailySeries} />
        </Card>
      </div>

      {/* Bottom 3-Column Operational Grid */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Recent Transactions */}
        <Card className="lg:col-span-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-semibold text-[#20332F]">
              Recent Transactions
            </h2>
            <Link
              href="/dashboard/sales"
              className="inline-flex items-center gap-1 text-xs font-semibold text-[#164E4A] hover:underline"
            >
              All Sales <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="divide-y divide-[#E7E9E3]">
            {recentSales.map((sale) => (
              <div
                key={sale.id}
                className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <p className="truncate text-sm font-medium text-[#20332F]">
                      {sale.items[0]?.productName}
                      {sale.items.length > 1 ? ` +${sale.items.length - 1}` : ''}
                    </p>
                    {sale.source === 'voice' && (
                      <Badge variant="teal">
                        <Mic className="h-3 w-3" />
                        Voice
                      </Badge>
                    )}
                  </div>
                  <p className="mt-0.5 text-xs text-[#718078]">
                    {sale.customerName} • {formatMonthDay(sale.date)} •{' '}
                    {sale.paymentMethod}
                  </p>
                </div>
                <div className="text-right shrink-0">
                  <p className="text-sm font-semibold text-[#20332F] tabular-nums">
                    {formatINR(sale.totalAmount)}
                  </p>
                  <p className="text-[11px] text-[#36845B] tabular-nums">
                    +{formatINR(sale.estimatedProfit)} est.
                  </p>
                </div>
              </div>
            ))}
          </div>
        </Card>

        {/* Low Stock Alerts + Pending Payments */}
        <div className="space-y-6 lg:col-span-4">
          <Card>
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-[#D99A38]" />
                <h2 className="text-base font-semibold text-[#20332F]">
                  Low-Stock Alerts
                </h2>
              </div>
              <Link
                href="/dashboard/inventory"
                className="text-xs font-semibold text-[#164E4A] hover:underline"
              >
                Manage
              </Link>
            </div>
            {stockAlerts.length === 0 ? (
              <p className="text-xs text-[#718078]">All stock levels look healthy.</p>
            ) : (
              <div className="space-y-2.5">
                {stockAlerts.map((item) => (
                  <div
                    key={item.id}
                    className="flex items-center justify-between rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/70 px-3 py-2"
                  >
                    <div className="min-w-0 pr-2">
                      <p className="truncate text-xs font-semibold text-[#20332F]">
                        {item.name}
                      </p>
                      <p className="text-[11px] text-[#718078]">
                        Threshold: {item.lowStockThreshold} {item.unit}
                      </p>
                    </div>
                    <Badge variant={item.quantity === 0 ? 'danger' : 'warning'}>
                      {item.quantity === 0
                        ? 'Out of stock'
                        : `${item.quantity} ${item.unit} left`}
                    </Badge>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card>
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Users className="h-4 w-4 text-[#164E4A]" />
                <h2 className="text-base font-semibold text-[#20332F]">
                  Pending Customer Payments
                </h2>
              </div>
              <Link
                href="/dashboard/customers"
                className="text-xs font-semibold text-[#164E4A] hover:underline"
              >
                Collect
              </Link>
            </div>
            <div className="space-y-2.5">
              {pendingCustomers.map((c) => (
                <div
                  key={c.id}
                  className="flex items-center justify-between rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/70 px-3 py-2"
                >
                  <div>
                    <p className="text-xs font-semibold text-[#20332F]">{c.name}</p>
                    <p className="text-[11px] text-[#718078]">{c.area}</p>
                  </div>
                  <span className="text-xs font-bold text-[#C85B52] tabular-nums">
                    {formatINR(c.pendingAmount)}
                  </span>
                </div>
              ))}
            </div>
          </Card>
        </div>

        {/* Best-Selling Products */}
        <Card className="lg:col-span-3">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-semibold text-[#20332F]">
              Best Sellers
            </h2>
            <Link
              href="/dashboard/reports"
              className="text-xs font-semibold text-[#164E4A] hover:underline"
            >
              Report
            </Link>
          </div>
          <div className="space-y-3.5">
            {bestSellingProducts.map((prod, idx) => (
              <div key={prod.name} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-[#20332F] truncate pr-2">
                    {idx + 1}. {prod.name}
                  </span>
                  <span className="font-semibold text-[#164E4A] tabular-nums shrink-0">
                    {formatINR(prod.revenue)}
                  </span>
                </div>
                <div className="flex items-center justify-between text-[11px] text-[#718078]">
                  <span>{prod.qty} units sold</span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#F8F7F2]">
                  <div
                    className="h-full rounded-full bg-[#23766D]"
                    style={{
                      width: `${Math.min(
                        100,
                        Math.round(
                          (prod.revenue / (bestSellingProducts[0]?.revenue || 1)) * 100
                        )
                      )}%`,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card>
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-[#20332F]">
              Recent Business Activity
            </h2>
            <p className="text-xs text-[#718078]">
              Latest completed sales, recorded expenses and customer payments
            </p>
          </div>
          <Link
            href="/dashboard/reports"
            className="text-xs font-semibold text-[#164E4A] hover:underline"
          >
            View reports
          </Link>
        </div>
        {recentBusinessActivity.length === 0 ? (
          <p className="text-xs text-[#718078]">No business activity is recorded yet.</p>
        ) : (
          <div className="divide-y divide-[#E7E9E3]">
            {recentBusinessActivity.map((activity) => (
              <div
                key={activity.id}
                className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0"
              >
                <div className="min-w-0">
                  <p className="truncate text-xs font-semibold text-[#20332F]">
                    {activity.label}
                  </p>
                  <p className="text-[11px] text-[#718078]">
                    {activity.kind} · {activity.detail} · {formatShortDate(activity.date)}
                  </p>
                </div>
                <p className="shrink-0 text-xs font-bold tabular-nums text-[#164E4A]">
                  {activity.kind === 'Expense' ? '−' : '+'}{formatINR(activity.amount)}
                </p>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
