"""
Centralized environment & Supabase configuration loader for FastAPI backend.
Loads root `.env` once via python-dotenv and resolves key name aliases across
local dev, Docker, and Render deployments.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def get_supabase_url() -> str:
    """Return the configured Supabase project URL, or empty string if unset."""
    return (
        os.getenv("SUPABASE_URL", "").strip()
        or os.getenv("VITE_SUPABASE_URL", "").strip()
        or os.getenv("NEXT_PUBLIC_SUPABASE_URL", "").strip()
    )


def get_supabase_key() -> str:
    """Return the highest-privilege available Supabase API key."""
    return (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        or os.getenv("SUPABASE_KEY", "").strip()
        or os.getenv("SUPABASE_SECRET_KEY", "").strip()
        or os.getenv("SUPABASE_ANON_KEY", "").strip()
        or os.getenv("VITE_SUPABASE_ANON_KEY", "").strip()
        or os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "").strip()
    )
