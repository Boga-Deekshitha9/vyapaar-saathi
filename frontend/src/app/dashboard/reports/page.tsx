'use client';

import React, { useMemo } from 'react';
import {
  Info,
  Sparkles,
  TrendingUp,
  TrendingDown,
  Package,
  Clock,
} from 'lucide-react';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import {
  SalesProfitTrendChart,
  ExpenseCategoryChart,
} from '@/components/reports/ReportsCharts';
import { formatINR, formatMonthDay, getTodayISO } from '@/lib/formatters';

export default function ReportsPage() {
  const {
    activeBusiness,
    sales,
    expenses,
    products,
    customers,
    todaySalesTotal,
    totalPendingPayments,
  } = useBusinessStore();
  const today = getTodayISO();
  const todayDate = new Date(`${today}T00:00:00`);
  const weekDays = useMemo(
    () =>
      Array.from({ length: 7 }, (_, index) => {
        const date = new Date(todayDate);
        date.setDate(todayDate.getDate() - 6 + index);
        return [
          date.getFullYear(),
          String(date.getMonth() + 1).padStart(2, '0'),
          String(date.getDate()).padStart(2, '0'),
        ].join('-');
      }),
    [today]
  );
  const weekStart = weekDays[0];
  const completedSales = sales.filter((sale) => sale.saleStatus !== 'Cancelled');

  const weeklySalesTotal = useMemo(
    () =>
      completedSales
        .filter((sale) => sale.date >= weekStart)
        .reduce((sum, sale) => sum + sale.totalAmount, 0),
    [completedSales, weekStart]
  );

  const weeklyGrossProfit = useMemo(
    () =>
      completedSales
        .filter((sale) => sale.date >= weekStart)
        .reduce((sum, sale) => sum + sale.estimatedProfit, 0),
    [completedSales, weekStart]
  );

  const totalExpensesAll = useMemo(
    () => expenses.reduce((sum, e) => sum + e.amount, 0),
    [expenses]
  );

  const monthlySalesTotal = useMemo(
    () =>
      completedSales
        .filter((sale) => sale.date.slice(0, 7) === today.slice(0, 7))
        .reduce((sum, sale) => sum + sale.totalAmount, 0),
    [completedSales, today]
  );

  const dailySalesProfitSeries = useMemo(() => {
    return weekDays.map((iso) => {
      const daySales = completedSales
        .filter((s) => s.date === iso)
        .reduce((sum, s) => sum + s.totalAmount, 0);
      const dayProfit = completedSales
        .filter((s) => s.date === iso)
        .reduce((sum, s) => sum + s.estimatedProfit, 0);
      return {
        label: formatMonthDay(iso),
        sales: daySales,
        profit: dayProfit,
      };
    });
  }, [completedSales, weekDays]);

  const expenseBreakdown = useMemo(() => {
    const map = new Map<string, number>();
    expenses.forEach((e) => {
      map.set(e.category, (map.get(e.category) || 0) + e.amount);
    });
    return Array.from(map.entries())
      .map(([category, amount]) => ({ category, amount }))
      .sort((a, b) => b.amount - a.amount);
  }, [expenses]);

  const productPerformance = useMemo(() => {
    const soldMap = new Map<string, { qty: number; revenue: number }>();
    completedSales.forEach((sale) => {
      sale.items.forEach((item) => {
        const cur = soldMap.get(item.productName) || { qty: 0, revenue: 0 };
        cur.qty += item.quantity;
        cur.revenue += item.subtotal;
        soldMap.set(item.productName, cur);
      });
    });

    const ranked = products.map((p) => {
      const perf = soldMap.get(p.name) || { qty: 0, revenue: 0 };
      return {
        ...p,
        soldQty: perf.qty,
        soldRevenue: perf.revenue,
      };
    });

    return {
      bestSelling: [...ranked]
        .sort((a, b) => b.soldRevenue - a.soldRevenue)
        .slice(0, 4),
      slowMoving: [...ranked]
        .sort((a, b) => a.soldQty - b.soldQty)
        .slice(0, 4),
    };
  }, [products, completedSales]);

  const inventoryValuation = useMemo(() => {
    const costValue = products.reduce(
      (sum, p) => sum + p.costPrice * p.quantity,
      0
    );
    const retailValue = products.reduce(
      (sum, p) => sum + p.sellingPrice * p.quantity,
      0
    );
    return { costValue, retailValue };
  }, [products]);

  const pendingCustomers = useMemo(
    () => customers.filter((c) => c.pendingAmount > 0),
    [customers]
  );
  const lowStockProducts = products.filter(
    (product) =>
      product.quantity > 0 && product.quantity <= product.lowStockThreshold
  );
  const topProduct = productPerformance.bestSelling[0];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#20332F]">
            Business Insights & Reports
          </h1>
          <p className="mt-1 text-sm text-[#718078]">
            Revenue, expense breakdown, product velocity, and estimated profit for{' '}
            {activeBusiness.name}.
          </p>
        </div>
        <Badge variant="teal">Live business records</Badge>
      </div>

      {/* Transparency Notice */}
      <div className="flex items-start gap-2.5 rounded-xl border border-[#164E4A]/15 bg-[#E5F0E9]/60 px-4 py-3 text-xs text-[#164E4A]">
        <Info className="mt-0.5 h-4 w-4 shrink-0" />
        <span>
          Revenue, expenses, payments, stock and customer figures are derived
          from this business&apos;s backend records. Gross profit is estimated
          from sale-time purchase costs; operating profit subtracts recorded
          expenses only.
        </span>
      </div>

      {/* Top 4 Period Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <p className="text-xs font-medium text-[#718078]">
            Sales Revenue (Today)
          </p>
          <p className="mt-2 text-2xl font-bold text-[#20332F] tabular-nums">
            {formatINR(todaySalesTotal)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">From completed sales today</p>
        </Card>

        <Card>
          <p className="text-xs font-medium text-[#718078]">
            Sales Revenue (Last 7 Days)
          </p>
          <p className="mt-2 text-2xl font-bold text-[#164E4A] tabular-nums">
            {formatINR(weeklySalesTotal)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            From completed sales in the selected period
          </p>
        </Card>

        <Card>
          <p className="text-xs font-medium text-[#718078]">
            Sales Revenue (This Month)
          </p>
          <p className="mt-2 text-2xl font-bold text-[#20332F] tabular-nums">
            {formatINR(monthlySalesTotal)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            From completed sales this calendar month
          </p>
        </Card>

        <Card>
          <p className="text-xs font-medium text-[#718078]">
            Estimated Gross Profit (Last 7 Days)
          </p>
          <p className="mt-2 text-2xl font-bold text-[#36845B] tabular-nums">
            {formatINR(weeklyGrossProfit)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            Total expenses logged: {formatINR(totalExpensesAll)}
          </p>
        </Card>
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <div className="mb-4">
            <h2 className="text-base font-semibold text-[#20332F]">
              Daily Sales vs. Estimated Gross Profit
            </h2>
            <p className="text-xs text-[#718078]">
              Revenue less sale-time purchase cost, grouped by sale date
            </p>
          </div>
          <SalesProfitTrendChart data={dailySalesProfitSeries} />
        </Card>

        <Card>
          <div className="mb-4">
            <h2 className="text-base font-semibold text-[#20332F]">
              Expense Breakdown by Category
            </h2>
            <p className="text-xs text-[#718078]">
              Where business cash is being spent (INR)
            </p>
          </div>
          <ExpenseCategoryChart data={expenseBreakdown} />
        </Card>
      </div>

      {/* Product Velocity + Inventory & Credit Trends */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Best-Selling Products */}
        <Card className="lg:col-span-4">
          <div className="mb-3 flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-[#36845B]" />
            <h2 className="text-base font-semibold text-[#20332F]">
              Best-Selling Products
            </h2>
          </div>
          <div className="divide-y divide-[#E7E9E3]">
            {productPerformance.bestSelling.map((p) => (
              <div key={p.id} className="flex items-center justify-between py-2.5">
                <div className="min-w-0 pr-2">
                  <p className="truncate text-xs font-semibold text-[#20332F]">
                    {p.name}
                  </p>
                  <p className="text-[11px] text-[#718078]">
                    {p.soldQty} {p.unit} sold
                  </p>
                </div>
                <span className="text-xs font-bold text-[#164E4A] tabular-nums">
                  {formatINR(p.soldRevenue)}
                </span>
              </div>
            ))}
          </div>
        </Card>

        {/* Slow-Moving Products */}
        <Card className="lg:col-span-4">
          <div className="mb-3 flex items-center gap-2">
            <TrendingDown className="h-4 w-4 text-[#D99A38]" />
            <h2 className="text-base font-semibold text-[#20332F]">
              Slow-Moving Products
            </h2>
          </div>
          <div className="divide-y divide-[#E7E9E3]">
            {productPerformance.slowMoving.map((p) => (
              <div key={p.id} className="flex items-center justify-between py-2.5">
                <div className="min-w-0 pr-2">
                  <p className="truncate text-xs font-semibold text-[#20332F]">
                    {p.name}
                  </p>
                  <p className="text-[11px] text-[#718078]">
                    {p.quantity} {p.unit} in stock
                  </p>
                </div>
                <Badge variant="neutral">{p.soldQty} sold</Badge>
              </div>
            ))}
          </div>
        </Card>

        {/* Inventory & Credit Summary */}
        <Card className="lg:col-span-4 space-y-4">
          <div>
            <div className="flex items-center gap-2">
              <Package className="h-4 w-4 text-[#164E4A]" />
              <h2 className="text-base font-semibold text-[#20332F]">
                Inventory Trends
              </h2>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs">
              <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] p-3">
                <p className="text-[#718078]">Stock Cost Value</p>
                <p className="mt-1 text-sm font-bold text-[#20332F] tabular-nums">
                  {formatINR(inventoryValuation.costValue)}
                </p>
              </div>
              <div className="rounded-xl border border-[#E7E9E3] bg-[#E5F0E9]/60 p-3">
                <p className="text-[#164E4A]">Retail Value</p>
                <p className="mt-1 text-sm font-bold text-[#164E4A] tabular-nums">
                  {formatINR(inventoryValuation.retailValue)}
                </p>
              </div>
            </div>
          </div>

          <div className="border-t border-[#E7E9E3] pt-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Clock className="h-4 w-4 text-[#C85B52]" />
                <h3 className="text-sm font-semibold text-[#20332F]">
                  Outstanding Payments
                </h3>
              </div>
              <span className="text-sm font-bold text-[#C85B52] tabular-nums">
                {formatINR(totalPendingPayments)}
              </span>
            </div>
            <p className="mt-1 text-xs text-[#718078]">
              {pendingCustomers.length} customers currently hold credit balances.
            </p>
          </div>
        </Card>
      </div>

      {/* AI Recommendations */}
      <Card className="border-[#164E4A]/15 bg-[#E5F0E9]/45">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-[#164E4A]" />
          <h2 className="text-base font-semibold text-[#20332F]">
            Operational Insights
          </h2>
        </div>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-[#E7E9E3] bg-white p-4">
            <Badge variant="teal">Stock Watch</Badge>
            <p className="mt-2 text-xs leading-relaxed text-[#20332F]">
              {lowStockProducts.length > 0
                ? `Below threshold: ${lowStockProducts
                    .map((product) => `${product.name} (${product.quantity} ${product.unit})`)
                    .join(', ')}.`
                : 'No active products are currently at or below their reorder threshold.'}
            </p>
          </div>
          <div className="rounded-xl border border-[#E7E9E3] bg-white p-4">
            <Badge variant="saffron">Cashflow Reminder</Badge>
            <p className="mt-2 text-xs leading-relaxed text-[#20332F]">
              {formatINR(totalPendingPayments)} is outstanding across{' '}
              {pendingCustomers.length} customer accounts.
            </p>
          </div>
          <div className="rounded-xl border border-[#E7E9E3] bg-white p-4">
            <Badge variant="success">Top Recorded Product</Badge>
            <p className="mt-2 text-xs leading-relaxed text-[#20332F]">
              {topProduct
                ? `${topProduct.name}: ${topProduct.soldQty} units and ${formatINR(topProduct.soldRevenue)} in recorded sales.`
                : 'No completed product sales are available for this period.'}
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}
