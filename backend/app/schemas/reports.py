from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.customer import TopCustomerItem
from app.schemas.expense import ExpenseCategoryBreakdown
from app.schemas.stock_movement import LowStockProductItem


class DashboardSalesInfo(BaseModel):
    total_completed_sales: Decimal
    completed_orders_count: int
    total_sales_revenue: Decimal
    average_order_value: Decimal
    total_discounts: Decimal
    total_tax_collected: Decimal


class DashboardPaymentInfo(BaseModel):
    total_amount_collected: Decimal
    total_outstanding_customer_balances: Decimal
    unpaid_invoices_count: int
    partially_paid_invoices_count: int
    fully_paid_invoices_count: int


class DashboardExpenseInfo(BaseModel):
    total_expenses: Decimal
    expenses_count: int
    by_category: list[ExpenseCategoryBreakdown]


class DashboardProfitInfo(BaseModel):
    cost_of_goods_sold: Decimal
    gross_profit: Decimal
    total_operating_expenses: Decimal
    estimated_operating_profit: Decimal


class DashboardInventoryInfo(BaseModel):
    total_active_products: int
    low_stock_product_count: int
    out_of_stock_product_count: int
    total_inventory_purchase_value: Decimal


class DashboardCustomerInfo(BaseModel):
    total_active_customers: int
    new_customers_in_period: int
    repeat_customers: int
    customers_with_outstanding_balances: int


class DashboardResponse(BaseModel):
    """Comprehensive business overview for the selected reporting period."""

    period_start: datetime
    period_end: datetime
    sales: DashboardSalesInfo
    payments: DashboardPaymentInfo
    expenses: DashboardExpenseInfo
    profit: DashboardProfitInfo
    inventory: DashboardInventoryInfo
    customers: DashboardCustomerInfo


class FinancialReportResponse(BaseModel):
    """Consistent financial performance report using Decimal arithmetic."""

    period_start: datetime | None
    period_end: datetime | None
    gross_sales: Decimal
    discounts: Decimal
    net_sales: Decimal
    tax_collected: Decimal
    total_sales_revenue: Decimal
    cost_of_goods_sold: Decimal
    gross_profit: Decimal
    operating_expenses: Decimal
    estimated_operating_profit: Decimal
    total_payments_collected: Decimal
    outstanding_customer_balances: Decimal
    cancelled_sales_count: int
    cancelled_expenses_count: int


class PeriodSalesPoint(BaseModel):
    period: str
    orders_count: int
    total_sales: Decimal
    net_sales: Decimal


class PaymentStatusBreakdown(BaseModel):
    payment_status: str
    count: int
    total_amount: Decimal


class PaymentMethodBreakdown(BaseModel):
    payment_method: str
    count: int
    total_amount: Decimal


class ProductSalesMetric(BaseModel):
    product_id: int
    product_name: str
    quantity_sold: Decimal
    revenue: Decimal
    cost_of_goods_sold: Decimal
    gross_profit: Decimal


class SalesAnalyticsResponse(BaseModel):
    total_sales: Decimal
    total_completed_orders: int
    average_order_value: Decimal
    daily_sales_totals: list[PeriodSalesPoint]
    weekly_sales_totals: list[PeriodSalesPoint]
    monthly_sales_totals: list[PeriodSalesPoint]
    sales_by_payment_status: list[PaymentStatusBreakdown]
    sales_by_payment_method: list[PaymentMethodBreakdown]
    sales_by_product: list[ProductSalesMetric]
    top_selling_products: list[ProductSalesMetric]
    lowest_selling_products: list[ProductSalesMetric]


class ExpenseCategoryAnalytics(BaseModel):
    category: str
    count: int
    total_amount: Decimal
    percentage_of_total: Decimal


class PeriodExpensePoint(BaseModel):
    period: str
    count: int
    total_amount: Decimal


class ExpenseAnalyticsResponse(BaseModel):
    total_expenses: Decimal
    expenses_count: int
    daily_expense_totals: list[PeriodExpensePoint]
    weekly_expense_totals: list[PeriodExpensePoint]
    monthly_expense_totals: list[PeriodExpensePoint]
    expenses_by_category: list[ExpenseCategoryAnalytics]
    highest_expense_categories: list[ExpenseCategoryAnalytics]


class UnitStockBreakdown(BaseModel):
    unit: str
    product_count: int
    total_quantity: Decimal


class ProductStockSnapshot(BaseModel):
    product_id: int
    product_name: str
    category: str | None
    unit: str
    current_stock: Decimal
    low_stock_threshold: Decimal
    purchase_value: Decimal


class StockMovementSummaryItem(BaseModel):
    movement_type: str
    count: int
    total_quantity: Decimal


class InventoryAnalyticsResponse(BaseModel):
    total_active_products: int
    stock_by_unit: list[UnitStockBreakdown]
    current_stock_items: list[ProductStockSnapshot]
    low_stock_products: list[LowStockProductItem]
    out_of_stock_products: list[LowStockProductItem]
    inventory_purchase_value: Decimal
    top_selling_products_by_quantity: list[ProductSalesMetric]
    product_performance: list[ProductSalesMetric]
    stock_movement_summary: list[StockMovementSummaryItem]


class CustomerAnalyticsResponse(BaseModel):
    total_active_customers: int
    new_customers: int
    repeat_customers: int
    top_customers: list[TopCustomerItem]
    customers_with_outstanding_balances: int
    customer_purchase_frequency: Decimal
    average_purchase_value_per_customer: Decimal


class DailyReportResponse(BaseModel):
    report_date: date
    sales_count: int
    sales_revenue: Decimal
    amount_collected: Decimal
    pending_customer_balances: Decimal
    cost_of_goods_sold: Decimal
    gross_profit: Decimal
    expenses: Decimal
    estimated_operating_profit: Decimal


class MonthlyComparison(BaseModel):
    previous_year: int
    previous_month: int
    previous_total_sales: Decimal
    previous_gross_profit: Decimal
    previous_operating_profit: Decimal
    sales_change_amount: Decimal


class MonthlyReportResponse(BaseModel):
    year: int
    month: int
    total_sales: Decimal
    sales_count: int
    discounts: Decimal
    amount_collected: Decimal
    pending_balances: Decimal
    cost_of_goods_sold: Decimal
    gross_profit: Decimal
    expenses_by_category: list[ExpenseCategoryBreakdown]
    total_expenses: Decimal
    estimated_operating_profit: Decimal
    previous_month_comparison: MonthlyComparison | None
