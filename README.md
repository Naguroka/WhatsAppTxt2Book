# WhatsAppTxt2Book

A modular, multi tenant WhatsApp booking automation platform built with FastAPI. It connects WhatsApp messaging (via Twilio) with calendar booking systems, backed by PostgreSQL/Supabase for data persistence and a web console for administration.

## Features

- WhatsApp message handling through Twilio webhooks
- Multi tenant architecture supporting multiple businesses
- Phone number verification with configurable code length and expiry
- Supabase/PostgreSQL async database integration with connection pooling
- FastAPI backend with async request handling
- Web based admin console for monitoring and management
- Structured logging with configurable output formats
- Calendar integration (Calendly) for automated booking

## Tech Stack

- Python 3.10+
- FastAPI + Uvicorn
- SQLAlchemy (async) + Alembic for migrations
- PostgreSQL via asyncpg
- Supabase for cloud database hosting
- Twilio for WhatsApp messaging
- Pydantic for data validation
- Structlog for structured logging

## Prerequisites

- Python 3.10 or higher
- A Supabase project (or a PostgreSQL database)
- A Twilio account with WhatsApp sender configured
- pip or uv for dependency management

## Installation

1. Clone this repository:
```bash
git clone https://github.com/Naguroka/WhatsAppTxt2Book.git
cd WhatsAppTxt2Book
```

2. Install dependencies:
```bash
pip install -e .
```

Or with optional Twilio support:
```bash
pip install -e ".[twilio]"
```

3. Set up your configuration:
   - Copy `settings.example.ini` to `settings.ini`
   - Fill in your database URL, Supabase keys, and Twilio credentials

## Usage

**Start the server:**
```bash
python start.py
```

**Using the web console (Windows):**
```bash
run_web_console.bat
```

Or with PowerShell:
```powershell
.\run_web_console.ps1
```

## Configuration

Copy `settings.example.ini` to `settings.ini` and fill in the required values:

| Section | Key | Description |
|---|---|---|
| database | url | PostgreSQL connection string |
| database | password | Database password |
| supabase | project_url | Supabase project URL |
| supabase | public_api_key | Supabase anon/public key |
| supabase | service_role_key | Supabase service role key |
| twilio | account_sid | Twilio Account SID |
| twilio | auth_token | Twilio Auth Token |
| admin | username | Admin console username |
| admin | password | Admin console password |

## Project Structure

```
WhatsAppTxt2Book/
  src/              # Core application source
  web/              # Web console frontend
  tests/            # Test suite
  docs/             # Documentation
  settings.example.ini  # Configuration template
  pyproject.toml    # Project metadata and dependencies
  start.py          # Application entry point
```