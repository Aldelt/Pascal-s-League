import sys


def is_neighbor(p1, p2):
    x1, y1 = p1
    x2, y2 = p2
    return max(abs(x1 - x2), abs(y1 - y2)) == 1


def edges_intersect(a1, a2, b1, b2):
    if len({a1, a2, b1, b2}) < 4:
        return False
    ax1, ay1 = a1
    ax2, ay2 = a2
    bx1, by1 = b1
    bx2, by2 = b2
    if abs(ax1 - ax2) == 1 and abs(ay1 - ay2) == 1 and abs(bx1 - bx2) == 1 and abs(by1 - by2) == 1:
        return (ax1 + ax2 == bx1 + bx2) and (ay1 + ay2 == by1 + by2)
    return False


def polygon_area(poly):
    m = len(poly)
    area2 = 0
    for i in range(m):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % m]
        area2 += x1 * y2 - x2 * y1
    return abs(area2) / 2.0


def is_point_on_boundary(px, py, poly):
    m = len(poly)
    for i in range(m):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % m]
        if abs((px - x1) * (y2 - y1) - (py - y1) * (x2 - x1)) < 1e-9:
            if min(x1, x2) - 1e-9 <= px <= max(x1, x2) + 1e-9 and min(y1, y2) - 1e-9 <= py <= max(y1, y2) + 1e-9:
                return True
    return False


def is_point_strictly_inside(px, py, poly):
    if is_point_on_boundary(px, py, poly):
        return False
    m = len(poly)
    inside = False
    for i in range(m):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % m]
        if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def is_duplicate(p1, p2):
    if len(p1) != len(p2):
        return False
    m = len(p1)
    rev = list(reversed(p1))
    return any(all(p1[(i + s) % m] == p2[i] for i in range(m)) for s in range(m)) or \
           any(all(rev[(i + s) % m] == p2[i] for i in range(m)) for s in range(m))


def check_territory(n, grid, existing, new_poly):
    m = len(new_poly)
    for i in range(m):
        if not is_neighbor(new_poly[i], new_poly[(i + 1) % m]):
            return "Not neighbors", []
    for x, y in new_poly:
        if grid[y][x] == '.':
            return "No point", []
    if len({grid[y][x] for x, y in new_poly}) > 1:
        return "Different colors", []
    if len(set(new_poly)) < m:
        return "Self-intersection", []
    for i in range(m):
        a1, a2 = new_poly[i], new_poly[(i + 1) % m]
        for j in range(i + 2, m):
            if not (i == 0 and j == m - 1) and edges_intersect(a1, a2, new_poly[j], new_poly[(j + 1) % m]):
                return "Self-intersection", []
    for poly in existing:
        if is_duplicate(new_poly, poly):
            return "Duplicate", []

    pts = []
    for i in range(m):
        x1, y1 = new_poly[i]
        x2, y2 = new_poly[(i + 1) % m]
        pts.extend([(float(x1), float(y1)), ((x1 + x2) / 2.0, (y1 + y2) / 2.0)])
    for poly in existing:
        if any(is_point_strictly_inside(px, py, poly) for px, py in pts):
            return "Inside", []

    swallowed = []
    for idx, poly in enumerate(existing, 1):
        samples = []
        pm = len(poly)
        for i in range(pm):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % pm]
            samples.extend([(float(x1), float(y1)), ((x1 + x2) / 2.0, (y1 + y2) / 2.0)])
        if all(is_point_strictly_inside(px, py, new_poly) or is_point_on_boundary(px, py, new_poly) for px, py in samples) and \
           any(is_point_strictly_inside(px, py, new_poly) for px, py in samples):
            swallowed.append(idx)
    return "OK", swallowed


