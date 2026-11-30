'use client';

import React, { useState } from 'react';
import {
  CheckCircle2,
  Edit3,
  RotateCcw,
  Check,
  X,
  Package,
  Receipt,
  ShoppingBag,
} from 'lucide-react';
import { VoiceDraftAction } from '@/types';
import { formatINR, formatShortDate } from '@/lib/formatters';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';

interface VoiceConfirmationCardProps {
  messageId: string;
  draft: VoiceDraftAction;
  status?: 'pending' | 'confirmed' | 'cancelled';
  onConfirm: (messageId: string) => void;
  onUpdateDraft: (messageId: string, updated: VoiceDraftAction) => void;
  onDiscard: (messageId: string) => void;
}

export function VoiceConfirmationCard({
  messageId,
  draft,
  status = 'pending',
  onConfirm,
  onUpdateDraft,
  onDiscard,
}: VoiceConfirmationCardProps) {
  const [isEditing, setIsEditing] = useState(false);

  // Local edit states
  const [productName, setProductName] = useState(
    draft.intent === 'record_sale' || draft.intent === 'add_inventory'
      ? draft.productName
      : ''
  );
  const [quantity, setQuantity] = useState(
    draft.intent === 'record_sale'
      ? draft.quantity
      : draft.intent === 'add_inventory'
      ? draft.quantityToAdd
      : 1
  );
  const [unitPrice, setUnitPrice] = useState(
    draft.intent === 'record_sale' || draft.intent === 'add_inventory'
      ? draft.unitPrice
      : 0
  );
  const [paymentMethod, setPaymentMethod] = useState<'Cash' | 'UPI' | 'Credit'>(
    draft.intent === 'record_sale' ? draft.paymentMethod : 'UPI'
  );
  const [expenseAmount, setExpenseAmount] = useState(
    draft.intent === 'record_expense' ? draft.amount : 0
  );
  const [expenseDesc, setExpenseDesc] = useState(
    draft.intent === 'record_expense' ? draft.description : ''
  );

  const handleSaveEdit = () => {
    if (draft.intent === 'record_sale') {
      const qty = Math.max(1, Number(quantity) || 1);
      const price = Math.max(0, Number(unitPrice) || 0);
      onUpdateDraft(messageId, {
        ...draft,
        productName: productName.trim() || draft.productName,
        quantity: qty,
        unitPrice: price,
        totalAmount: qty * price,
        paymentMethod,
      });
    } else if (draft.intent === 'add_inventory') {
      const qty = Math.max(1, Number(quantity) || 1);
      const price = Math.max(0, Number(unitPrice) || 0);
      onUpdateDraft(messageId, {
        ...draft,
        productName: productName.trim() || draft.productName,
        quantityToAdd: qty,
        unitPrice: price,
      });
    } else if (draft.intent === 'record_expense') {
      onUpdateDraft(messageId, {
        ...draft,
        amount: Math.max(1, Number(expenseAmount) || 0),
        description: expenseDesc.trim() || draft.description,
      });
    }
    setIsEditing(false);
  };

  if (status === 'confirmed') {
    return (
      <div className="mt-3 rounded-xl border border-[#36845B]/30 bg-[#E5F0E9]/70 p-4">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-[#36845B]">
            <CheckCircle2 className="h-5 w-5" />
            <span>
              {draft.intent === 'record_sale'
                ? 'Sale recorded & inventory updated'
                : draft.intent === 'record_expense'
                ? 'Expense saved to ledger'
                : 'Inventory stock updated'}
            </span>
          </div>
          <Badge variant="success">Confirmed</Badge>
        </div>
        <p className="mt-1.5 text-xs text-[#20332F]">
          {draft.intent === 'record_sale' &&
            `${draft.quantity}x ${draft.productName} • Total ${formatINR(
              draft.totalAmount
            )} (${draft.paymentMethod})`}
          {draft.intent === 'record_expense' &&
            `${draft.category}: ${formatINR(draft.amount)} — ${draft.description}`}
          {draft.intent === 'add_inventory' &&
            `Added +${draft.quantityToAdd} units to ${draft.productName}`}
        </p>
      </div>
    );
  }

  if (status === 'cancelled') {
    return (
      <div className="mt-3 rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] px-3.5 py-2.5 text-xs text-[#718078]">
        Draft discarded. Speak or select another command when ready.
      </div>
    );
  }

  return (
    <div className="mt-3 rounded-xl border border-[#164E4A]/20 bg-[#F8F7F2] p-4">
      <div className="flex items-center justify-between border-b border-[#E7E9E3] pb-2.5">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[#164E4A]">
          {draft.intent === 'record_sale' && <ShoppingBag className="h-4 w-4" />}
          {draft.intent === 'record_expense' && <Receipt className="h-4 w-4" />}
          {draft.intent === 'add_inventory' && <Package className="h-4 w-4" />}
          <span>
            {draft.intent === 'record_sale'
              ? 'Confirm Sale Details'
              : draft.intent === 'record_expense'
              ? 'Confirm Expense Details'
              : 'Confirm Stock Update'}
          </span>
        </div>
        <Badge variant="saffron">Awaiting Confirmation</Badge>
      </div>

      {isEditing ? (
        <div className="mt-3 space-y-3">
          {(draft.intent === 'record_sale' || draft.intent === 'add_inventory') && (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="block text-[11px] font-semibold text-[#718078]">
                  Product Name
                </label>
                <input
                  type="text"
                  value={productName}
                  onChange={(e) => setProductName(e.target.value)}
                  className="mt-1 h-9 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-xs text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-[#718078]">
                  Quantity
                </label>
                <input
                  type="number"
                  min={1}
                  value={quantity}
                  onChange={(e) => setQuantity(Number(e.target.value))}
                  className="mt-1 h-9 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-xs text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-[#718078]">
                  Unit Price (₹)
                </label>
                <input
                  type="number"
                  min={0}
                  value={unitPrice}
                  onChange={(e) => setUnitPrice(Number(e.target.value))}
                  className="mt-1 h-9 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-xs text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                />
              </div>
              {draft.intent === 'record_sale' && (
                <div>
                  <label className="block text-[11px] font-semibold text-[#718078]">
                    Payment Method
                  </label>
                  <select
                    value={paymentMethod}
                    onChange={(e) =>
                      setPaymentMethod(e.target.value as 'Cash' | 'UPI' | 'Credit')
                    }
                    className="mt-1 h-9 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-xs text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                  >
                    <option value="UPI">UPI</option>
                    <option value="Cash">Cash</option>
                    <option value="Credit">Credit (Pending)</option>
                  </select>
                </div>
              )}
            </div>
          )}

          {draft.intent === 'record_expense' && (
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-[11px] font-semibold text-[#718078]">
                  Amount (₹)
                </label>
                <input
                  type="number"
                  min={1}
                  value={expenseAmount}
                  onChange={(e) => setExpenseAmount(Number(e.target.value))}
                  className="mt-1 h-9 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-xs text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-[#718078]">
                  Description
                </label>
                <input
                  type="text"
                  value={expenseDesc}
                  onChange={(e) => setExpenseDesc(e.target.value)}
                  className="mt-1 h-9 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-xs text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                />
              </div>
            </div>
          )}

          <div className="flex items-center gap-2">
            <Button size="sm" onClick={handleSaveEdit}>
              <Check className="h-3.5 w-3.5" />
              Save Changes
            </Button>
            <Button size="sm" variant="outline" onClick={() => setIsEditing(false)}>
              Cancel
            </Button>
          </div>
        </div>
      ) : (
        <>
          {draft.intent === 'record_sale' && (
            <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5 text-xs sm:grid-cols-3">
              <div>
                <dt className="text-[#718078]">Product</dt>
                <dd className="mt-0.5 font-semibold text-[#20332F]">
                  {draft.productName}
                </dd>
              </div>
              <div>
                <dt className="text-[#718078]">Quantity</dt>
                <dd className="mt-0.5 font-semibold text-[#20332F] tabular-nums">
                  {draft.quantity}
                </dd>
              </div>
              <div>
                <dt className="text-[#718078]">Unit price</dt>
                <dd className="mt-0.5 font-semibold text-[#20332F] tabular-nums">
                  {formatINR(draft.unitPrice)}
                </dd>
              </div>
              <div>
                <dt className="text-[#718078]">Total amount</dt>
                <dd className="mt-0.5 text-sm font-bold text-[#164E4A] tabular-nums">
                  {formatINR(draft.totalAmount)}
                </dd>
              </div>
              <div>
                <dt className="text-[#718078]">Date</dt>
                <dd className="mt-0.5 font-semibold text-[#20332F]">
                  {formatShortDate(draft.date)}
                </dd>
              </div>
              <div>
                <dt className="text-[#718078]">Payment</dt>
                <dd className="mt-0.5 font-semibold text-[#20332F]">
                  {draft.paymentMethod}
                </dd>
              </div>
            </dl>
          )}

          {draft.intent === 'record_expense' && (
            <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5 text-xs sm:grid-cols-3">
              <div>
                <dt className="text-[#718078]">Category</dt>
                <dd className="mt-0.5 font-semibold text-[#20332F]">
                  {draft.category}
                </dd>
              </div>
              <div>
                <dt className="text-[#718078]">Amount</dt>
                <dd className="mt-0.5 text-sm font-bold text-[#164E4A] tabular-nums">
                  {formatINR(draft.amount)}
                </dd>
              </div>
              <div>
                <dt className="text-[#718078]">Date</dt>
                <dd className="mt-0.5 font-semibold text-[#20332F]">
                  {formatShortDate(draft.date)}
                </dd>
              </div>
              <div className="col-span-2 sm:col-span-3">
                <dt className="text-[#718078]">Description</dt>
                <dd className="mt-0.5 font-medium text-[#20332F]">
                  {draft.description}
                </dd>
              </div>
            </dl>
          )}

          {draft.intent === 'add_inventory' && (
            <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5 text-xs sm:grid-cols-4">
              <div className="col-span-2 sm:col-span-1">
                <dt className="text-[#718078]">Product</dt>
                <dd className="mt-0.5 font-semibold text-[#20332F]">
                  {draft.productName}
                </dd>
              </div>
              <div>
                <dt className="text-[#718078]">Quantity to add</dt>
                <dd className="mt-0.5 font-bold text-[#164E4A] tabular-nums">
                  +{draft.quantityToAdd}
                </dd>
              </div>
              <div>
                <dt className="text-[#718078]">Selling price</dt>
                <dd className="mt-0.5 font-semibold text-[#20332F] tabular-nums">
                  {formatINR(draft.unitPrice)}
                </dd>
              </div>
              <div>
                <dt className="text-[#718078]">Date</dt>
                <dd className="mt-0.5 font-semibold text-[#20332F]">
                  {formatShortDate(draft.date)}
                </dd>
              </div>
            </dl>
          )}

          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-[#E7E9E3] pt-3">
            <Button size="sm" onClick={() => onConfirm(messageId)}>
              <Check className="h-3.5 w-3.5" />
              {draft.intent === 'record_sale'
                ? 'Confirm Sale'
                : draft.intent === 'record_expense'
                ? 'Confirm Expense'
                : 'Confirm Stock Update'}
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => setIsEditing(true)}
            >
              <Edit3 className="h-3.5 w-3.5" />
              Edit
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => onDiscard(messageId)}
            >
              <X className="h-3.5 w-3.5" />
              Discard
            </Button>
          </div>
        </>
      )}
    </div>
  );
}
