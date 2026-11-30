# Vyapaar Saathi

**Your business. Your language. Your voice.**

Vyapaar Saathi is a multilingual, voice-first AI business management assistant built for India's small and first-time entrepreneurs — including home-based businesses, saree & clothing shops, boutiques, grocery stores, jewellery, tailoring, handicrafts, and home-based food businesses.

## Repository Structure

- `frontend/` — Next.js (App Router, TypeScript, Tailwind CSS) production-quality frontend prototype
- `backend/` — FastAPI backend skeleton (preserved for Phase 2 API, PostgreSQL, Speech & LLM integration)
- `cloud/azure/` — Placeholder Azure deployment documentation
- `docs/` — Architecture and database schema documentation

## Running the Frontend Locally

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

## Prototype Scope

The current application is a rich interactive frontend prototype backed by realistic sample data (`src/data/mockData.ts`), React state with `localStorage` persistence, and a decoupled service layer (`src/services/api.ts`) ready for FastAPI integration via `NEXT_PUBLIC_API_URL`.
