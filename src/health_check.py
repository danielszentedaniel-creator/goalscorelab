"""Napi ellenőrzés (health.yml): ha valami több mint 6 órája hibás, vagy a frissítés leállt, a futás hibával
áll le, és erről a GitHub e-mailt küld a tulajdonosnak. Naponta egyszer fut, így legfeljebb egy e-mail jön."""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STALE_HOURS = 8        # ha ennyi ideje nincs adatfrissítő commit, a frissítés valószínűleg leállt


def main():
    now = datetime.now(timezone.utc)
    problems, lines = [], []
    try:
        data = json.loads((ROOT / "data" / "health.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
        problems.append("Hiányzik a data/health.json: az állapotellenőrzés nem futott le.")
    alert = timedelta(hours=data.get("alert_hours", 6))
    for k, c in (data.get("checks") or {}).items():
        mark = {"ok": "✅", "warn": "🟡", "error": "❌", "off": "⚪"}.get(c.get("status"), "?")
        lines.append(f"{mark} {c.get('label', k)}")
        lines += [f"    - {i}" for i in c.get("items", [])]
        if c.get("status") == "error" and c.get("since"):
            since = datetime.fromisoformat(c["since"])
            if now - since >= alert:
                problems.append(f"{c.get('label', k)} – {int((now - since).total_seconds() // 3600)} órája")
    try:
        ts = subprocess.run(["git", "log", "-1", "--author=goalscorelab-bot", "--format=%ct"], cwd=ROOT,
                            capture_output=True, text=True, check=True).stdout.strip()
        last = datetime.fromtimestamp(int(ts), timezone.utc) if ts else None
    except (subprocess.CalledProcessError, ValueError, OSError):
        last = None
    if last is None or now - last > timedelta(hours=STALE_HOURS):
        problems.append(f"Nincs adatfrissítés {STALE_HOURS} órája (utolsó: {last.isoformat() if last else 'ismeretlen'})")
    else:
        lines.append(f"✅ Utolsó adatfrissítés: {last.isoformat(timespec='minutes')}")
    report = "\n".join(lines)
    print(report)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("## GoalScoreLab állapot\n\n" + ("**Hibák:**\n" + "\n".join(f"- {p}" for p in problems) + "\n\n" if problems else "Minden rendben.\n\n")
                    + "```\n" + report + "\n```\n")
    if problems:
        print("\nHIBA – javítás kell:")
        for p in problems:
            print(" -", p)
        sys.exit(1)
    print("\nMinden rendben.")


if __name__ == "__main__":
    main()
