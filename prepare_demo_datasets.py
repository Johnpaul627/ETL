import csv
from pathlib import Path

ROOT = Path("demo/datasets")

columns = [
    "id", "user_id", "location", "model_id",
    "model_name", "issue_id", "issue_label",
    "outcome", "created_at", "session_id",
    "support_mode", "is_final", "video_watched",
    "steps_completed", "total_steps", "last_step_id"
]

models = [
    "  Pace  HD ",
    "Pace HD",
    "Humax HD",
    "  Humax  HD ",
    "GIEC HD",
    "GIEC HD"
]

success = []

for i, model in enumerate(models, 1):
    success.append({
        "id": f"00000000-0000-4000-8000-{i:012d}",
        "user_id": 9000 + i,
        "location": "Balayan",
        "model_id": f"model_{i}",
        "model_name": model,
        "issue_id": "weak_signal",
        "issue_label": "Weak / Pixelated Signal",
        "outcome": "resolved",
        "created_at": f"2026-11-28T10:0{i}:00",
        "session_id": f"SQA-DEMO-{i:03d}",
        "support_mode": "full",
        "is_final": 1,
        "video_watched": 0,
        "steps_completed": 4,
        "total_steps": 4,
        "last_step_id": "final"
    })

failed = [dict(row) for row in success]

# Intentional canonical ID collision:
# "Pace HD" and "Pace-HD" both produce model_pace_hd.
failed[1]["model_name"] = "Pace-HD"

for scenario, rows in [
    ("success", success),
    ("failed", failed)
]:
    folder = ROOT / scenario
    folder.mkdir(parents=True, exist_ok=True)

    path = folder / "troubleshoot_outcomes.csv"

    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    print("=" * 55)
    print("DATASET:", scenario.upper())
    print("FILE:", path)
    print("RECORDS:", len(rows))
    print("COLUMNS:", len(columns))
    print("=" * 55)

print("BOTH DEMONSTRATION DATASETS CREATED.")