class GameEngine:
    def __init__(self, n):
        self.n = self.N = n
        self.grid = [['.' for _ in range(n + 1)] for _ in range(n + 1)]
        self.walls = []
        self.territories = []
        self.current_player = 'B'
        self.placed_this_turn = None
        self.wall_start = None
        self.scores = {'B': 0, 'R': 0}
        self.is_game_over = False
        self.winner = None

    @staticmethod
    def _fmt(v):
        return int(v) if float(v).is_integer() else round(v, 1)

    def _recalc_scores(self):
        self.scores = {
            'B': self._fmt(sum(t['area'] for t in self.territories if t['owner'] == 'B')),
            'R': self._fmt(sum(t['area'] for t in self.territories if t['owner'] == 'R'))
        }

    def cancel_turn(self):
        if self.placed_this_turn is not None:
            px, py = self.placed_this_turn
            self.grid[py][px] = '.'
            self.placed_this_turn = None
        self.wall_start = None

    def _end_turn(self):
        self.placed_this_turn = None
        self.wall_start = None
        self.current_player = 'R' if self.current_player == 'B' else 'B'
        if not self._has_moves():
            self.finish_game()

    def _can_build_wall(self, p1, p2, player):
        if p1 == p2 or not is_neighbor(p1, p2):
            return False, "Точки не соседние"
        x1, y1 = p1
        x2, y2 = p2
        if self.grid[y1][x1] != player or self.grid[y2][x2] != player:
            return False, "Только между своими точками"
        if any({w['p1'], w['p2']} == {p1, p2} for w in self.walls):
            return False, "Эта стенка уже построена"
        if any(edges_intersect(p1, p2, w['p1'], w['p2']) for w in self.walls):
            return False, "Стенка пересекает диагональ"
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        if any(is_point_strictly_inside(mx, my, t['points']) for t in self.territories):
            return False, "Нельзя строить внутри захваченной зоны"
        return True, "OK"

    def handle_node_click(self, x, y):
        if self.is_game_over or not (0 <= x <= self.n and 0 <= y <= self.n):
            return False, "Некорректный ход"
        cell = self.grid[y][x]
        p = self.current_player

        if self.placed_this_turn is None and self.wall_start is None:
            if cell == '.':
                if any(is_point_strictly_inside(float(x), float(y), t['points']) for t in self.territories):
                    return False, "Нельзя ходить внутри захваченной территории"
                self.grid[y][x] = p
                self.placed_this_turn = (x, y)
                self.wall_start = (x, y)
                has_nbr = any(self._can_build_wall((x, y), (x + dx, y + dy), p)
                              for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                              if (dx or dy) and 0 <= x + dx <= self.n and 0 <= y + dy <= self.n)
                if not has_nbr:
                    self._end_turn()
                    return True, "Точка поставлена. Ход передан"
                return True, "Кликните ещё раз по точке (завершить) или на 1 соседнюю (стенка)"
            elif cell == p:
                self.wall_start = (x, y)
                return True, "Выбрана точка. Кликните на 1 соседнюю свою точку"
            return False, "Клетка занята соперником"

        if (x, y) == self.wall_start:
            if self.placed_this_turn is not None:
                self._end_turn()
                return True, "Ход завершён без стенки"
            self.wall_start = None
            return True, "Выбор точки отменён"

        ok, err = self._can_build_wall(self.wall_start, (x, y), p)
        if not ok:
            return False, err

        p1, p2 = self.wall_start, (x, y)
        self.walls.append({'owner': p, 'p1': p1, 'p2': p2})
        msg = "Стенка построена! Ход передан"

        cycle = self._find_cycle(p, p1, p2)
        if cycle:
            status, swallowed = check_territory(self.n, ["".join(r) for r in self.grid],
                                                [t['points'] for t in self.territories], cycle)
            if status == "OK" and (area := polygon_area(cycle)) > 0:
                for idx in sorted(swallowed, reverse=True):
                    self.territories.pop(idx - 1)
                new_walls = []
                for w in self.walls:
                    wx1, wy1 = w['p1']
                    wx2, wy2 = w['p2']
                    if not is_point_strictly_inside((wx1 + wx2) / 2.0, (wy1 + wy2) / 2.0, cycle):
                        new_walls.append(w)
                self.walls = new_walls
                self.territories.append({'owner': p, 'points': cycle, 'area': area})
                self._recalc_scores()
                msg = f"Территория захвачена (+{self._fmt(area)})! Ход передан"

        self._end_turn()
        return True, msg

    def _find_cycle(self, player, start, target):
        adj = {}
        for w in self.walls:
            if w['owner'] == player:
                adj.setdefault(w['p1'], []).append(w['p2'])
                adj.setdefault(w['p2'], []).append(w['p1'])
        best = None

        def dfs(curr, path, vis):
            nonlocal best
            if curr == start and len(path) >= 3:
                if best is None or polygon_area(path) > polygon_area(best):
                    best = list(path)
                return
            for nxt in adj.get(curr, []):
                if not (curr == target and nxt == start) and nxt not in vis:
                    vis.add(nxt)
                    path.append(nxt)
                    dfs(nxt, path, vis)
                    path.pop()
                    vis.remove(nxt)

        dfs(target, [target], {target})
        return best

    def _has_moves(self):
        return any(
            self.grid[y][x] == '.' and not any(
                is_point_strictly_inside(float(x), float(y), t['points'])
                for t in self.territories
            )
            for y in range(self.n + 1)
            for x in range(self.n + 1)
        )

    def finish_game(self):
        self.is_game_over = True
        b, r = self.scores['B'], self.scores['R']
        self.winner = "Чёрные (B)" if b > r else ("Красные (R)" if r > b else "Ничья")
        return self.winner


if __name__ == "__main__":
    tokens = sys.stdin.read().split()
    if tokens:
        it = iter(tokens)
        n = int(next(it))
        grid = [next(it) for _ in range(n + 1)]
        existing = [[(int(next(it)), int(next(it))) for _ in range(int(next(it)))] for _ in range(int(next(it)))]
        new_poly = [(int(next(it)), int(next(it))) for _ in range(int(next(it)))]
        st, sw = check_territory(n, grid, existing, new_poly)
        print(st)
        if st == "OK":
            print(" ".join(map(str, sw)))
