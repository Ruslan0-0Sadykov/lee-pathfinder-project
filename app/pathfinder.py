"""
Модуль алгоритма поиска кратчайшего пути.
Используется модифицированный алгоритм Ли: для равных весов это BFS,
а для разных длин шагов и типов поверхности используется Дейкстра.
"""

from __future__ import annotations

from dataclasses import dataclass
from heapq import heappop, heappush
from math import sqrt
from typing import Dict, Iterable, List, Optional, Set, Tuple

Point = Tuple[int, int]


@dataclass(frozen=True)
class SearchResult:
    path: List[Point]
    total_cost: float
    visited_order: List[Point]
    message: str


# Типы клеток.
# wall — препятствие, остальные типы проходимые, но имеют разные коэффициенты стоимости.
TERRAIN_COSTS: Dict[str, float] = {
    "normal": 1.0,
    "forest": 1.6,
    "sand": 2.0,
    "water": 3.0,
    "wall": float("inf"),
}


CARDINAL_MOVES = [(-1, 0), (1, 0), (0, -1), (0, 1)]
DIAGONAL_MOVES = [(-1, -1), (-1, 1), (1, -1), (1, 1)]
ROOT5_MOVES = [
    (-2, -1), (-2, 1), (2, -1), (2, 1),
    (-1, -2), (-1, 2), (1, -2), (1, 2),
]


def in_bounds(point: Point, width: int, height: int) -> bool:
    x, y = point
    return 0 <= x < width and 0 <= y < height


def is_passable(grid: List[List[str]], point: Point) -> bool:
    x, y = point
    return grid[y][x] != "wall"


def terrain_cost(grid: List[List[str]], point: Point) -> float:
    x, y = point
    return TERRAIN_COSTS.get(grid[y][x], 1.0)


def reconstruct_path(previous: Dict[Point, Point], start: Point, goal: Point) -> List[Point]:
    path = [goal]
    current = goal
    while current != start:
        current = previous[current]
        path.append(current)
    path.reverse()
    return path


def clear_diagonal_move(grid: List[List[str]], current: Point, target: Point) -> bool:
    """
    Диагональный ход запрещён, если он «срезает угол» между двумя препятствиями.
    Например, из (x, y) в (x+1, y+1) нельзя идти, если (x+1, y) или (x, y+1) — стена.
    """
    x, y = current
    tx, ty = target
    dx = tx - x
    dy = ty - y
    return is_passable(grid, (x + dx, y)) and is_passable(grid, (x, y + dy))


def supercover_cells_between(start: Point, end: Point) -> Set[Point]:
    """
    Возвращает набор клеток, через которые проходит отрезок между центрами start и end.
    Нужно для хода длиной sqrt(5), чтобы не было «перепрыгивания» через препятствие.
    """
    sx, sy = start
    ex, ey = end
    dx = ex - sx
    dy = ey - sy
    steps = max(abs(dx), abs(dy)) * 4
    cells: Set[Point] = set()
    for i in range(1, steps + 1):
        t = i / steps
        x = sx + dx * t
        y = sy + dy * t
        cells.add((round(x), round(y)))
    cells.discard(start)
    cells.add(end)
    return cells


def clear_root5_move(grid: List[List[str]], current: Point, target: Point) -> bool:
    height = len(grid)
    width = len(grid[0]) if height else 0
    for cell in supercover_cells_between(current, target):
        if not in_bounds(cell, width, height) or not is_passable(grid, cell):
            return False
    return True


def get_neighbors(grid: List[List[str]], point: Point) -> Iterable[Tuple[Point, float]]:
    height = len(grid)
    width = len(grid[0]) if height else 0
    x, y = point

    for dx, dy in CARDINAL_MOVES:
        target = (x + dx, y + dy)
        if in_bounds(target, width, height) and is_passable(grid, target):
            yield target, 1.0

    for dx, dy in DIAGONAL_MOVES:
        target = (x + dx, y + dy)
        if in_bounds(target, width, height) and is_passable(grid, target):
            if clear_diagonal_move(grid, point, target):
                yield target, sqrt(2)

    for dx, dy in ROOT5_MOVES:
        target = (x + dx, y + dy)
        if in_bounds(target, width, height) and is_passable(grid, target):
            if clear_root5_move(grid, point, target):
                yield target, sqrt(5)


def find_shortest_path(grid: List[List[str]], start: Point, goal: Point) -> SearchResult:
    """
    Ищет кратчайший путь с учётом:
    - препятствий;
    - горизонтальных/вертикальных шагов длиной 1;
    - диагональных шагов длиной sqrt(2);
    - нестандартных шагов длиной sqrt(5);
    - разных типов поверхности.
    """
    if not grid or not grid[0]:
        return SearchResult([], float("inf"), [], "Сетка пуста")

    height = len(grid)
    width = len(grid[0])

    if not in_bounds(start, width, height) or not in_bounds(goal, width, height):
        return SearchResult([], float("inf"), [], "Старт или финиш находятся вне сетки")

    if not is_passable(grid, start) or not is_passable(grid, goal):
        return SearchResult([], float("inf"), [], "Старт или финиш находятся на препятствии")

    if start == goal:
        return SearchResult([start], 0.0, [start], "Старт и финиш совпадают")

    distances: Dict[Point, float] = {start: 0.0}
    previous: Dict[Point, Point] = {}
    visited: Set[Point] = set()
    visited_order: List[Point] = []
    heap: List[Tuple[float, Point]] = [(0.0, start)]

    while heap:
        current_distance, current = heappop(heap)
        if current in visited:
            continue

        visited.add(current)
        visited_order.append(current)

        if current == goal:
            path = reconstruct_path(previous, start, goal)
            return SearchResult(path, current_distance, visited_order, "Путь найден")

        for neighbor, base_move_cost in get_neighbors(grid, current):
            if neighbor in visited:
                continue

            # Стоимость входа в клетку зависит от типа поверхности целевой клетки.
            new_distance = current_distance + base_move_cost * terrain_cost(grid, neighbor)
            if new_distance < distances.get(neighbor, float("inf")):
                distances[neighbor] = new_distance
                previous[neighbor] = current
                heappush(heap, (new_distance, neighbor))

    return SearchResult([], float("inf"), visited_order, "Путь не найден")
