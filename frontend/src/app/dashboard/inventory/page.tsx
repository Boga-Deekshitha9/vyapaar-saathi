'use client';

import React, { useMemo, useState } from 'react';
import {
  Plus,
  Search,
  Package,
  AlertTriangle,
  Edit3,
  XCircle,
} from 'lucide-react';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { EmptyState } from '@/components/ui/EmptyState';
import { formatINR } from '@/lib/formatters';
import { Product } from '@/types';

export default function InventoryPage() {
  const {
    products,
    lowStockProducts,
    outOfStockProducts,
    addProduct,
    updateProduct,
  } = useBusinessStore();

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState<'all' | 'low' | 'out'>('all');

  const [modalMode, setModalMode] = useState<'add' | 'edit' | null>(null);
  const [editingProduct, setEditingProduct] = useState<Product | null>(null);

  // Product Form State
  const [name, setName] = useState('');
  const [sku, setSku] = useState('');
  const [category, setCategory] = useState('Cotton Sarees');
  const [costPrice, setCostPrice] = useState(1000);
  const [sellingPrice, setSellingPrice] = useState(1600);
  const [quantity, setQuantity] = useState(10);
  const [lowThreshold, setLowThreshold] = useState(5);
  const [unit, setUnit] = useState('pcs');
  const [formError, setFormError] = useState('');

  const categories = useMemo(() => {
    const set = new Set<string>();
    products.forEach((p) => set.add(p.category));
    return Array.from(set);
  }, [products]);

  const totalStockValue = useMemo(
    () => products.reduce((sum, p) => sum + p.sellingPrice * p.quantity, 0),
    [products]
  );

  const filteredProducts = useMemo(() => {
    return products.filter((p) => {
      if (categoryFilter !== 'all' && p.category !== categoryFilter) return false;
      if (
        statusFilter === 'low' &&
        !(p.quantity > 0 && p.quantity <= p.lowStockThreshold)
      ) {
        return false;
      }
      if (statusFilter === 'out' && p.quantity !== 0) return false;
      if (search.trim()) {
        const q = search.toLowerCase();
        if (
          !p.name.toLowerCase().includes(q) &&
          !p.sku.toLowerCase().includes(q) &&
          !p.category.toLowerCase().includes(q)
        ) {
          return false;
        }
      }
      return true;
    });
  }, [products, categoryFilter, statusFilter, search]);

  const openAddModal = () => {
    setEditingProduct(null);
    setName('');
    setSku(`PRD-${Math.floor(100 + Math.random() * 899)}`);
    setCategory(categories[0] || 'Cotton Sarees');
    setCostPrice(1000);
    setSellingPrice(1650);
    setQuantity(12);
    setLowThreshold(5);
    setUnit('pcs');
    setFormError('');
    setModalMode('add');
  };

  const openEditModal = (product: Product) => {
    setEditingProduct(product);
    setName(product.name);
    setSku(product.sku);
    setCategory(product.category);
    setCostPrice(product.costPrice);
    setSellingPrice(product.sellingPrice);
    setQuantity(product.quantity);
    setLowThreshold(product.lowStockThreshold);
    setUnit(product.unit);
    setFormError('');
    setModalMode('edit');
  };

  const handleSaveProduct = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !category.trim()) {
      setFormError('Product name and category are required.');
      return;
    }
    if (sellingPrice <= 0 || costPrice < 0 || quantity < 0) {
      setFormError('Please enter valid non-negative prices and quantities.');
      return;
    }

    if (modalMode === 'add') {
      addProduct({
        name: name.trim(),
        sku: sku.trim() || `PRD-${Date.now().toString().slice(-4)}`,
        category: category.trim(),
        costPrice: Number(costPrice),
        sellingPrice: Number(sellingPrice),
        quantity: Number(quantity),
        lowStockThreshold: Number(lowThreshold) || 5,
        unit: unit.trim() || 'pcs',
      });
    } else if (modalMode === 'edit' && editingProduct) {
      updateProduct(editingProduct.id, {
        name: name.trim(),
        sku: sku.trim(),
        category: category.trim(),
        costPrice: Number(costPrice),
        sellingPrice: Number(sellingPrice),
        quantity: Number(quantity),
        lowStockThreshold: Number(lowThreshold) || 5,
        unit: unit.trim() || 'pcs',
      });
    }
    setModalMode(null);
  };

  const getStockBadge = (p: Product) => {
    if (p.quantity === 0) return <Badge variant="danger">Out of Stock</Badge>;
    if (p.quantity <= p.lowStockThreshold)
      return <Badge variant="warning">Low Stock</Badge>;
    return <Badge variant="success">In Stock</Badge>;
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#20332F]">
            Inventory Management
          </h1>
          <p className="mt-1 text-sm text-[#718078]">
            Monitor stock levels, retail valuation, and low-stock warnings.
          </p>
        </div>

        <Button onClick={openAddModal}>
          <Plus className="h-4 w-4" />
          Add Product
        </Button>
      </div>

      {/* Summary KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#718078]">
              Total Products
            </span>
            <Package className="h-4 w-4 text-[#164E4A]" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#20332F] tabular-nums">
            {products.length}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            {products.reduce((s, p) => s + p.quantity, 0)} total units on hand
          </p>
        </Card>

        <Card>
          <p className="text-xs font-medium text-[#718078]">
            Total Stock Value (Retail)
          </p>
          <p className="mt-2 text-2xl font-bold text-[#164E4A] tabular-nums">
            {formatINR(totalStockValue)}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            Based on current selling prices
          </p>
        </Card>

        <Card>
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#718078]">
              Low-Stock Products
            </span>
            <AlertTriangle className="h-4 w-4 text-[#D99A38]" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#D99A38] tabular-nums">
            {lowStockProducts.length}
          </p>
          <p className="mt-1 text-xs text-[#718078]">
            At or below reorder threshold
          </p>
        </Card>

        <Card>
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#718078]">
              Out-of-Stock Products
            </span>
            <XCircle className="h-4 w-4 text-[#C85B52]" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#C85B52] tabular-nums">
            {outOfStockProducts.length}
          </p>
          <p className="mt-1 text-xs text-[#718078]">Need immediate restocking</p>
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
              placeholder="Search products by name, SKU or category..."
              className="h-9 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/60 pl-9 pr-3 text-xs text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <select
              aria-label="Category filter"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="h-9 rounded-lg border border-[#E7E9E3] bg-[#F8F7F2] px-3 text-xs font-medium text-[#20332F] focus:border-[#164E4A] focus:outline-none cursor-pointer"
            >
              <option value="all">All categories</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>

            <div className="flex rounded-lg border border-[#E7E9E3] bg-[#F8F7F2] p-0.5 text-xs">
              {[
                { key: 'all', label: 'All' },
                { key: 'low', label: 'Low Stock' },
                { key: 'out', label: 'Out of Stock' },
              ].map((tab) => (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() =>
                    setStatusFilter(tab.key as 'all' | 'low' | 'out')
                  }
                  className={`rounded-md px-2.5 py-1 font-medium cursor-pointer ${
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
        </div>
      </Card>

      {/* Product Table */}
      <Card padding="none">
        {filteredProducts.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={Package}
              title="No products match your filter"
              description="Try adjusting your search query or add a new product."
              action={
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setSearch('');
                    setCategoryFilter('all');
                    setStatusFilter('all');
                  }}
                >
                  Clear Filters
                </Button>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#E7E9E3] bg-[#F8F7F2] text-xs font-semibold text-[#718078]">
                <tr>
                  <th className="px-5 py-3.5">Product Name</th>
                  <th className="px-5 py-3.5">Category</th>
                  <th className="px-5 py-3.5 text-right">Selling Price</th>
                  <th className="px-5 py-3.5 text-right">Available Qty</th>
                  <th className="px-5 py-3.5">Stock Status</th>
                  <th className="px-5 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7E9E3]">
                {filteredProducts.map((product) => (
                  <tr
                    key={product.id}
                    className="hover:bg-[#F8F7F2]/60 transition-colors"
                  >
                    <td className="px-5 py-3.5">
                      <p className="text-xs font-semibold text-[#20332F]">
                        {product.name}
                      </p>
                      <p className="text-[11px] text-[#718078]">
                        SKU: {product.sku} • Cost {formatINR(product.costPrice)}
                      </p>
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge variant="neutral">{product.category}</Badge>
                    </td>
                    <td className="px-5 py-3.5 text-right text-sm font-semibold text-[#20332F] tabular-nums">
                      {formatINR(product.sellingPrice)}
                    </td>
                    <td className="px-5 py-3.5 text-right text-xs font-semibold text-[#20332F] tabular-nums">
                      {product.quantity} {product.unit}
                    </td>
                    <td className="px-5 py-3.5">{getStockBadge(product)}</td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => openEditModal(product)}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#E7E9E3] bg-white px-2.5 py-1.5 text-xs font-medium text-[#20332F] hover:bg-[#F8F7F2] cursor-pointer"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                        Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Add / Edit Product Modal */}
      <Modal
        open={modalMode !== null}
        onClose={() => setModalMode(null)}
        title={modalMode === 'edit' ? 'Edit Product' : 'Add New Product'}
        description="Supports sarees, apparel, groceries, food packs, or any business inventory."
      >
        <form onSubmit={handleSaveProduct} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label
                htmlFor="prod-name"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Product Name
              </label>
              <input
                id="prod-name"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Gadwal Silk Cotton Saree"
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="prod-category"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Category
              </label>
              <input
                id="prod-category"
                type="text"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                list="prod-cat-list"
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
              <datalist id="prod-cat-list">
                <option value="Cotton Sarees" />
                <option value="Silk Sarees" />
                <option value="Handloom Sarees" />
                <option value="Festive Wear" />
                <option value="Blouses & Accessories" />
                <option value="Home Food & Pickles" />
                <option value="Grocery Staples" />
              </datalist>
            </div>

            <div>
              <label
                htmlFor="prod-sku"
                className="block text-xs font-semibold text-[#20332F]"
              >
                SKU / Code
              </label>
              <input
                id="prod-sku"
                type="text"
                value={sku}
                onChange={(e) => setSku(e.target.value)}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="prod-cost"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Cost Price (₹)
              </label>
              <input
                id="prod-cost"
                type="number"
                min={0}
                value={costPrice}
                onChange={(e) => setCostPrice(Number(e.target.value))}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="prod-sell"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Selling Price (₹)
              </label>
              <input
                id="prod-sell"
                type="number"
                min={1}
                value={sellingPrice}
                onChange={(e) => setSellingPrice(Number(e.target.value))}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="prod-qty"
                className="block text-xs font-semibold text-[#20332F]"
              >
                Available Quantity
              </label>
              <input
                id="prod-qty"
                type="number"
                min={0}
                value={quantity}
                onChange={(e) => setQuantity(Number(e.target.value))}
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label
                  htmlFor="prod-threshold"
                  className="block text-xs font-semibold text-[#20332F]"
                >
                  Low Alert At
                </label>
                <input
                  id="prod-threshold"
                  type="number"
                  min={1}
                  value={lowThreshold}
                  onChange={(e) => setLowThreshold(Number(e.target.value))}
                  className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                />
              </div>
              <div>
                <label
                  htmlFor="prod-unit"
                  className="block text-xs font-semibold text-[#20332F]"
                >
                  Unit
                </label>
                <input
                  id="prod-unit"
                  type="text"
                  value={unit}
                  onChange={(e) => setUnit(e.target.value)}
                  className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                />
              </div>
            </div>
          </div>

          {formError && (
            <p className="text-xs font-medium text-[#C85B52]">{formError}</p>
          )}

          <div className="flex justify-end gap-2.5 pt-2">
            <Button variant="outline" onClick={() => setModalMode(null)}>
              Cancel
            </Button>
            <Button type="submit">
              {modalMode === 'edit' ? 'Save Changes' : 'Add to Inventory'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
