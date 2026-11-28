import tkinter as tk
from tkinter import messagebox
from engine import GameEngine


class DotsApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Dots&Areas")
        self.root.geometry("820x620")
        self.root.minsize(560, 440)
        self.engine = None
        self.hover_pos = None
        self.cs = 35.0
        self.ox = self.oy = 30.0
        self.show_menu()

    def clear(self):
        for w in self.root.winfo_children():
            w.destroy()

    def _n(self):
        return getattr(self.engine, 'n', getattr(self.engine, 'N', 10)) if self.engine else 10

    def show_menu(self):
        self.clear()
        box = tk.Frame(self.root)
        box.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(box, text="Точки: Захват территорий", font=("Arial", 18, "bold")).pack(pady=10)
        tk.Label(box, text="Размер поля N (от 4 до 20):", font=("Arial", 12)).pack()
        self.n_var = tk.IntVar(value=10)
        tk.Scale(box, from_=4, to=20, orient="horizontal", variable=self.n_var, length=250).pack(pady=12)
        tk.Button(box, text="Начать игру", font=("Arial", 12, "bold"), bg="#2E7D32", fg="white",
                  width=20, pady=5, command=self.start_game).pack(pady=10)

    def start_game(self):
        self.engine = GameEngine(self.n_var.get())
        self.hover_pos = None
        self.clear()

        side = tk.Frame(self.root, width=265, padx=15, pady=15, bg="#F5F5F5")
        side.pack(side="right", fill="y")
        side.pack_propagate(False)

        self.turn_lbl = tk.Label(side, font=("Arial", 13, "bold"), bg="#F5F5F5")
        self.turn_lbl.pack(pady=8)
        self.score_lbl = tk.Label(side, font=("Arial", 11), bg="#F5F5F5")
        self.score_lbl.pack(pady=(0, 15))

        self.cancel_btn = tk.Button(side, text="Отменить действия в ходу", width=26, pady=5,
                                    bg="#FF9800", fg="white", state="disabled", command=self.cancel_action)
        self.cancel_btn.pack(pady=5)

        self.msg_lbl = tk.Label(side, text="Кликните на свободный узел или свою точку",
                                fg="#555", bg="#F5F5F5", wraplength=230)
        self.msg_lbl.pack(pady=15)

        tk.Button(side, text="Закончить игру досрочно", width=26, pady=5,
                  bg="#D32F2F", fg="white", command=self.end_early).pack(side="bottom", pady=8)

        self.canvas = tk.Canvas(self.root, bg="#FFFFFF", highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", self.on_resize)
        self.canvas.bind("<Button-1>", self.on_left)
        self.canvas.bind("<Button-3>", lambda e: self.cancel_action())
        self.canvas.bind("<Motion>", lambda e: self._hover(self._to_grid(e.x, e.y)))
        self.canvas.bind("<Leave>", lambda e: self._hover(None))
        self.root.update_idletasks()
        self.redraw()

    def on_resize(self, e):
        if self.engine:
            n = self._n()
            b = min(max(100, e.width - 70), max(100, e.height - 70))
            self.cs = b / n
            self.ox, self.oy = (e.width - b) / 2, (e.height - b) / 2
            self.redraw()

    def _to_grid(self, px, py):
        if not self.engine or self.cs <= 0:
            return None
        x, y, n = round((px - self.ox) / self.cs), round((py - self.oy) / self.cs), self._n()
        return (x, y) if 0 <= x <= n and 0 <= y <= n else None

    def _to_px(self, gx, gy):
        return self.ox + gx * self.cs, self.oy + gy * self.cs

    def _hover(self, pos):
        if pos != self.hover_pos:
            self.hover_pos = pos
            self.redraw()

    def cancel_action(self):
        if self.engine and (self.engine.placed_this_turn is not None or self.engine.wall_start is not None):
            self.engine.cancel_turn()
            self.msg_lbl.config(text="Действия в ходу отменены", fg="#555")
            self.redraw()

    def on_left(self, e):
        if not self.engine or self.engine.is_game_over or not (pos := self._to_grid(e.x, e.y)):
            return
        ok, msg = self.engine.handle_node_click(*pos)
        self.msg_lbl.config(text=msg, fg="#2E7D32" if ok else "#D32F2F")
        self.redraw()
        if self.engine.is_game_over:
            self.show_winner()

    def end_early(self):
        if self.engine and messagebox.askyesno("Завершение", "Закончить партию досрочно?"):
            self.engine.finish_game()
            self.redraw()
            self.show_winner()

    def show_winner(self):
        messagebox.showinfo("Итог", f"Победитель: {self.engine.winner}\n"
                            f"Чёрные: {self.engine.scores['B']} | Красные: {self.engine.scores['R']}")
        self.show_menu()

    def redraw(self):
        if not self.engine:
            return
        self.canvas.delete("all")
        n, cs = self._n(), self.cs
        sx, sy = self._to_px(0, 0)
        ex, ey = self._to_px(n, n)

        in_progress = self.engine.placed_this_turn is not None or self.engine.wall_start is not None
        self.cancel_btn.config(state="normal" if in_progress else "disabled")

        for i in range(n + 1):
            _, y_line = self._to_px(0, i)
            x_line, _ = self._to_px(i, 0)
            self.canvas.create_line(sx, y_line, ex, y_line, fill="#BDBDBD")
            self.canvas.create_line(x_line, sy, x_line, ey, fill="#BDBDBD")

        for t in self.engine.territories:
            pts = [c for px, py in t['points'] for c in self._to_px(px, py)]
            self.canvas.create_polygon(pts, fill="", outline="#E53935" if t['owner'] == 'R' else "#111", width=3)

        for w in self.engine.walls:
            self.canvas.create_line(*self._to_px(*w['p1']), *self._to_px(*w['p2']),
                                    fill="#E53935" if w['owner'] == 'R' else "#111", width=2.5)

        if self.engine.wall_start and self.hover_pos:
            self.canvas.create_line(*self._to_px(*self.engine.wall_start), *self._to_px(*self.hover_pos),
                                    fill="#FF9800", width=2, dash=(4, 4))

        r = max(4.0, min(14.0, cs / 5.5))
        if self.hover_pos and not self.engine.is_game_over and not in_progress:
            hx, hy = self.hover_pos
            if self.engine.grid[hy][hx] == '.':
                cx, cy = self._to_px(hx, hy)
                self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                        fill="#EF9A9A" if self.engine.current_player == 'R' else "#9E9E9E", outline="")

        for y in range(n + 1):
            for x in range(n + 1):
                cell = self.engine.grid[y][x]
                if cell != '.':
                    cx, cy = self._to_px(x, y)
                    self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                            fill="#E53935" if cell == 'R' else "#111", outline="")
                if self.engine.wall_start == (x, y):
                    cx, cy = self._to_px(x, y)
                    self.canvas.create_oval(cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3, outline="#FF9800", width=2)

        p = self.engine.current_player
        self.turn_lbl.config(text=f"Ход: {'Чёрные (B)' if p == 'B' else 'Красные (R)'}",
                             fg="#111" if p == 'B' else "#E53935")
        self.score_lbl.config(text=f"Чёрные: {self.engine.scores['B']}  |  Красные: {self.engine.scores['R']}")


if __name__ == "__main__":
    root = tk.Tk()
    root.lift()
    root.attributes('-topmost', True)
    root.after_idle(root.attributes, '-topmost', False)
    DotsApp(root)
    root.mainloop()
