
# Графический интерфейс приложения.
# Интерфейс построен на Tkinter, чтобы проект запускался без дополнительных GUI-библиотек.


from __future__ import annotations

import csv
import random
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional, Tuple

from app.database import DatabaseManager
from app.pathfinder import SearchResult, find_shortest_path

Point = Tuple[int, int]

CELL_SIZE = 22
DEFAULT_SIZE = 30

COLORS = {
    "normal": "white",
    "wall": "#222222",
    "forest": "#9ad18b",
    "sand": "#f3d17c",
    "water": "#8fc6ff",
    "visited": "#ffd28a",
    "path": "#3a6ff7",
    "start": "#2ecc71",
    "goal": "#e74c3c",
}

CSV_TO_CELL = {
    "N": "normal",
    "0": "normal",
    ".": "normal",
    "W": "wall",
    "1": "wall",
    "#": "wall",
    "F": "forest",
    "S": "sand",
    "A": "water",
}

CELL_TO_CSV = {
    "normal": "N",
    "wall": "W",
    "forest": "F",
    "sand": "S",
    "water": "A",
}


class LeePathfinderApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Поиск кратчайшего пути: модифицированный алгоритм Ли")

        self.db: Optional[DatabaseManager] = None
        self.grid_id: Optional[int] = None
        self.grid: List[List[str]] = []
        self.start: Optional[Point] = None
        self.goal: Optional[Point] = None
        self.path: List[Point] = []
        self.visited_order: List[Point] = []
        self.tool = tk.StringVar(value="wall")
        self.animate_search = tk.BooleanVar(value=True)
        self.size_var = tk.IntVar(value=DEFAULT_SIZE)
        self.status_var = tk.StringVar(value="Готово")

        self._init_database()
        self._build_ui()
        self.new_grid(DEFAULT_SIZE)

    def _init_database(self) -> None:
        try:
            self.db = DatabaseManager()
        except Exception as exc:
            self.db = None
            messagebox.showwarning(
                "База данных недоступна",
                f"Приложение запустится без сохранения в БД. Ошибка: {exc}",
            )

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=8)
        main.pack(fill="both", expand=True)

        controls = ttk.Frame(main)
        controls.pack(fill="x", pady=(0, 8))

        ttk.Label(controls, text="Размер:").pack(side="left")
        ttk.Spinbox(controls, from_=5, to=80, width=5, textvariable=self.size_var).pack(side="left", padx=4)
        ttk.Button(controls, text="Новая сетка", command=lambda: self.new_grid(self.size_var.get())).pack(side="left", padx=4)
        ttk.Button(controls, text="Случайные препятствия", command=self.add_random_walls).pack(side="left", padx=4)
        ttk.Button(controls, text="Найти путь", command=self.run_search).pack(side="left", padx=4)
        ttk.Button(controls, text="Очистить путь", command=self.clear_path).pack(side="left", padx=4)

        db_controls = ttk.Frame(main)
        db_controls.pack(fill="x", pady=(0, 8))
        ttk.Button(db_controls, text="Сохранить в БД", command=self.save_to_db).pack(side="left", padx=4)
        ttk.Button(db_controls, text="Загрузить последнюю сетку", command=self.load_from_db).pack(side="left", padx=4)
        ttk.Button(db_controls, text="Импорт CSV", command=self.import_csv).pack(side="left", padx=4)
        ttk.Button(db_controls, text="Экспорт CSV", command=self.export_csv).pack(side="left", padx=4)
        ttk.Checkbutton(db_controls, text="Визуализация поиска", variable=self.animate_search).pack(side="left", padx=12)

        tools = ttk.LabelFrame(main, text="Инструменты")
        tools.pack(fill="x", pady=(0, 8))

        tool_items = [
            ("Препятствие", "wall"),
            ("Обычная клетка", "normal"),
            ("Лес", "forest"),
            ("Песок", "sand"),
            ("Вода", "water"),
            ("Старт", "start"),
            ("Финиш", "goal"),
        ]
        for text, value in tool_items:
            ttk.Radiobutton(tools, text=text, value=value, variable=self.tool).pack(side="left", padx=4)

        self.canvas = tk.Canvas(main, bg="white")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_click)

        status = ttk.Label(main, textvariable=self.status_var, anchor="w")
        status.pack(fill="x", pady=(8, 0))

    def new_grid(self, size: int) -> None:
        size = max(5, min(80, int(size)))
        self.grid = [["normal" for _ in range(size)] for _ in range(size)]
        self.start = None
        self.goal = None
        self.path = []
        self.visited_order = []
        self.grid_id = None
        self.canvas.config(width=size * CELL_SIZE, height=size * CELL_SIZE)
        self.draw_grid()
        self.status_var.set(f"Создана новая сетка {size}×{size}")

    def add_random_walls(self) -> None:
        if not self.grid:
            return
        for y, row in enumerate(self.grid):
            for x, _ in enumerate(row):
                if (x, y) not in (self.start, self.goal):
                    self.grid[y][x] = "wall" if random.random() < 0.18 else "normal"
        self.clear_path(redraw=False)
        self.draw_grid()
        self.status_var.set("Добавлены случайные препятствия")

    def cell_from_event(self, event) -> Optional[Point]:
        x = event.x // CELL_SIZE
        y = event.y // CELL_SIZE
        if self.grid and 0 <= y < len(self.grid) and 0 <= x < len(self.grid[0]):
            return int(x), int(y)
        return None

    def on_canvas_click(self, event) -> None:
        cell = self.cell_from_event(event)
        if cell is None:
            return

        x, y = cell
        selected_tool = self.tool.get()
        self.clear_path(redraw=False)

        if selected_tool == "start":
            if self.goal == cell:
                self.goal = None
            self.start = cell
            self.grid[y][x] = "normal"
        elif selected_tool == "goal":
            if self.start == cell:
                self.start = None
            self.goal = cell
            self.grid[y][x] = "normal"
        else:
            if self.start == cell:
                self.start = None
            if self.goal == cell:
                self.goal = None
            self.grid[y][x] = selected_tool

        self.draw_grid()

    def draw_grid(self) -> None:
        self.canvas.delete("all")
        if not self.grid:
            return

        for y, row in enumerate(self.grid):
            for x, cell_type in enumerate(row):
                color = COLORS.get(cell_type, "white")
                if (x, y) in self.visited_order:
                    color = COLORS["visited"]
                if (x, y) in self.path:
                    color = COLORS["path"]
                if self.start == (x, y):
                    color = COLORS["start"]
                if self.goal == (x, y):
                    color = COLORS["goal"]
                x1, y1 = x * CELL_SIZE, y * CELL_SIZE
                x2, y2 = x1 + CELL_SIZE, y1 + CELL_SIZE
                self.canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline="#cccccc")

    def clear_path(self, redraw: bool = True) -> None:
        self.path = []
        self.visited_order = []
        if redraw:
            self.draw_grid()
            self.status_var.set("Путь очищен")

    def run_search(self) -> None:
        if self.start is None or self.goal is None:
            messagebox.showinfo("Недостаточно данных", "Выберите стартовую и целевую точки")
            return

        result = find_shortest_path(self.grid, self.start, self.goal)
        self.path = result.path
        self.visited_order = []

        if self.animate_search.get() and result.visited_order:
            self._animate_result(result, index=0)
        else:
            self.visited_order = result.visited_order
            self.draw_grid()
            self._finish_search(result)

    def _animate_result(self, result: SearchResult, index: int) -> None:
        if index < len(result.visited_order):
            self.visited_order = result.visited_order[: index + 1]
            self.draw_grid()
            self.root.after(8, lambda: self._animate_result(result, index + 1))
        else:
            self.path = result.path
            self.draw_grid()
            self._finish_search(result)

    def _finish_search(self, result: SearchResult) -> None:
        if result.path:
            self.status_var.set(
                f"{result.message}. Длина пути: {len(result.path)} клеток, стоимость: {result.total_cost:.3f}"
            )
            if self.db and self.start and self.goal:
                try:
                    self.db.save_path(self.grid_id, self.start, self.goal, result.total_cost, result.path)
                except Exception as exc:
                    self.status_var.set(f"Путь найден, но не сохранён в БД: {exc}")
        else:
            self.status_var.set(f"{result.message}. Просмотрено клеток: {len(result.visited_order)}")

    def save_to_db(self) -> None:
        if not self.db:
            messagebox.showerror("Ошибка", "База данных недоступна")
            return
        name = f"grid_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        try:
            self.grid_id = self.db.save_grid(name, self.grid)
            self.status_var.set(f"Сетка сохранена в БД: id={self.grid_id}, имя={name}")
        except Exception as exc:
            messagebox.showerror("Ошибка сохранения", str(exc))

    def load_from_db(self) -> None:
        if not self.db:
            messagebox.showerror("Ошибка", "База данных недоступна")
            return
        try:
            data = self.db.load_latest_grid()
            if not data:
                messagebox.showinfo("Нет данных", "В БД пока нет сохранённых сеток")
                return
            self.grid_id, name, self.grid = data
            self.start = None
            self.goal = None
            self.clear_path(redraw=False)
            self.size_var.set(len(self.grid))
            self.canvas.config(width=len(self.grid[0]) * CELL_SIZE, height=len(self.grid) * CELL_SIZE)
            self.draw_grid()
            self.status_var.set(f"Загружена сетка из БД: id={self.grid_id}, имя={name}")
        except Exception as exc:
            messagebox.showerror("Ошибка загрузки", str(exc))

    def import_csv(self) -> None:
        path = filedialog.askopenfilename(
            title="Выберите CSV-файл",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            new_grid: List[List[str]] = []
            with open(path, "r", encoding="utf-8") as file:
                reader = csv.reader(file)
                for row in reader:
                    new_grid.append([CSV_TO_CELL.get(value.strip().upper(), "normal") for value in row])
            if not new_grid or len({len(row) for row in new_grid}) != 1:
                raise ValueError("CSV должен содержать прямоугольную сетку")
            self.grid = new_grid
            self.start = None
            self.goal = None
            self.clear_path(redraw=False)
            self.canvas.config(width=len(self.grid[0]) * CELL_SIZE, height=len(self.grid) * CELL_SIZE)
            self.draw_grid()
            self.status_var.set(f"CSV импортирован: {path}")
        except Exception as exc:
            messagebox.showerror("Ошибка импорта", str(exc))

    def export_csv(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Сохранить CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="") as file:
                writer = csv.writer(file)
                for row in self.grid:
                    writer.writerow([CELL_TO_CSV.get(cell, "N") for cell in row])
            self.status_var.set(f"CSV экспортирован: {path}")
        except Exception as exc:
            messagebox.showerror("Ошибка экспорта", str(exc))


def run_app() -> None:
    root = tk.Tk()
    app = LeePathfinderApp(root)
    root.mainloop()
    if app.db:
        app.db.close()
