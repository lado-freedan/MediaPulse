# MediaPulse — AI Audio & Guitar Tablature Extraction SaaS

MediaPulse is a production-ready, full-stack media processing backend built with Django REST Framework, Celery, Redis, PostgreSQL, and Librosa. It extracts BPM, Musical Key, Synchronized Chord Timelines, and **6-String Guitar Tablature (MelodyNote) from uploaded audio files or YouTube URLs, complete with real-time pitch transposition and a Free / Pro SaaS subscription engine.

---

## Key Features

- Audio & YouTube Ingestion:** Supports direct audio uploads (MP3, WAV, FLAC) and YouTube URL extraction via yt-dlp and FFmpeg.
- Music Information Retrieval (MIR) Engine:
  - Tempo (BPM) and musical key detection using Librosa.
  - Time-stamped chord progression timeline (ChordTimeline).
  - Harmonic separation + librosa.pyin pitch tracking tuned for clean and distorted/heavy guitar tracks, mapped automatically to guitar string & fret coordinates (MelodyNote).
- Real-Time Transposition: Instant semitone shifting (?transpose=-2 to +6) across musical keys, chords, MIDI notes, and guitar fret positions.
- **SaaS Subscription & Quota Enforcement (Free vs Pro):
  - Free Tier: Up to 2 song analyses per day, full BPM/Key/Chord access, Pro-gated guitar tablature.
  - Pro Tier:** Unlimited daily analyses, full guitar tablature & melody notes, and audio reprocessing (reprocess).
- Asynchronous Processing: Non-blocking background audio pipeline powered by Celery and Redis.
- Interactive API Docs & CI: OpenAPI 3.0 schema with Swagger UI (/api/docs/) and Redoc (/api/redoc/), backed by automated GitHub Actions CI tests.

---

## Tech Stack

- Backend: Python 3.11, Django, Django REST Framework, SimpleJWT
- Audio & DSP: Librosa, NumPy, SciPy, yt-dlp, FFmpeg
- Task Queue & Broker: Celery, Redis
- Database: PostgreSQL 15
- DevOps & Docs: Docker, Docker Compose, Gunicorn, WhiteNoise, drf-spectacular, GitHub Actions

---

## Quick Start (Development)

1. Clone the repository & configure environment variables:
   ```bash
   git clone <your-repo-url>
   cd media_pulse
   cp .env.example .env