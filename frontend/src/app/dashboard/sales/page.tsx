'use client';

import React, { useMemo, useState } from 'react';
import Link from 'next/link';
import {
  Mic,
  Plus,
  Search,
  IndianRupee,
  ShoppingBag,
  Eye,
  Calendar,
} from 'lucide-react';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { EmptyState } from '@/components/ui/EmptyState';
import { formatINR, formatShortDate, getTodayISO } from '@/lib/formatters';
import { Sale } from '@/types';

export default function SalesPage() {
  const { sales, products, customers, todaySalesTotal, addSale } =
    useBusinessStore();

  const [search, setSearch] = useState('');
  const [dateFilter, setDateFilter] = useState<'all' | 'today' | 'week'>('all');
  const [productFilter, setProductFilter] = useState('all');
  const [selectedSale, setSelectedSale] = useState<Sale | null>(null);
  const [addModalOpen, setAddModalOpen] = useState(false);

  // Add Sale Form State
  const [formProductId, setFormProductId] = useState(products[0]?.id || '');
  const [formQuantity, setFormQuantity] = useState(1);
  const [formUnitPrice, setFormUnitPrice] = useState(
    products[0]?.sellingPrice || 1500
  );
  const [formCustomerName, setFormCustomerName] = useState('Walk-in Customer');
  const [formPaymentMethod, setFormPaymentMethod] = useState<
    'Cash' | 'UPI' | 'Credit'
  >('UPI');
  const [formAmountPaid, setFormAmountPaid] = useState(
    products[0]?.sellingPrice || 1500
  );
  const [formDate, setFormDate] = useState(getTodayISO());
  const [formNotes, setFormNotes] = useState('');
  const [formError, setFormError] = useState('');
  const today = getTodayISO();
  const weekStartDate = new Date(`${today}T00:00:00`);
  weekStartDate.setDate(weekStartDate.getDate() - 6);
  const weekStart = [
    weekStartDate.getFullYear(),
    String(weekStartDate.getMonth() + 1).padStart(2, '0'),
    String(weekStartDate.getDate()).padStart(2, '0'),
  ].join('-');

  const totalSalesAll = useMemo(
    () => sales.reduce((acc, s) => acc + s.totalAmount, 0),
    [sales]
  );
  const voiceSalesCount = useMemo(
    () => sales.filter((s) => s.source === 'voice').length,
    [sales]
  );

  const productNames = useMemo(() => {
    const set = new Set<string>();
    products.forEach((p) => set.add(p.name));
    sales.forEach((s) => s.items.forEach((i) => set.add(i.productName)));
    return Array.from(set);
  }, [products, sales]);

  const filteredSales = useMemo(() => {
    return sales.filter((sale) => {
      if (dateFilter === 'today' && sale.date !== today) return false;
      if (dateFilter === 'week' && sale.date < weekStart) return false;
      if (
        productFilter !== 'all' &&
        !sale.items.some((i) => i.productName === productFilter)
      ) {
        return false;
      }
      if (search.trim()) {
        const q = search.toLowerCase();
        const matchesId = sale.id.toLowerCase().includes(q);
        const matchesCustomer = sale.customerName.toLowerCase().includes(q);
        const matchesItem = sale.items.some((i) =>
          i.productName.toLowerCase().includes(q)
        );
        if (!matchesId && !matchesCustomer && !matchesItem) return false;
      }
      return true;
    });
  }, [sales, dateFilter, productFilter, search, today, weekStart]);

  const openAddSaleModal = () => {
    const defaultProd = products[0];
    setFormProductId(defaultProd?.id || '');
    setFormQuantity(1);
    setFormUnitPrice(defaultProd?.sellingPrice || 1500);
    setFormAmountPaid(defaultProd?.sellingPrice || 1500);
    setFormCustomerName('Walk-in Customer');
    setFormPaymentMethod('UPI');
    setFormDate(today);
    setFormNotes('');
    setFormError('');
    setAddModalOpen(true);
  };

  const handleProductChange = (prodId: string) => {
    setFormProductId(prodId);
    const prod = products.find((p) => p.id === prodId);
    if (prod) {
      setFormUnitPrice(prod.sellingPrice);
      setFormAmountPaid(formPaymentMethod === 'Credit' ? 0 : prod.sellingPrice);
    }
  };

  const handleCreateSale = (e: React.FormEvent) => {
    e.preventDefault();
    const prod = products.find((p) => p.id === formProductId);
    if (!prod) {
      setFormError('Please select a valid product.');
      return;
    }
    if (formQuantity < 1 || formUnitPrice <= 0) {
      setFormError('Quantity must be at least 1 and price must be greater than 0.');
      return;
    }

    const subtotal = formQuantity * formUnitPrice;
    if (formAmountPaid < 0 || formAmountPaid > subtotal) {
      setFormError('Amount received must be between ₹0 and the total bill.');
      return;
    }
    const estProfit = (formUnitPrice - prod.costPrice) * formQuantity;
    const paymentStatus =
      formAmountPaid >= subtotal
        ? 'Paid'
        : formAmountPaid > 0
          ? 'Partial'
          : 'Pending';
    const matchedCust = customers.find(
      (c) => c.name.toLowerCase() === formCustomerName.trim().toLowerCase()
    );

    addSale({
      date: formDate || today,
      timeLabel: new Date().toLocaleTimeString('en-IN', {
        hour: '2-digit',
        minute: '2-digit',
      }),
      customerId: matchedCust?.id,
      customerName: formCustomerName.trim() || 'Walk-in Customer',
      items: [
        {
          productId: prod.id,
          productName: prod.name,
          quantity: formQuantity,
          unitPrice: formUnitPrice,
          costPrice: prod.costPrice,
          subtotal,
        },
      ],
      totalAmount: subtotal,
      estimatedProfit: estProfit,
      paymentMethod: formPaymentMethod,
      paymentStatus,
      amountPaid: formAmountPaid,
      balanceDue: subtotal - formAmountPaid,
      source: 'manual',
      notes: formNotes.trim() || undefined,
    });

    setAddModalOpen(false);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#20332F]">
            Sales Management
          </h1>
          <p className="mt-1 text-sm text-[#718078]">
            Track daily bills, voice-logged sales, and estimated margins.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link href="/dashboard/voice">
            <Button variant="saffron">
              <Mic className="h-4 w-4" />
              Record Sale with Voice
            </Button>
          </Link>
          <Button variant="primary" onClick={openAddSaleModal}>
            <Plus className="h-4 w-4" />
            Add Sale
          </Button>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <p className="text-xs font-medium text-[#718078]">Today’s Sales</p>
          <p className="mt-1.5 text-2xl font-bold text-[#164E4A] tabular-nums">
            {formatINR(todaySalesTotal)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            {sales.filter((s) => s.date === today).length} bills recorded today
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-[#718078]">
            Total Sales (Sample Period)
          </p>
          <p className="mt-1.5 text-2xl font-bold text-[#20332F] tabular-nums">
            {formatINR(totalSalesAll)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            Across {sales.length} total transactions
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-[#718078]">
            Voice-Recorded Sales
          </p>
          <p className="mt-1.5 text-2xl font-bold text-[#20332F] tabular-nums">
            {voiceSalesCount} / {sales.length}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            Logged via multilingual voice assistant
          </p>
        </Card>
      </div>

      {/* Filters */}
      <Card padding="sm">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div className="relative flex-1 max-w-md">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#718078]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by invoice ID, product, or customer..."
              className="h-9 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/60 pl-9 pr-3 text-xs text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-1.5 rounded-lg border border-[#E7E9E3] bg-[#F8F7F2] px-2.5 py-1.5 text-xs">
              <Calendar className="h-3.5 w-3.5 text-[#718078]" />
              <select
                aria-label="Date filter"
                value={dateFilter}
                onChange={(e) =>
                  setDateFilter(e.target.value as 'all' | 'today' | 'week')
                }
                className="bg-transparent font-medium text-[#20332F] focus:outline-none cursor-pointer"
              >
                <option value="all">All dates</option>
                <option value="today">Today only</option>
                <option value="week">Last 7 days</option>
              </select>
            </div>

            <select
              aria-label="Filter by product"
              value={productFilter}
              onChange={(e) => setProductFilter(e.target.value)}
              className="h-9 rounded-lg border border-[#E7E9E3] bg-[#F8F7F2] px-3 text-xs font-medium text-[#20332F] focus:border-[#164E4A] focus:outline-none cursor-pointer"
            >
              <option value="all">All products</option>
              {productNames.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </div>
        </div>
      </Card>

      {/* Sales Table */}
      <Card padding="none">
        {filteredSales.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={ShoppingBag}
              title="No matching sales found"
              description="Try clearing your search filters or record a new sale."
              action={
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setSearch('');
                    setDateFilter('all');
                    setProductFilter('all');
                  }}
                >
                  Reset Filters
                </Button>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#E7E9E3] bg-[#F8F7F2] text-xs font-semibold text-[#718078]">
                <tr>
                  <th className="px-5 py-3.5">Bill ID & Date</th>
                  <th className="px-5 py-3.5">Products</th>
                  <th className="px-5 py-3.5">Customer</th>
                  <th className="px-5 py-3.5">Payment</th>
                  <th className="px-5 py-3.5">Entry</th>
                  <th className="px-5 py-3.5 text-right">Amount</th>
                  <th className="px-5 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7E9E3]">
                {filteredSales.map((sale) => (
                  <tr
                    key={sale.id}
                    className="hover:bg-[#F8F7F2]/60 transition-colors"
                  >
                    <td className="px-5 py-3.5">
                      <p className="text-xs font-semibold text-[#20332F]">
                        {sale.id}
                      </p>
                      <p className="text-[11px] text-[#718078]">
                        {formatShortDate(sale.date)} • {sale.timeLabel}
                      </p>
                    </td>
                    <td className="px-5 py-3.5">
                      <p className="text-xs font-medium text-[#20332F]">
                        {sale.items
                          .map((i) => `${i.quantity}x ${i.productName}`)
                          .join(', ')}
                      </p>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-[#20332F]">
                      {sale.customerName}
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge
                        variant={
                          sale.paymentStatus === 'Paid'
                            ? 'success'
                            : sale.paymentStatus === 'Partial'
                            ? 'warning'
                            : 'danger'
                        }
                      >
                        {sale.paymentMethod} • {sale.paymentStatus}
                      </Badge>
                    </td>
                    <td className="px-5 py-3.5">
                      {sale.source === 'voice' ? (
                        <Badge variant="teal">
                          <Mic className="h-3 w-3" />
                          Voice
                        </Badge>
                      ) : (
                        <Badge variant="neutral">Manual</Badge>
                      )}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <p className="text-sm font-bold text-[#20332F] tabular-nums">
                        {formatINR(sale.totalAmount)}
                      </p>
                      <p className="text-[11px] text-[#718078] tabular-nums">
                        Received {formatINR(sale.amountPaid ?? (sale.paymentStatus === 'Paid' ? sale.totalAmount : 0))}
                        {' · '}Due {formatINR(sale.balanceDue ?? (sale.totalAmount - (sale.paymentStatus === 'Paid' ? sale.totalAmount : 0)))}
                      </p>
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedSale(sale)}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#E7E9E3] bg-white px-2.5 py-1.5 text-xs font-medium text-[#20332F] hover:bg-[#F8F7F2] cursor-pointer"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        Details
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Sale Details Modal */}
      <Modal
        open={Boolean(selectedSale)}
        onClose={() => setSelectedSale(null)}
        title={selectedSale ? `Sale ${selectedSale.id}` : 'Sale Details'}
        description={
          selectedSale
            ? `${formatShortDate(selectedSale.date)} at ${selectedSale.timeLabel}`
            : ''
        }
      >
        {selectedSale && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] p-3.5 text-xs">
              <div>
                <p className="text-[#718078]">Customer</p>
                <p className="mt-0.5 font-semibold text-[#20332F]">
                  {selectedSale.customerName}
                </p>
              </div>
              <div>
                <p className="text-[#718078]">Payment</p>
                <p className="mt-0.5 font-semibold text-[#20332F]">
                  {selectedSale.paymentMethod} ({selectedSale.paymentStatus})
                </p>
              </div>
              <div>
                <p className="text-[#718078]">Recorded Via</p>
                <p className="mt-0.5 font-semibold text-[#164E4A] capitalize">
                  {selectedSale.source}
                </p>
              </div>
              <div>
                <p className="text-[#718078]">Sale Status</p>
                <p className="mt-0.5 font-semibold text-[#20332F]">
                  {selectedSale.saleStatus || 'Completed'}
                </p>
              </div>
            </div>

            <div className="divide-y divide-[#E7E9E3] rounded-xl border border-[#E7E9E3]">
              {selectedSale.items.map((item, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between px-4 py-3 text-xs"
                >
                  <div>
                    <p className="font-semibold text-[#20332F]">
                      {item.productName}
                    </p>
                    <p className="text-[#718078]">
                      {item.quantity} × {formatINR(item.unitPrice)}
                    </p>
                  </div>
                  <p className="font-bold text-[#20332F] tabular-nums">
                    {formatINR(item.subtotal)}
                  </p>
                </div>
              ))}
            </div>

            <div className="flex items-center justify-between rounded-xl bg-[#E5F0E9]/60 px-4 py-3">
              <div>
                <p className="text-xs text-[#164E4A]">Total Sale Amount</p>
                <p className="text-lg font-bold text-[#164E4A] tabular-nums">
                  {formatINR(selectedSale.totalAmount)}
                </p>
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-lg border border-[#E7E9E3] p-3">
                  <p className="text-[#718078]">Amount Received</p>
                  <p className="mt-1 font-bold text-[#36845B]">
                    {formatINR(selectedSale.amountPaid ?? (selectedSale.paymentStatus === 'Paid' ? selectedSale.totalAmount : 0))}
                  </p>
                </div>
                <div className="rounded-lg border border-[#E7E9E3] p-3">
                  <p className="text-[#718078]">Pending Balance</p>
                  <p className="mt-1 font-bold text-[#C85B52]">
                    {formatINR(selectedSale.balanceDue ?? (selectedSale.totalAmount - (selectedSale.paymentStatus === 'Paid' ? selectedSale.totalAmount : 0)))}
                  </p>
                </div>
              </div>
              <div className="text-right">
                <p className="text-xs text-[#718078]">Estimated Gross Profit</p>
                <p className="text-base font-bold text-[#36845B] tabular-nums">
                  +{formatINR(selectedSale.estimatedProfit)}
                </p>
              </div>
            </div>

            {selectedSale.notes && (
              <p className="text-xs text-[#718078]">
                Note: <span className="text-[#20332F]">{selectedSale.notes}</span>
              </p>
            )}
          </div>
        )}
      </Modal>

      {/* Add Sale Modal */}
      <Modal
        open={addModalOpen}
        onClose={() => setAddModalOpen(false)}
        title="Add New Sale"
        description="Log a customer sale manually (or use the Voice Assistant for hands-free entry)."
      >
        <form onSubmit={handleCreateSale} className="space-y-4">
          <div>
            <label
              htmlFor="sale-product"
              className="block text-xs font-semibold text-[#20332F]"
            >
              Product
            </label>
            <select
              id="sale-product"
              value={formProductId}
              onChange={(e) => handleProductChange(e.target.value)}
              className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
            >
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} — {formatINR(p.sellingPrice)} ({p.quantity} {p.unit} left)
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="sale-qty"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Quantity
              </label>
              <input
                id="sale-qty"
                type="number"
                min={1}
                value={formQuantity}
                onChange={(e) => {
                  const quantity = Number(e.target.value);
                  setFormQuantity(quantity);
                  setFormAmountPaid(
                    formPaymentMethod === 'Credit' ? 0 : quantity * formUnitPrice
                  );
                }}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>
            <div>
              <label
                htmlFor="sale-price"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Unit Selling Price (₹)
              </label>
              <input
                id="sale-price"
                type="number"
                min={1}
                value={formUnitPrice}
                onChange={(e) => {
                  const price = Number(e.target.value);
                  setFormUnitPrice(price);
                  setFormAmountPaid(
                    formPaymentMethod === 'Credit' ? 0 : formQuantity * price
                  );
                }}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="sale-customer"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Customer Name
              </label>
              <input
                id="sale-customer"
                type="text"
                value={formCustomerName}
                onChange={(e) => setFormCustomerName(e.target.value)}
                list="customer-suggestions"
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
              <datalist id="customer-suggestions">
                <option value="Walk-in Customer" />
                {customers.map((c) => (
                  <option key={c.id} value={c.name} />
                ))}
              </datalist>
            </div>
            <div>
              <label
                htmlFor="sale-payment"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Payment Method
              </label>
              <select
                id="sale-payment"
                value={formPaymentMethod}
                onChange={(e) => {
                  const method = e.target.value as 'Cash' | 'UPI' | 'Credit';
                  setFormPaymentMethod(method);
                  setFormAmountPaid(
                    method === 'Credit' ? 0 : formQuantity * formUnitPrice
                  );
                }}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              >
                <option value="UPI">UPI</option>
                <option value="Cash">Cash</option>
                <option value="Credit">Credit (Pending)</option>
              </select>
            </div>
          </div>

          <div>
            <label
              htmlFor="sale-amount-paid"
              className="block text-xs font-semibold text-[#20332F]"
            >
              Amount Received Now (₹)
            </label>
            <input
              id="sale-amount-paid"
              type="number"
              min={0}
              max={formQuantity * formUnitPrice}
              step="0.01"
              value={formAmountPaid}
              onChange={(e) => setFormAmountPaid(Number(e.target.value))}
              className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
            />
            <p className="mt-1 text-[11px] text-[#718078]">
              Pending balance: {formatINR(Math.max(0, formQuantity * formUnitPrice - formAmountPaid))}
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="sale-date"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Sale Date
              </label>
              <input
                id="sale-date"
                type="date"
                value={formDate}
                onChange={(e) => setFormDate(e.target.value)}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>
            <div className="flex flex-col justify-end rounded-lg bg-[#E5F0E9]/60 px-3 py-2">
              <span className="text-[11px] text-[#718078]">Total Bill</span>
              <span className="text-base font-bold text-[#164E4A] tabular-nums">
                {formatINR(formQuantity * formUnitPrice)}
              </span>
            </div>
          </div>

          <div>
            <label
              htmlFor="sale-notes"
              className="block text-xs font-semibold text-[#20332F]"
            >
              Notes (optional)
            </label>
            <input
              id="sale-notes"
              type="text"
              value={formNotes}
              onChange={(e) => setFormNotes(e.target.value)}
              placeholder="e.g., Festive discount or gift box"
              className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
            />
          </div>

          {formError && (
            <p className="text-xs font-medium text-[#C85B52]">{formError}</p>
          )}

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => setAddModalOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit">
              <IndianRupee className="h-4 w-4" />
              Save Sale
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
