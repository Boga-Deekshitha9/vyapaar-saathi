'use client';

import React, { useMemo, useState } from 'react';
import Link from 'next/link';
import { Mic, Plus, Receipt, Search, Calendar } from 'lucide-react';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { EmptyState } from '@/components/ui/EmptyState';
import { formatINR, formatShortDate, getTodayISO } from '@/lib/formatters';
import { ExpenseCategory } from '@/types';

const EXPENSE_CATEGORIES: ExpenseCategory[] = [
  'Stock purchase',
  'Transport',
  'Rent',
  'Electricity',
  'Packaging',
  'Marketing',
  'Other',
];

export default function ExpensesPage() {
  const { expenses, todayExpensesTotal, addExpense } = useBusinessStore();
  const today = getTodayISO();

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState<'all' | ExpenseCategory>('all');
  const [dateFilter, setDateFilter] = useState<'all' | 'today'>('all');
  const [modalOpen, setModalOpen] = useState(false);

  // Add Expense Form
  const [amount, setAmount] = useState(500);
  const [category, setCategory] = useState<ExpenseCategory>('Transport');
  const [description, setDescription] = useState('');
  const [date, setDate] = useState(today);
  const [paymentMethod, setPaymentMethod] = useState<
    'Cash' | 'UPI' | 'Bank Transfer'
  >('Cash');
  const [error, setError] = useState('');

  const totalExpensesAll = useMemo(
    () => expenses.reduce((sum, e) => sum + e.amount, 0),
    [expenses]
  );

  const categorySummary = useMemo(() => {
    const map = new Map<ExpenseCategory, number>();
    EXPENSE_CATEGORIES.forEach((c) => map.set(c, 0));
    expenses.forEach((e) => {
      map.set(e.category, (map.get(e.category) || 0) + e.amount);
    });
    return Array.from(map.entries())
      .map(([cat, total]) => ({ category: cat, total }))
      .sort((a, b) => b.total - a.total);
  }, [expenses]);

  const filteredExpenses = useMemo(() => {
    return expenses.filter((exp) => {
      if (dateFilter === 'today' && exp.date !== today) return false;
      if (categoryFilter !== 'all' && exp.category !== categoryFilter) return false;
      if (search.trim()) {
        const q = search.toLowerCase();
        if (
          !exp.description.toLowerCase().includes(q) &&
          !exp.category.toLowerCase().includes(q)
        ) {
          return false;
        }
      }
      return true;
    });
  }, [expenses, dateFilter, categoryFilter, search, today]);

  const handleOpenAdd = () => {
    setAmount(500);
    setCategory('Transport');
    setDescription('');
    setDate(today);
    setPaymentMethod('Cash');
    setError('');
    setModalOpen(true);
  };

  const handleCreateExpense = (e: React.FormEvent) => {
    e.preventDefault();
    if (amount <= 0 || !description.trim()) {
      setError('Please enter a positive amount and a brief description.');
      return;
    }
    addExpense({
      amount: Number(amount),
      category,
      description: description.trim(),
      date: date || today,
      paymentMethod,
      source: 'manual',
    });
    setModalOpen(false);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#20332F]">
            Expense Management
          </h1>
          <p className="mt-1 text-sm text-[#718078]">
            Keep track of stock purchases, transport, rent, electricity and packaging.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link href="/dashboard/voice">
            <Button variant="secondary">
              <Mic className="h-4 w-4" />
              Log via Voice
            </Button>
          </Link>
          <Button onClick={handleOpenAdd}>
            <Plus className="h-4 w-4" />
            Add Expense
          </Button>
        </div>
      </div>

      {/* Top Metrics */}
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <p className="text-xs font-medium text-[#718078]">Today’s Expenses</p>
          <p className="mt-1.5 text-2xl font-bold text-[#20332F] tabular-nums">
            {formatINR(todayExpensesTotal)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            {expenses.filter((e) => e.date === today).length} entries today
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-[#718078]">
            Total Expenses (Sample Period)
          </p>
          <p className="mt-1.5 text-2xl font-bold text-[#C85B52] tabular-nums">
            {formatINR(totalExpensesAll)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            Across {expenses.length} expense records
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-[#718078]">Top Expense Head</p>
          <p className="mt-1.5 text-2xl font-bold text-[#164E4A]">
            {categorySummary[0]?.category || '—'}
          </p>
          <p className="mt-1 text-xs text-[#718078] tabular-nums">
            {formatINR(categorySummary[0]?.total || 0)} total
          </p>
        </Card>
      </div>

      {/* Category Pills */}
      <Card>
        <h2 className="text-sm font-semibold text-[#20332F]">
          Expense Categories
        </h2>
        <div className="mt-3 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          {categorySummary.map((item) => (
            <button
              key={item.category}
              type="button"
              onClick={() =>
                setCategoryFilter(
                  categoryFilter === item.category ? 'all' : item.category
                )
              }
              className={`flex items-center justify-between rounded-xl border px-3.5 py-2.5 text-left text-xs transition-colors cursor-pointer ${
                categoryFilter === item.category
                  ? 'border-[#164E4A] bg-[#E5F0E9]/70'
                  : 'border-[#E7E9E3] bg-[#F8F7F2]/60 hover:bg-[#F8F7F2]'
              }`}
            >
              <span className="font-medium text-[#20332F]">{item.category}</span>
              <span className="font-bold text-[#164E4A] tabular-nums">
                {formatINR(item.total)}
              </span>
            </button>
          ))}
        </div>
      </Card>

      {/* Filters */}
      <Card padding="sm">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div className="relative flex-1 max-w-md">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#718078]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search expenses by description or category..."
              className="h-9 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/60 pl-9 pr-3 text-xs text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-1.5 rounded-lg border border-[#E7E9E3] bg-[#F8F7F2] px-2.5 py-1.5 text-xs">
              <Calendar className="h-3.5 w-3.5 text-[#718078]" />
              <select
                aria-label="Filter expenses by date"
                value={dateFilter}
                onChange={(e) =>
                  setDateFilter(e.target.value as 'all' | 'today')
                }
                className="bg-transparent font-medium text-[#20332F] focus:outline-none cursor-pointer"
              >
                <option value="all">All dates</option>
                <option value="today">Today only</option>
              </select>
            </div>

            <select
              aria-label="Filter expenses by category"
              value={categoryFilter}
              onChange={(e) =>
                setCategoryFilter(e.target.value as 'all' | ExpenseCategory)
              }
              className="h-9 rounded-lg border border-[#E7E9E3] bg-[#F8F7F2] px-3 text-xs font-medium text-[#20332F] focus:border-[#164E4A] focus:outline-none cursor-pointer"
            >
              <option value="all">All categories</option>
              {EXPENSE_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>
        </div>
      </Card>

      {/* Expenses List */}
      <Card padding="none">
        {filteredExpenses.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={Receipt}
              title="No expenses found"
              description="Clear filters or add a new expense entry."
              action={
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setSearch('');
                    setCategoryFilter('all');
                    setDateFilter('all');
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
                  <th className="px-5 py-3.5">Date</th>
                  <th className="px-5 py-3.5">Category</th>
                  <th className="px-5 py-3.5">Description</th>
                  <th className="px-5 py-3.5">Payment Method</th>
                  <th className="px-5 py-3.5 text-right">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7E9E3]">
                {filteredExpenses.map((exp) => (
                  <tr
                    key={exp.id}
                    className="hover:bg-[#F8F7F2]/60 transition-colors"
                  >
                    <td className="px-5 py-3.5 text-xs text-[#718078] whitespace-nowrap">
                      {formatShortDate(exp.date)}
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge variant="neutral">{exp.category}</Badge>
                    </td>
                    <td className="px-5 py-3.5 text-xs font-medium text-[#20332F]">
                      {exp.description}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-[#718078]">
                      {exp.paymentMethod}
                    </td>
                    <td className="px-5 py-3.5 text-right text-sm font-bold text-[#20332F] tabular-nums">
                      {formatINR(exp.amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Add Expense Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Add Expense"
        description="Record a business expense in INR."
      >
        <form onSubmit={handleCreateExpense} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="exp-amount"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Amount (₹)
              </label>
              <input
                id="exp-amount"
                type="number"
                min={1}
                value={amount}
                onChange={(e) => setAmount(Number(e.target.value))}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="exp-category"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Category
              </label>
              <select
                id="exp-category"
                value={category}
                onChange={(e) => setCategory(e.target.value as ExpenseCategory)}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              >
                {EXPENSE_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label
              htmlFor="exp-desc"
              className="block text-xs font-semibold text-[#20332F]"
            >
              Description
            </label>
            <input
              id="exp-desc"
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g., Auto transport for saree stock"
              className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="exp-date"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Date
              </label>
              <input
                id="exp-date"
                type="date"
                value={date}
                onChange={(e) => setDate(e.target.value)}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="exp-method"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Payment Method
              </label>
              <select
                id="exp-method"
                value={paymentMethod}
                onChange={(e) =>
                  setPaymentMethod(
                    e.target.value as 'Cash' | 'UPI' | 'Bank Transfer'
                  )
                }
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              >
                <option value="Cash">Cash</option>
                <option value="UPI">UPI</option>
                <option value="Bank Transfer">Bank Transfer</option>
              </select>
            </div>
          </div>

          {error && <p className="text-xs font-medium text-[#C85B52]">{error}</p>}

          <div className="flex justify-end gap-2.5 pt-2">
            <Button variant="outline" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Save Expense</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
