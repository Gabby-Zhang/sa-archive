#!/usr/bin/env python3
"""
Politico Paris Playbook → Supabase

Accepts structured JSON via stdin:
  {
    "schedule": [
      {
        "person": "Gabriel Attal",
        "event_date": "2026-06-08",
        "title": "Visite lycée François Villon à Beaugency",
        "location": "Beaugency, Loiret",
        "time": "10h00",          # optional
        "source_url": "https://www.politico.eu/newsletter/paris-playbook/..."
      }
    ],
    "news": [
      {
        "title": "Attal lance sa campagne présidentielle",
        "summary": "Gabriel Attal a tenu son premier meeting...",
        "person": "Gabriel Attal",      # or "Stéphane Séjourné" or "S&A"
        "published_at": "2026-06-08T05:05:00",
        "source_url": "https://www.politico.eu/newsletter/paris-playbook/..."
      }
    ],
    "email_date": "2026-06-08",   # ISO date of the email (for dedup tracking)
    "email_subject": "Retailleau sort le bâton du retour"
  }

Credentials: reads from .streamlit/secrets.toml first, then env vars.
"""
import os
import sys
import json
import hashlib
from datetime import datetime

# ── Credentials ──────────────────────────────────────────────────────────────
def _load_creds():
    # 1. Try .streamlit/secrets.toml (local dev + scheduled agent)
    import pathlib
    secrets_path = pathlib.Path(__file__).parent.parent / ".streamlit" / "secrets.toml"
    if secrets_path.exists():
        try:
            import toml
            s = toml.load(str(secrets_path))
            url = s.get("SUPABASE_URL", "")
            key = s.get("SUPABASE_SERVICE_KEY") or s.get("SUPABASE_KEY", "")
            if url and key:
                return url, key
        except Exception as e:
            print(f"   ⚠️  Could not read secrets.toml: {e}", file=sys.stderr)

    # 2. Fall back to environment variables (GitHub Actions)
    url = os.environ.get("SUPABASE_URL", "")
    key = os.environ.get("SUPABASE_SERVICE_KEY") or os.environ.get("SUPABASE_KEY", "")
    if url and key:
        return url, key

    raise RuntimeError(
        "Supabase credentials not found. "
        "Create .streamlit/secrets.toml with SUPABASE_URL + SUPABASE_SERVICE_KEY, "
        "or set those as environment variables."
    )


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schedule_similarity import similar  # noqa: E402

SUPABASE_URL, SUPABASE_KEY = _load_creds()
from supabase import create_client
db = create_client(SUPABASE_URL, SUPABASE_KEY)

PLAYBOOK_SOURCE = "Paris Playbook · Politico"
PLAYBOOK_TAG    = "[PLAYBOOK]"


# ── Schedule insertion ────────────────────────────────────────────────────────
def insert_schedule(items: list[dict], email_subject: str) -> int:
    """Insert schedule entries, skipping ones already in the table for the same
    person + date with a similar title (any source, not just Playbook).

    Playbook runs twice a day and looks back several days, and claude rewords the
    same sentence each run, so an exact title match is not enough: 2026-12-02 got
    the same Hollande meeting eight times. Earlier this only looked at Gabriel
    Attal's rows, so every Séjourné entry was re-inserted on every run.
    """
    if not items:
        return 0

    dates = sorted({i.get("event_date", "") for i in items if i.get("event_date")})
    existing: dict[tuple, list[str]] = {}   # (person, date) -> titles
    if dates:
        try:
            rows = (
                db.table("schedule")
                .select("person,event_date,title")
                .gte("event_date", dates[0])
                .lte("event_date", dates[-1])
                .execute().data or []
            )
            for r in rows:
                existing.setdefault((r["person"], str(r["event_date"])[:10]), []).append(r.get("title") or "")
        except Exception as e:
            print(f"   ⚠️  Could not fetch existing schedule entries: {e}", file=sys.stderr)

    inserted = 0
    for item in items:
        person = item.get("person", "Gabriel Attal")
        title = item.get("title", "")
        k = (person, item.get("event_date", ""))
        dup = next((t for t in existing.get(k, []) if similar(t, title)), None)
        if dup is not None:
            print(f"   ↩️  Skip (already exists): {k[1]} · {title[:50]}  ≈ {dup[:50]}")
            continue

        row = {
            "person":      person,
            "event_date":  item["event_date"],
            "title":       title,
            "location":    item.get("location", ""),
            "description": f"{PLAYBOOK_TAG} {email_subject or ''}".strip(),
            "source_url":  item.get("source_url", "https://www.politico.eu/newsletter/paris-playbook/"),
        }
        try:
            db.table("schedule").insert(row).execute()
            inserted += 1
            existing.setdefault(k, []).append(title)
            print(f"   ✅ Schedule: {row['event_date']} · {row['title'][:60]}")
        except Exception as e:
            print(f"   ⚠️  Insert schedule error: {e}", file=sys.stderr)

    return inserted


# ── News insertion ────────────────────────────────────────────────────────────
def insert_news(items: list[dict]) -> int:
    """Insert news items, dedup by URL hash."""
    if not items:
        return 0

    inserted = 0
    for item in items:
        url = item.get("source_url", "")
        # Use url+title hash as unique ID
        uid = hashlib.md5((url + item.get("title","")).encode()).hexdigest()

        row = {
            "id":           uid,
            "title":        item["title"],
            "url":          url,
            "source":       PLAYBOOK_SOURCE,
            "person":       item.get("person", "Gabriel Attal"),
            "published_at": item.get("published_at", datetime.now().isoformat()),
            "summary":      item.get("summary", "")[:500],
        }
        try:
            db.table("news").upsert(row, on_conflict="id").execute()
            inserted += 1
            print(f"   ✅ News: {row['title'][:70]}")
        except Exception as e:
            print(f"   ⚠️  Upsert news error: {e}", file=sys.stderr)

    return inserted


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    raw = sys.stdin.read().strip()
    if not raw:
        print("No input received via stdin.", file=sys.stderr)
        sys.exit(1)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"Invalid JSON: {e}", file=sys.stderr)
        sys.exit(1)

    email_subject = data.get("email_subject", "")
    schedule_items = data.get("schedule", [])
    news_items     = data.get("news", [])

    print(f"\n📰  Paris Playbook: {email_subject}")
    print(f"   📅 {len(schedule_items)} schedule entries · 📰 {len(news_items)} news items")

    s_count = insert_schedule(schedule_items, email_subject)
    n_count = insert_news(news_items)

    print(f"\n✅ Done — inserted {s_count} schedule + {n_count} news items.")


if __name__ == "__main__":
    main()
