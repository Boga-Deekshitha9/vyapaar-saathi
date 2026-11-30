# Vyapaar Saathi — PostgreSQL Database Schema

Vyapaar Saathi uses **PostgreSQL 16**, **SQLAlchemy 2.0** (`Mapped` / `mapped_column` / `DeclarativeBase`), **Psycopg 3** (`psycopg[binary]`), and **Alembic** migrations.

---

## 1. Core Tables (11 Models)

### 1. `users`
- **Primary Key**: `id` (`Integer`)
- **Columns**:
  - `full_name` (`String(150)`, required)
  - `email` (`String(255)`, required, unique, indexed)
  - `password_hash` (`String(255)`, required — never store plaintext passwords or expose in API responses)
  - `phone` (`String(30)`, optional)
  - `is_active` (`Boolean`, default `true`)
  - `created_at` (`DateTime(timezone=True)`, server default `now()`)

### 2. `businesses`
- **Primary Key**: `id` (`Integer`)
- **Foreign Keys**: `owner_id` → `users.id` (`ondelete="RESTRICT"`, indexed)
- **Columns**:
  - `business_name` (`String(200)`, required)
  - `business_type` (`String(100)`, required — e.g. saree, boutique, grocery, jewellery, tailoring, handicrafts, food, other)
  - `preferred_language` (`String(10)`, default `'te'`)
  - `created_at` (`DateTime(timezone=True)`, server default `now()`)

### 3. `business_members`
- **Primary Key**: `id` (`Integer`)
- **Foreign Keys**:
  - `user_id` → `users.id` (`ondelete="CASCADE"`, indexed)
  - `business_id` → `businesses.id` (`ondelete="CASCADE"`, indexed)
- **Columns**:
  - `role` (`String(50)`, default `'owner'` — supports `owner`, `manager`, `staff`)
- **Constraints**: Unique constraint `uq_business_members_user_business` on `(user_id, business_id)`

### 4. `products`
- **Primary Key**: `id` (`Integer`)
- **Foreign Keys**: `business_id` → `businesses.id` (`ondelete="RESTRICT"`, indexed)
- **Columns**:
  - `product_name` (`String(200)`, required)
  - `description` (`Text`, optional)
  - `category` (`String(100)`, optional)
  - `sku` (`String(100)`, optional)
  - `purchase_price` (`Numeric(12, 2)`, required, `>= 0`)
  - `selling_price` (`Numeric(12, 2)`, required, `>= 0`)
  - `current_stock` (`Numeric(12, 3)`, default `0`, `>= 0`)
  - `low_stock_threshold` (`Numeric(12, 3)`, default `5`, `>= 0`)
  - `unit` (`String(50)`, default `'piece'`)
  - `is_active` (`Boolean`, default `true`)
  - `created_at`, `updated_at` (`DateTime(timezone=True)`)
- **Indexes / Constraints**: Partial unique index `uq_products_business_sku` on `(business_id, sku)` where `sku IS NOT NULL`; non-negative check constraints on prices and stock quantities.

### 5. `stock_movements`
- **Primary Key**: `id` (`Integer`)
- **Foreign Keys**:
  - `business_id` → `businesses.id` (`ondelete="RESTRICT"`, indexed)
  - `product_id` → `products.id` (`ondelete="RESTRICT"`, indexed)
- **Columns**:
  - `movement_type` (`String(30)`, required — `purchase`, `sale`, `adjustment`, `return`)
  - `quantity` (`Numeric(12, 3)`, required)
  - `reference_type` (`String(50)`, optional)
  - `reference_id` (`Integer`, optional)
  - `notes` (`Text`, optional)
  - `created_at` (`DateTime(timezone=True)`)

### 6. `customers`
- **Primary Key**: `id` (`Integer`)
- **Foreign Keys**: `business_id` → `businesses.id` (`ondelete="RESTRICT"`, indexed)
- **Columns**:
  - `customer_name` (`String(200)`, required)
  - `phone` (`String(30)`, optional)
  - `email` (`String(255)`, optional)
  - `address` (`Text`, optional)
  - `created_at` (`DateTime(timezone=True)`)

### 7. `sales`
- **Primary Key**: `id` (`Integer`)
- **Foreign Keys**:
  - `business_id` → `businesses.id` (`ondelete="RESTRICT"`, indexed)
  - `customer_id` → `customers.id` (`ondelete="SET NULL"`, optional, indexed)
- **Columns**:
  - `invoice_number` (`String(100)`, required)
  - `subtotal` (`Numeric(12, 2)`, required, `>= 0`)
  - `discount_amount` (`Numeric(12, 2)`, default `0.00`, `>= 0`)
  - `total_amount` (`Numeric(12, 2)`, required, `>= 0`)
  - `payment_status` (`String(30)`, required)
  - `notes` (`Text`, optional)
  - `sale_date` (`DateTime(timezone=True)`, indexed)
  - `created_at` (`DateTime(timezone=True)`)
