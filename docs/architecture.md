# Vyapaar Saathi — System Architecture (Planned)

## Overview
Vyapaar Saathi is a multilingual, voice-first AI business management platform designed for small and first-time entrepreneurs in India.

## Current Phase (Frontend Prototype)
- **Framework**: Next.js (App Router), TypeScript, Tailwind CSS
- **Charts & Icons**: Recharts, Lucide React
- **State & Persistence**: React Context + Hooks + `localStorage` demo persistence
- **Mock Service Layer**: `frontend/src/services/api.ts` abstracts data operations so UI components remain decoupled from future backend endpoints.

## Implemented Local Voice Pipeline
1. Browser `MediaRecorder` captures a supported microphone format. Audio is uploaded to `/api/v1/voice/transcribe` first, so the transcript can be reviewed or corrected before it reaches business processing.
2. FastAPI passes the uploaded bytes to Faster-Whisper without writing a second temporary audio file. The CPU INT8 model is cached for the process lifetime, uses VAD to remove silence, and accepts an `en`, `hi`, or `te` language hint.
3. Deterministic business rules handle supported, unambiguous intents first. Ollama/Qwen is used for cases that need general language understanding; the model is kept warm and receives only the current utterance plus brief pending-turn context.
4. Business writes create a pending confirmation. Product resolution must be unique, and stock or transaction records are not changed before confirmation.
5. Backend and browser stage timings are returned/displayed separately. The text-chat endpoint remains available and shares the same intent and confirmation pipeline.

The local Faster-Whisper model, device, compute type, CPU thread count, supported languages, and Ollama timeout/model are configurable through the existing `ASR_*`, `WHISPER_*`, `SUPPORTED_LANGUAGES`, `LLM_*`, and `AI_REQUEST_TIMEOUT_SECONDS` environment settings.

## Planned Full-Stack Architecture
1. **Frontend (`frontend/`)**: Next.js web application served via Azure Static Web Apps / Container Apps.
2. **Backend (`backend/`)**: Python FastAPI REST API (`NEXT_PUBLIC_API_URL=http://localhost:8000`).
3. **Database**: PostgreSQL with SQLAlchemy ORM & Alembic migrations.
4. **Voice & AI Pipeline**:
   - Future hosted deployments may use managed speech or model services; the local implementation above requires no paid API or cloud AI service.
   - Confirmation step in UI before committing state changes.
   - Browser speech synthesis for spoken confirmations when enabled.
