import sqlite3
from pathlib import Path

from pydantic import BaseModel


class UsageEntry(BaseModel):
    user: str
    category: str
    model_id: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    cache_hit: bool
    escalations: int


_COLUMNS = list(UsageEntry.model_fields)


class UsageLog:
    def __init__(self, path: Path) -> None:
        self._db = sqlite3.connect(path)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS usage ("
            "id INTEGER PRIMARY KEY, user TEXT, category TEXT, model_id TEXT, "
            "input_tokens INTEGER, output_tokens INTEGER, cost_usd REAL, "
            "cache_hit INTEGER, escalations INTEGER)"
        )

        self._db.execute(
            "CREATE TABLE IF NOT EXISTS baseline (usage_id INTEGER PRIMARY KEY, usd REAL NOT NULL)"
        )

        self._db.execute(
            "CREATE TABLE IF NOT EXISTS usage_time (usage_id INTEGER PRIMARY KEY, "
            "recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS feedback ("
            "id INTEGER PRIMARY KEY, user TEXT NOT NULL, model_id TEXT NOT NULL, "
            "category TEXT NOT NULL, helpful INTEGER NOT NULL, retried INTEGER NOT NULL, "
            "recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )

    def savings(self) -> dict[str, float | int]:
        total, compared, baseline, actual = self._db.execute(
            "SELECT COUNT(*), COUNT(b.usd), COALESCE(SUM(b.usd), 0), "
            "COALESCE(SUM(CASE WHEN b.usd IS NOT NULL THEN u.cost_usd END), 0) "
            "FROM usage AS u LEFT JOIN baseline AS b ON b.usage_id = u.id"
        ).fetchone()
        return {
            "compared_requests": compared,
            "unpriced_requests": total - compared,
            "baseline_usd": baseline,
            "actual_usd": actual,
            "savings_usd": baseline - actual,
        }

    def close(self) -> None:
        self._db.close()

    def record(self, entry: UsageEntry, *, baseline_usd: float | None = None) -> None:
        placeholders = ", ".join("?" for _ in _COLUMNS)
        with self._db:
            cursor = self._db.execute(
                f"INSERT INTO usage ({', '.join(_COLUMNS)}) VALUES ({placeholders})",
                [getattr(entry, c) for c in _COLUMNS],
            )

            self._db.execute("INSERT INTO usage_time (usage_id) VALUES (?)", (cursor.lastrowid,))
            if baseline_usd is not None:
                self._db.execute(
                    "INSERT INTO baseline VALUES (?, ?)", (cursor.lastrowid, baseline_usd)
                )

    def record_feedback(
        self, *, user: str, model_id: str, category: str, helpful: bool, retried: bool
    ) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO feedback (user, model_id, category, helpful, retried) "
                "VALUES (?, ?, ?, ?, ?)",
                (user, model_id, category, helpful, retried),
            )

    def feedback_success_rates(self, category: str, minimum_responses: int = 5) -> dict[str, float]:
        rows = self._db.execute(
            "SELECT model_id, SUM(CASE WHEN helpful = 1 AND retried = 0 THEN 1 ELSE 0 END), "
            "COUNT(*) FROM feedback WHERE category = ? GROUP BY model_id",
            (category,),
        )
        return {
            model_id: (successes + 1) / (responses + 2)
            for model_id, successes, responses in rows
            if responses >= minimum_responses
        }

    def entries(self) -> list[UsageEntry]:
        rows = self._db.execute(f"SELECT {', '.join(_COLUMNS)} FROM usage ORDER BY id")
        return [UsageEntry(**dict(zip(_COLUMNS, row, strict=True))) for row in rows]

    def spend_by_user(self) -> dict[str, float]:
        return self._spend_by("user")

    def spend_by_model(self) -> dict[str, float]:
        return self._spend_by("model_id")

    def _spend_by(self, column: str) -> dict[str, float]:
        # column is always an internal constant, never user input
        rows = self._db.execute(
            f"SELECT {column}, SUM(cost_usd) FROM usage GROUP BY {column} ORDER BY {column}"
        )
        return dict(rows.fetchall())
