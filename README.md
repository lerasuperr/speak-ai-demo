# AI Voice Telegram Bot (Backend)

![Python](https://img.shields.io/badge/Python-async-blue)
![Docker](https://img.shields.io/badge/Docker-ready-green)
![Status](https://img.shields.io/badge/status-demo-orange)

## Overview

Asynchronous backend service for a Telegram-based AI English learning platform.

It functions as an interactive English tutor and provides:

- real-time conversational practice  
- voice and text interaction  
- grammar correction with explanations  
- scenario-based dialogue flows  

Built as a production-oriented backend with multiple external integrations, background processing, and concurrency control.

---

## Why this project

This project demonstrates:

- designing async backend systems under real-time constraints  
- handling concurrency and race conditions  
- building integration-heavy systems (AI, payments, Telegram API)  
- implementing production-like architecture (services, repositories, jobs)  
- structuring AI-driven systems with controlled outputs  

---

## Live Demo

Telegram bot: https://t.me/speakaiengbot

---

## Key Features

- Voice-based interaction (speech-to-text + text-to-speech)  
- AI-powered conversational engine  
- Grammar correction with explanations  
- Scenario-based dialogues (topics, difficulty levels)  
- Subscription system (free / paid users)  
- Background jobs (nudges, campaigns, renewals)  
- User analytics and reporting  

---

## Architecture

Layered backend architecture:

- **Handlers** — Telegram event processing (`aiogram`)  
- **Services** — business logic and orchestration  
- **Repositories** — database access layer (`SQLAlchemy`)  
- **Middlewares** — dependency injection and context propagation  
- **Jobs** — background tasks and automation  

### Simplified flow

Telegram → Handlers → Services → Repositories → PostgreSQL
             ↓
        AI Providers
             ↓
      Background Jobs

---

## Tech Stack

- Python (asyncio)  
- aiogram  
- PostgreSQL  
- SQLAlchemy 2.0  
- Alembic  
- Docker  

---

## Integrations

- OpenAI API (mocked in demo mode)  
- Google TTS (mocked)  
- YooKassa (mocked)  
- Google Sheets (optional)  

---

## System Design Highlights

### Async Processing

- non-blocking I/O  
- parallel execution (`asyncio.create_task`)  
- background task execution  

### Concurrency Control

- message-level locking  
- per-user locking  
- deduplication guards  
- prevention of race conditions  

### Caching

- in-memory cache with TTL  
- reduced database load  
- per-user state caching  

---

## AI Processing

- structured responses using JSON schema  
- separation of conversational and technical responses  
- prompt-based generation  
- prompt engineering for controlled outputs  
- fallback between AI providers  

---

## Audio Pipeline

- speech-to-text processing  
- text-to-speech generation  
- ffmpeg-based normalization  
- validation of audio format for Telegram  

---

## State Management

- user state handling for dialogue flow  
- scenario-based interaction  
- user preferences (voice, speed, level)  

---

## Subscription System

- free tier with limits  
- paid subscriptions (monthly / yearly)  
- recurring billing  
- idempotent payment processing  

---

## Background Jobs

- subscription renewals  
- user engagement campaigns  
- analytics export  

---

## Performance & Optimization

- asynchronous request handling  
- parallel execution (multiple tasks per request)  
- non-blocking operations  
- background processing for non-critical tasks  
- caching to reduce database load  

---

## Configuration

The project uses environment variables.

Example configuration:

```env
DATABASE_URL=postgresql+asyncpg://app:app_password@db:5432/voicebot
TG_TOKEN=

OPENAI_API_KEY_TECHNICAL=
OPENAI_API_KEY_CONVERSATIONAL=

YOOKASSA_API_KEY=
YOOKASSA_SHOP_ID=
RETURN_URL=

SPREADSHEET_ID=
GOOGLE_APPLICATION_CREDENTIALS=

LOG_LEVEL=INFO
```

---

## Running the Project

1. Copy environment template:

```bash
cp .env.example .env.local
```

2. Set required variables:

- `TG_TOKEN`  
- `DATABASE_URL` (already configured for Docker)

3. Run:

```bash
docker-compose up --build
```

---

## Demo Mode

The system supports partial functionality without external services:

- AI services are mocked if API keys are not provided  
- payment system is disabled without credentials  
- Google Sheets integration is optional  

This allows running the project without exposing production secrets.

---

## Engineering Decisions

- Async-first architecture to support concurrent user interactions  
- Separation of conversational and technical AI pipelines  
- Idempotent payment handling to prevent double charges  
- Per-user locking to avoid race conditions  
- Background jobs separated from request lifecycle  
- Structured AI outputs via JSON schema  

---

## Limitations

- No horizontal scaling implemented (single instance)  
- In-memory cache (not distributed)  
- Limited observability (no metrics/monitoring system)  
- External integrations are mocked in demo mode  

---

## Notes

This repository represents a sanitized version of a production system.

Focus areas:

- async backend architecture  
- integration-heavy services  
- real-world system design patterns  

---

## Author

Python Backend Developer (Async, AI integrations)