- **Constraints**: Unique constraint `uq_sales_business_invoice_number` on `(business_id, invoice_number)`.

### 8. `sale_items`
- **Primary Key**: `id` (`Integer`)
- **Foreign Keys**:
  - `sale_id` → `sales.id` (`ondelete="RESTRICT"`, indexed)
  - `product_id` → `products.id` (`ondelete="RESTRICT"`, indexed)
- **Columns**:
  - `quantity` (`Numeric(12, 3)`, required, `> 0`)
  - `unit_price` (`Numeric(12, 2)`, required, `>= 0`)
  - `purchase_price_at_sale` (`Numeric(12, 2)`, required, `>= 0` — preserves historical cost for profit calculation)
  - `discount_amount` (`Numeric(12, 2)`, default `0.00`, `>= 0`)
  - `line_total` (`Numeric(12, 2)`, required, `>= 0`)

### 9. `expenses`
- **Primary Key**: `id` (`Integer`)
- **Foreign Keys**: `business_id` → `businesses.id` (`ondelete="RESTRICT"`, indexed)
- **Columns**:
  - `category` (`String(100)`, required)
  - `description` (`Text`, optional)
  - `amount` (`Numeric(12, 2)`, required, `>= 0`)
  - `expense_date` (`DateTime(timezone=True)`, indexed)
  - `payment_method` (`String(50)`, optional)
  - `created_at` (`DateTime(timezone=True)`)

### 10. `payments`
- **Primary Key**: `id` (`Integer`)
- **Foreign Keys**:
  - `business_id` → `businesses.id` (`ondelete="RESTRICT"`, indexed)
  - `sale_id` → `sales.id` (`ondelete="RESTRICT"`, indexed)
- **Columns**:
  - `amount` (`Numeric(12, 2)`, required, `> 0` — supports partial and multiple payments per sale)
  - `payment_method` (`String(50)`, required)
  - `payment_date` (`DateTime(timezone=True)`, indexed)
  - `reference_number` (`String(120)`, optional)
  - `notes` (`Text`, optional)
  - `created_at` (`DateTime(timezone=True)`)

### 11. `voice_requests`
- **Primary Key**: `id` (`Integer`)
- **Foreign Keys**:
  - `business_id` → `businesses.id` (`ondelete="RESTRICT"`, indexed)
  - `user_id` → `users.id` (`ondelete="RESTRICT"`, indexed)
- **Columns**:
  - `original_transcript` (`Text`, required)
  - `detected_language` (`String(20)`, optional)
  - `intent` (`String(100)`, optional)
  - `extracted_data` (`JSONB`, optional — structured AI extraction metadata)
  - `processing_status` (`String(50)`, required)
  - `response_text` (`Text`, optional)
  - `error_message` (`Text`, optional)
  - `created_at` (`DateTime(timezone=True)`)

---

## 2. Relationships Summary

- `User` 1 ↔ N `Business` (`owner_id`)
- `User` N ↔ N `Business` via `BusinessMember` (`user_id`, `business_id`, `role`)
- `Business` 1 ↔ N `Product`, `StockMovement`, `Customer`, `Sale`, `Expense`, `Payment`, `VoiceRequest`
- `Product` 1 ↔ N `StockMovement`, `SaleItem`
- `Customer` 1 ↔ N `Sale`
- `Sale` 1 ↔ N `SaleItem`, `Payment`
- `User` 1 ↔ N `VoiceRequest`

Financial and audit tables use `ondelete="RESTRICT"` (or `"SET NULL"` for optional `sales.customer_id`) so historical financial records are never silently cascaded away.

---

## 3. Multi-Tenant Data Isolation

- Every business-owned table carries `business_id` directly (or links cleanly via `sale_items.sale_id → sales.business_id`).
- Backend services and repositories must always derive and verify `business_id` against the authenticated user's `business_members` record—never trusting a `business_id` from the client without authorization.

---

## 4. Local Database & Alembic Migration Commands

### Check PostgreSQL Docker Container
```bash
docker ps --filter "name=vyapaar_sathi_db"
docker exec vyapaar_sathi_db pg_isready -U vyapaar_user -d vyapaar_sathi
```

### Apply Alembic Migrations
Run from `backend/` using the existing virtual environment:
```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
```

### Start the FastAPI Backend
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### Verify Health Endpoints
- `GET http://localhost:8000/`
- `GET http://localhost:8000/health`
- `GET http://localhost:8000/db-health`
