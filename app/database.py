#Модуль хранения данных.
#По умолчанию работает с SQLite, чтобы проект запускался без настройки сервера.
#Для строгого соответствия заданию можно переключиться на PostgreSQL в config.json.


from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

Point = Tuple[int, int]


class DatabaseManager:
    def __init__(self, config_path: str = "config.json") -> None:
        self.config = self._load_config(config_path)
        self.mode = self.config.get("database", {}).get("mode", "sqlite")
        self.connection = self._connect()
        self.ensure_schema()

    def _load_config(self, config_path: str) -> Dict[str, Any]:
        if not os.path.exists(config_path):
            return {"database": {"mode": "sqlite", "sqlite_path": "data/pathfinder.db"}}
        with open(config_path, "r", encoding="utf-8") as file:
            return json.load(file)

    def _connect(self):
        db_config = self.config.get("database", {})
        if self.mode == "postgresql":
            try:
                import psycopg2
            except ImportError as exc:
                raise RuntimeError(
                    "Для PostgreSQL установите зависимость: pip install psycopg2-binary"
                ) from exc

            return psycopg2.connect(
                host=db_config.get("host", "localhost"),
                port=db_config.get("port", 5432),
                database=db_config.get("database", "lee_pathfinder"),
                user=db_config.get("user", "postgres"),
                password=db_config.get("password", "postgres"),
            )

        sqlite_path = db_config.get("sqlite_path", "data/pathfinder.db")
        os.makedirs(os.path.dirname(sqlite_path), exist_ok=True)
        return sqlite3.connect(sqlite_path)

    def _execute(self, sql: str, params: tuple = ()):
        cursor = self.connection.cursor()
        cursor.execute(sql, params)
        return cursor

    def _placeholder(self) -> str:
        return "%s" if self.mode == "postgresql" else "?"

    def ensure_schema(self) -> None:
        cursor = self.connection.cursor()
        if self.mode == "postgresql":
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS grids (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS cells (
                    id SERIAL PRIMARY KEY,
                    grid_id INTEGER NOT NULL REFERENCES grids(id) ON DELETE CASCADE,
                    x INTEGER NOT NULL,
                    y INTEGER NOT NULL,
                    cell_type VARCHAR(32) NOT NULL,
                    terrain_cost REAL NOT NULL,
                    UNIQUE(grid_id, x, y)
                );
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS paths (
                    id SERIAL PRIMARY KEY,
                    grid_id INTEGER REFERENCES grids(id) ON DELETE SET NULL,
                    start_x INTEGER NOT NULL,
                    start_y INTEGER NOT NULL,
                    end_x INTEGER NOT NULL,
                    end_y INTEGER NOT NULL,
                    total_cost REAL NOT NULL,
                    path_json TEXT NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
        else:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS grids (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS cells (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    grid_id INTEGER NOT NULL,
                    x INTEGER NOT NULL,
                    y INTEGER NOT NULL,
                    cell_type TEXT NOT NULL,
                    terrain_cost REAL NOT NULL,
                    UNIQUE(grid_id, x, y),
                    FOREIGN KEY(grid_id) REFERENCES grids(id) ON DELETE CASCADE
                );
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS paths (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    grid_id INTEGER,
                    start_x INTEGER NOT NULL,
                    start_y INTEGER NOT NULL,
                    end_x INTEGER NOT NULL,
                    end_y INTEGER NOT NULL,
                    total_cost REAL NOT NULL,
                    path_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(grid_id) REFERENCES grids(id) ON DELETE SET NULL
                );
                """
            )
        self.connection.commit()

    @staticmethod
    def _terrain_cost(cell_type: str) -> float:
        return {
            "normal": 1.0,
            "forest": 1.6,
            "sand": 2.0,
            "water": 3.0,
            "wall": 999999.0,
        }.get(cell_type, 1.0)

    def save_grid(self, name: str, grid: List[List[str]]) -> int:
        height = len(grid)
        width = len(grid[0]) if height else 0
        now = datetime.now().isoformat(timespec="seconds")
        ph = self._placeholder()

        cursor = self.connection.cursor()
        if self.mode == "postgresql":
            cursor.execute(
                f"INSERT INTO grids(name, width, height, created_at) VALUES ({ph}, {ph}, {ph}, {ph}) RETURNING id",
                (name, width, height, now),
            )
            grid_id = cursor.fetchone()[0]
        else:
            cursor.execute(
                f"INSERT INTO grids(name, width, height, created_at) VALUES ({ph}, {ph}, {ph}, {ph})",
                (name, width, height, now),
            )
            grid_id = cursor.lastrowid

        for y, row in enumerate(grid):
            for x, cell_type in enumerate(row):
                cursor.execute(
                    f"""
                    INSERT INTO cells(grid_id, x, y, cell_type, terrain_cost)
                    VALUES ({ph}, {ph}, {ph}, {ph}, {ph})
                    """,
                    (grid_id, x, y, cell_type, self._terrain_cost(cell_type)),
                )

        self.connection.commit()
        return int(grid_id)

    def load_latest_grid(self) -> Optional[Tuple[int, str, List[List[str]]]]:
        ph = self._placeholder()
        cursor = self.connection.cursor()
        cursor.execute("SELECT id, name, width, height FROM grids ORDER BY id DESC LIMIT 1")
        row = cursor.fetchone()
        if not row:
            return None

        grid_id, name, width, height = row
        grid = [["normal" for _ in range(width)] for _ in range(height)]
        cursor.execute(f"SELECT x, y, cell_type FROM cells WHERE grid_id = {ph}", (grid_id,))
        for x, y, cell_type in cursor.fetchall():
            grid[y][x] = cell_type
        return int(grid_id), name, grid

    def save_path(self, grid_id: Optional[int], start: Point, end: Point, total_cost: float, path: List[Point]) -> None:
        ph = self._placeholder()
        now = datetime.now().isoformat(timespec="seconds")
        self._execute(
            f"""
            INSERT INTO paths(grid_id, start_x, start_y, end_x, end_y, total_cost, path_json, created_at)
            VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})
            """,
            (
                grid_id,
                start[0],
                start[1],
                end[0],
                end[1],
                total_cost,
                json.dumps(path, ensure_ascii=False),
                now,
            ),
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()
