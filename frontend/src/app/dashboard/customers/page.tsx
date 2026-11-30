'use client';

import React, { useMemo, useState } from 'react';
import {
  Users,
  Plus,
  Search,
  Phone,
  MapPin,
  IndianRupee,
  CheckCircle2,
} from 'lucide-react';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { EmptyState } from '@/components/ui/EmptyState';
import { formatINR, formatShortDate } from '@/lib/formatters';
import { Customer } from '@/types';

export default function CustomersPage() {
  const {
    customers,
    sales,
    totalPendingPayments,
    addCustomer,
    recordCustomerPayment,
  } = useBusinessStore();

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'pending' | 'settled'>(
    'all'
  );
  const [selectedCustomerId, setSelectedCustomerId] = useState<string>(
    customers[0]?.id || ''
  );

  // Add Customer Modal
  const [addCustOpen, setAddCustOpen] = useState(false);
  const [custName, setCustName] = useState('');
  const [custPhone, setCustPhone] = useState('');
  const [custArea, setCustArea] = useState('');
  const [custDue, setCustDue] = useState(0);
  const [custError, setCustError] = useState('');

  // Record Payment Modal
  const [paymentModalCustomer, setPaymentModalCustomer] =
    useState<Customer | null>(null);
  const [payAmount, setPayAmount] = useState(500);
  const [payMethod, setPayMethod] = useState<'Cash' | 'UPI' | 'Bank Transfer'>(
    'UPI'
  );
  const [payNote, setPayNote] = useState('');
  const [payError, setPayError] = useState('');

  const totalCollected = useMemo(
    () => customers.reduce((sum, c) => sum + c.paidAmount, 0),
    [customers]
  );

  const filteredCustomers = useMemo(() => {
    return customers.filter((c) => {
      if (statusFilter === 'pending' && c.pendingAmount <= 0) return false;
      if (statusFilter === 'settled' && c.pendingAmount > 0) return false;
      if (search.trim()) {
        const q = search.toLowerCase();
        if (
          !c.name.toLowerCase().includes(q) &&
          !c.phone.toLowerCase().includes(q) &&
          !c.area.toLowerCase().includes(q)
        ) {
          return false;
        }
      }
      return true;
    });
  }, [customers, statusFilter, search]);

  const selectedCustomer = useMemo(
    () =>
      customers.find((c) => c.id === selectedCustomerId) ||
      filteredCustomers[0] ||
      null,
    [customers, selectedCustomerId, filteredCustomers]
  );
  const selectedCustomerSales = useMemo(
    () => sales.filter((sale) => sale.customerId === selectedCustomer?.id),
    [sales, selectedCustomer?.id]
  );

  const handleCreateCustomer = (e: React.FormEvent) => {
    e.preventDefault();
    if (!custName.trim() || !custPhone.trim()) {
      setCustError('Customer name and phone number are required.');
      return;
    }
    addCustomer({
      name: custName.trim(),
      phone: custPhone.trim(),
      area: custArea.trim() || 'Local Area',
      initialDue: Math.max(0, Number(custDue) || 0),
    });
    setCustName('');
    setCustPhone('');
    setCustArea('');
    setCustDue(0);
    setCustError('');
    setAddCustOpen(false);
  };

  const openPaymentModal = (customer: Customer) => {
    setPaymentModalCustomer(customer);
    setPayAmount(customer.pendingAmount > 0 ? customer.pendingAmount : 500);
    setPayMethod('UPI');
    setPayNote('');
    setPayError('');
  };

  const handleRecordPayment = (e: React.FormEvent) => {
    e.preventDefault();
    if (!paymentModalCustomer) return;
    if (payAmount <= 0) {
      setPayError('Payment amount must be greater than ₹0.');
      return;
    }
    recordCustomerPayment(paymentModalCustomer.id, {
      amount: Number(payAmount),
      method: payMethod,
      note: payNote.trim() || 'Customer payment received',
    });
    setPaymentModalCustomer(null);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#20332F]">
            Customers & Payments
          </h1>
          <p className="mt-1 text-sm text-[#718078]">
            Manage credit balances, track received payments, and keep friendly
            customer records.
          </p>
        </div>

        <Button onClick={() => setAddCustOpen(true)}>
          <Plus className="h-4 w-4" />
          Add Customer
        </Button>
      </div>

      {/* Summary Cards */}
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <p className="text-xs font-medium text-[#718078]">
            Total Outstanding Amount
          </p>
          <p className="mt-1.5 text-2xl font-bold text-[#C85B52] tabular-nums">
            {formatINR(totalPendingPayments)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            {customers.filter((c) => c.pendingAmount > 0).length} customers with
            pending dues
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-[#718078]">
            Total Paid Amount
          </p>
          <p className="mt-1.5 text-2xl font-bold text-[#36845B] tabular-nums">
            {formatINR(totalCollected)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            Collected across sample accounts
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-[#718078]">Total Customers</p>
          <p className="mt-1.5 text-2xl font-bold text-[#20332F] tabular-nums">
            {customers.length}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            Sample customer directory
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
              placeholder="Search customer by name, phone, or area..."
              className="h-9 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/60 pl-9 pr-3 text-xs text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
            />
          </div>

          <div className="flex rounded-lg border border-[#E7E9E3] bg-[#F8F7F2] p-0.5 text-xs">
            {[
              { key: 'all', label: 'All Customers' },
              { key: 'pending', label: 'Pending Due' },
              { key: 'settled', label: 'Settled' },
            ].map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() =>
                  setStatusFilter(tab.key as 'all' | 'pending' | 'settled')
                }
                className={`rounded-md px-3 py-1 font-medium cursor-pointer ${
                  statusFilter === tab.key
                    ? 'bg-[#164E4A] text-white'
                    : 'text-[#718078] hover:text-[#20332F]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>
      </Card>

      {/* Master-Detail Split View */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Customer List */}
        <Card className="lg:col-span-7" padding="none">
          {filteredCustomers.length === 0 ? (
            <div className="p-6">
              <EmptyState
                icon={Users}
                title="No customers match your search"
                description="Try clearing filters or add a new customer."
              />
            </div>
          ) : (
            <div className="divide-y divide-[#E7E9E3]">
              {filteredCustomers.map((customer) => {
                const isSelected = selectedCustomer?.id === customer.id;
                return (
                  <div
                    key={customer.id}
                    onClick={() => setSelectedCustomerId(customer.id)}
                    className={`flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between cursor-pointer transition-colors ${
                      isSelected ? 'bg-[#E5F0E9]/55' : 'hover:bg-[#F8F7F2]/70'
                    }`}
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <p className="text-sm font-semibold text-[#20332F]">
                          {customer.name}
                        </p>
                        <Badge
                          variant={
                            customer.pendingAmount > 0 ? 'warning' : 'success'
                          }
                        >
                          {customer.pendingAmount > 0 ? 'Pending' : 'Settled'}
                        </Badge>
                      </div>
                      <p className="mt-1 text-xs text-[#718078]">
                        {customer.phone} • {customer.area}
                      </p>
                    </div>

                    <div className="flex items-center justify-between gap-4 sm:justify-end">
                      <div className="text-left sm:text-right">
                        <p className="text-[11px] text-[#718078]">
                          Pending Balance
                        </p>
                        <p
                          className={`text-sm font-bold tabular-nums ${
                            customer.pendingAmount > 0
                              ? 'text-[#C85B52]'
                              : 'text-[#36845B]'
                          }`}
                        >
                          {formatINR(customer.pendingAmount)}
                        </p>
                      </div>

                      <Button
                        size="sm"
                        variant={
                          customer.pendingAmount > 0 ? 'primary' : 'outline'
                        }
                        onClick={(e) => {
                          e.stopPropagation();
                          openPaymentModal(customer);
                        }}
                      >
                        Record Payment
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Card>

        {/* Customer Detail & Payment History */}
        <Card className="lg:col-span-5">
          {selectedCustomer ? (
            <div className="space-y-5">
              <div className="flex items-start justify-between gap-3 border-b border-[#E7E9E3] pb-4">
                <div>
                  <h2 className="text-lg font-bold text-[#20332F]">
                    {selectedCustomer.name}
                  </h2>
                  <div className="mt-1.5 space-y-1 text-xs text-[#718078]">
                    <p className="flex items-center gap-1.5">
                      <Phone className="h-3.5 w-3.5" />
                      {selectedCustomer.phone}
                    </p>
                    <p className="flex items-center gap-1.5">
                      <MapPin className="h-3.5 w-3.5" />
                      {selectedCustomer.area}
                    </p>
                  </div>
                </div>
                <Button
                  size="sm"
                  onClick={() => openPaymentModal(selectedCustomer)}
                >
                  <IndianRupee className="h-3.5 w-3.5" />
                  Collect
                </Button>
              </div>

              <div className="grid grid-cols-3 gap-2.5 text-center">
                <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] p-2.5">
                  <p className="text-[11px] text-[#718078]">Total Billed</p>
                  <p className="mt-0.5 text-sm font-bold text-[#20332F] tabular-nums">
                    {formatINR(selectedCustomer.totalBilled)}
                  </p>
                </div>
                <div className="rounded-xl border border-[#E7E9E3] bg-[#E5F0E9]/60 p-2.5">
                  <p className="text-[11px] text-[#164E4A]">Paid</p>
                  <p className="mt-0.5 text-sm font-bold text-[#36845B] tabular-nums">
                    {formatINR(selectedCustomer.paidAmount)}
                  </p>
                </div>
                <div className="rounded-xl border border-[#E7E9E3] bg-[#FEF7EA] p-2.5">
                  <p className="text-[11px] text-[#9E6814]">Pending</p>
                  <p className="mt-0.5 text-sm font-bold text-[#C85B52] tabular-nums">
                    {formatINR(selectedCustomer.pendingAmount)}
                  </p>
                </div>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-[#718078]">
                  Purchase History
                </h3>
                {selectedCustomerSales.length === 0 ? (
                  <p className="mt-3 text-xs text-[#718078]">
                    No completed purchases recorded for this customer.
                  </p>
                ) : (
                  <div className="mt-3 space-y-2.5">
                    {selectedCustomerSales.map((sale) => (
                      <div
                        key={sale.id}
                        className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2]/60 px-3.5 py-2.5 text-xs"
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div>
                            <p className="font-semibold text-[#20332F]">
                              {sale.id} · {formatShortDate(sale.date)}
                            </p>
                            <p className="mt-1 text-[11px] text-[#718078]">
                              {sale.items
                                .map((item) => `${item.quantity} × ${item.productName}`)
                                .join(', ')}
                            </p>
                          </div>
                          <p className="shrink-0 font-bold text-[#20332F]">
                            {formatINR(sale.totalAmount)}
                          </p>
                        </div>
                        <p className="mt-1 text-[11px] text-[#718078]">
                          Received {formatINR(sale.amountPaid ?? 0)} · Due{' '}
                          {formatINR(sale.balanceDue ?? 0)}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-[#718078]">
                  Payment History
                </h3>
                {selectedCustomer.payments.length === 0 ? (
                  <p className="mt-3 text-xs text-[#718078]">
                    No payments recorded yet for this customer.
                  </p>
                ) : (
                  <div className="mt-3 space-y-2.5">
                    {selectedCustomer.payments.map((pay) => (
                      <div
                        key={pay.id}
                        className="flex items-center justify-between rounded-xl border border-[#E7E9E3] bg-[#F8F7F2]/60 px-3.5 py-2.5 text-xs"
                      >
                        <div className="flex items-start gap-2.5">
                          <CheckCircle2 className="mt-0.5 h-4 w-4 text-[#36845B]" />
                          <div>
                            <p className="font-semibold text-[#20332F]">
                              {pay.note}
                            </p>
                            <p className="text-[11px] text-[#718078]">
                              {formatShortDate(pay.date)} • {pay.method}
                            </p>
                          </div>
                        </div>
                        <span className="font-bold text-[#36845B] tabular-nums">
                          +{formatINR(pay.amount)}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ) : (
            <EmptyState
              icon={Users}
              title="Select a customer"
              description="Choose a customer from the list to view balances and payment history."
            />
          )}
        </Card>
      </div>

      {/* Add Customer Modal */}
      <Modal
        open={addCustOpen}
        onClose={() => setAddCustOpen(false)}
        title="Add Customer"
        description="Save a regular or credit customer in your sample directory."
      >
        <form onSubmit={handleCreateCustomer} className="space-y-4">
          <div>
            <label
              htmlFor="cust-name"
              className="block text-xs font-semibold text-[#20332F]"
            >
              Customer Name
            </label>
            <input
              id="cust-name"
              type="text"
              value={custName}
              onChange={(e) => setCustName(e.target.value)}
              placeholder="e.g., Madhavi Latha"
              className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="cust-phone"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Phone Number
              </label>
              <input
                id="cust-phone"
                type="text"
                value={custPhone}
                onChange={(e) => setCustPhone(e.target.value)}
                placeholder="+91 98480..."
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>
            <div>
              <label
                htmlFor="cust-due"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Opening Pending Due (₹)
              </label>
              <input
                id="cust-due"
                type="number"
                min={0}
                value={custDue}
                onChange={(e) => setCustDue(Number(e.target.value))}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>
          </div>
          <div>
            <label
              htmlFor="cust-area"
              className="block text-xs font-semibold text-[#20332F]"
            >
              Locality / Area
            </label>
            <input
              id="cust-area"
              type="text"
              value={custArea}
              onChange={(e) => setCustArea(e.target.value)}
              placeholder="e.g., Governorpet, Vijayawada"
              className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
            />
          </div>
          {custError && (
            <p className="text-xs font-medium text-[#C85B52]">{custError}</p>
          )}
          <div className="flex justify-end gap-2.5 pt-2">
            <Button variant="outline" onClick={() => setAddCustOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Add Customer</Button>
          </div>
        </form>
      </Modal>

      {/* Record Payment Modal */}
      <Modal
        open={Boolean(paymentModalCustomer)}
        onClose={() => setPaymentModalCustomer(null)}
        title={
          paymentModalCustomer
            ? `Record Payment — ${paymentModalCustomer.name}`
            : 'Record Payment'
        }
        description={
          paymentModalCustomer
            ? `Current pending balance: ${formatINR(
                paymentModalCustomer.pendingAmount
              )}`
            : ''
        }
      >
        <form onSubmit={handleRecordPayment} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="pay-amount"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Amount Received (₹)
              </label>
              <input
                id="pay-amount"
                type="number"
                min={1}
                value={payAmount}
                onChange={(e) => setPayAmount(Number(e.target.value))}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>
            <div>
              <label
                htmlFor="pay-method"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Method
              </label>
              <select
                id="pay-method"
                value={payMethod}
                onChange={(e) =>
                  setPayMethod(
                    e.target.value as 'Cash' | 'UPI' | 'Bank Transfer'
                  )
                }
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              >
                <option value="UPI">UPI</option>
                <option value="Cash">Cash</option>
                <option value="Bank Transfer">Bank Transfer</option>
              </select>
            </div>
          </div>
          <div>
            <label
              htmlFor="pay-note"
              className="block text-xs font-semibold text-[#20332F]"
            >
              Note
            </label>
            <input
              id="pay-note"
              type="text"
              value={payNote}
              onChange={(e) => setPayNote(e.target.value)}
              placeholder="e.g., Cleared remaining saree balance"
              className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
            />
          </div>
          {payError && (
            <p className="text-xs font-medium text-[#C85B52]">{payError}</p>
          )}
          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => setPaymentModalCustomer(null)}
            >
              Cancel
            </Button>
            <Button type="submit">Save Payment</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
