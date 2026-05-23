-- Структура базы данных PostgreSQL для проекта поиска кратчайшего пути

CREATE TABLE IF NOT EXISTS grids (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cells (
    id SERIAL PRIMARY KEY,
    grid_id INTEGER NOT NULL REFERENCES grids(id) ON DELETE CASCADE,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    cell_type VARCHAR(32) NOT NULL,
    terrain_cost REAL NOT NULL,
    UNIQUE(grid_id, x, y)
);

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
