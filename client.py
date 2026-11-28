import socket
import threading
import json
import tkinter as tk
from tkinter import messagebox, simpledialog

PORT = 5555


class NetDotsClient:
    def __init__(self, root):
        self.root = root
        self.root.title("Точки — Сетевая игра (Часть 3)")
        self.root.geometry("840x620")
        self.root.minsize(580, 460)
        self.sock = None
        self.state = None
        self.hover_pos = None
        self.cs = 35.0
        self.ox = self.oy = 30.0
        self.show_connect()

    def clear(self):
        for w in self.root.winfo_children():
            w.destroy()

    def send(self, obj):
        if self.sock:
            try:
                self.sock.sendall((json.dumps(obj, ensure_ascii=False) + "\n").encode('utf-8'))
            except Exception:
                messagebox.showerror("Ошибка", "Потеряно соединение с сервером")

    def show_connect(self):
        self.clear()
        box = tk.Frame(self.root)
        box.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(box, text="Сетевая игра: Подключение", font=("Arial", 16, "bold")).pack(pady=10)
        tk.Label(box, text="IP-адрес сервера (127.0.0.1 для локального теста):").pack()
        self.ip_var = tk.StringVar(value="127.0.0.1")
        tk.Entry(box, textvariable=self.ip_var, width=25, font=("Arial", 12), justify="center").pack(pady=8)
        tk.Button(box, text="Подключиться", bg="#2E7D32", fg="white", font=("Arial", 11, "bold"),
                  width=20, pady=5, command=self.connect_server).pack(pady=10)

    def connect_server(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((self.ip_var.get().strip(), PORT))
            threading.Thread(target=self.recv_loop, daemon=True).start()
            self.show_lobby()
        except Exception as e:
            messagebox.showerror("Ошибка подключения", f"Не удалось подключиться к серверу:\n{e}")

    def recv_loop(self):
        buf = ""
        try:
            while True:
                chunk = self.sock.recv(4096).decode('utf-8')
                if not chunk:
                    break
                buf += chunk
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    if line.strip():
                        msg = json.loads(line)
                        self.root.after(0, lambda m=msg: self.on_server_msg(m))
        except Exception:
            pass

    def on_server_msg(self, msg):
        t = msg.get('type')
        if t == 'ROOMS':
            self.rooms_list.delete(0, tk.END)
            self.cached_rooms = msg['rooms']
            for r in self.cached_rooms:
                self.rooms_list.insert(tk.END, f"Комната «{r['name']}» | Поле {r['n']}x{r['n']} [ID: {r['id']}]")
        elif t == 'WAITING':
            self.clear()
            lbl = tk.Label(self.root, text=f"Ожидание второго игрока...\nКод комнаты: {msg['room_id']}",
                           font=("Arial", 15, "bold"))
            lbl.place(relx=0.5, rely=0.5, anchor="center")
        elif t == 'STATE':
            first_open = self.state is None
            self.state = msg
            if first_open:
                self.build_game_ui()
            self.redraw()
            if msg.get('is_game_over'):
                messagebox.showinfo("Игра окончена", f"Победитель: {msg['winner']}\n"
                                    f"Чёрные: {msg['scores']['B']} | Красные: {msg['scores']['R']}")
                self.state = None
                self.show_lobby()
        elif t == 'END_OFFER':
            if messagebox.askyesno("Предложение", "Соперник предлагает завершить игру досрочно и подсчитать очки. Согласны?"):
                self.send({'action': 'ACCEPT_END'})
        elif t == 'ERROR':
            if hasattr(self, 'msg_lbl') and self.msg_lbl.winfo_exists():
                self.msg_lbl.config(text=msg['msg'], fg="#D32F2F")
            else:
                messagebox.showwarning("Внимание", msg['msg'])
        elif t == 'OPPONENT_LEFT':
            messagebox.showinfo("Отключение", "Соперник покинул игру")
            self.state = None
            self.show_lobby()

    def show_lobby(self):
        self.clear()
        self.cached_rooms = []
        box = tk.Frame(self.root, padx=20, pady=20)
        box.pack(fill="both", expand=True)

        tk.Label(box, text="Лобби — Ожидающие игры", font=("Arial", 16, "bold")).pack(pady=5)
        self.rooms_list = tk.Listbox(box, font=("Arial", 11), height=10)
        self.rooms_list.pack(fill="both", expand=True, pady=10)

        btns = tk.Frame(box)
        btns.pack(pady=5)
        tk.Button(btns, text="Обновить список", width=18, command=lambda: self.send({'action': 'LIST'})).pack(side="left", padx=5)
        tk.Button(btns, text="Подключиться к игре", width=20, bg="#1976D2", fg="white", command=self.join_room).pack(side="left", padx=5)

        create_f = tk.Frame(box, pady=15)
        create_f.pack()
        tk.Label(create_f, text="Размер N (4..20):").pack(side="left")
        self.n_var = tk.IntVar(value=10)
        tk.Spinbox(create_f, from_=4, to=20, textvariable=self.n_var, width=5).pack(side="left", padx=8)
        tk.Button(create_f, text="Создать новую игру", bg="#2E7D32", fg="white", font=("Arial", 10, "bold"),
                  command=self.create_room).pack(side="left", padx=5)

        self.send({'action': 'LIST'})

    def create_room(self):
        name = simpledialog.askstring("Новая игра", "Введите название комнаты:", parent=self.root) or "Игровая комната"
        self.send({'action': 'CREATE', 'n': self.n_var.get(), 'name': name})

    def join_room(self):
        sel = self.rooms_list.curselection()
        if sel:
            self.send({'action': 'JOIN', 'room_id': self.cached_rooms[sel]['id']})

    def build_game_ui(self):
        self.clear()
        side = tk.Frame(self.root, width=265, padx=15, pady=15, bg="#F5F5F5")
        side.pack(side="right", fill="y")
        side.pack_propagate(False)

        self.you_lbl = tk.Label(side, font=("Arial", 12, "bold"), bg="#F5F5F5")
        self.you_lbl.pack(pady=(5, 2))
        self.turn_lbl = tk.Label(side, font=("Arial", 12, "bold"), bg="#F5F5F5")
        self.turn_lbl.pack(pady=5)
        self.score_lbl = tk.Label(side, font=("Arial", 11), bg="#F5F5F5")
        self.score_lbl.pack(pady=(0, 15))

        self.cancel_btn = tk.Button(side, text="Отменить действия в ходу", width=26, pady=5,
                                    bg="#FF9800", fg="white", command=lambda: self.send({'action': 'CANCEL_TURN'}))
        self.cancel_btn.pack(pady=5)
        self.msg_lbl = tk.Label(side, text="", fg="#555", bg="#F5F5F5", wraplength=230)
        self.msg_lbl.pack(pady=15)

        tk.Button(side, text="Предложить завершить игру", width=26, pady=5, bg="#D32F2F", fg="white",
                  command=lambda: self.send({'action': 'PROPOSE_END'})).pack(side="bottom", pady=8)

        self.canvas = tk.Canvas(self.root, bg="#FFFFFF", highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", self.on_resize)
        self.canvas.bind("<Button-1>", self.on_left)
        self.canvas.bind("<Button-3>", lambda e: self.send({'action': 'CANCEL_TURN'}))
        self.canvas.bind("<Motion>", lambda e: self._hover(self._to_grid(e.x, e.y)))
        self.root.update_idletasks()

    def on_resize(self, e):
        if self.state:
            n = self.state['n']
            b = min(max(100, e.width - 70), max(100, e.height - 70))
            self.cs = b / n
            self.ox, self.oy = (e.width - b) / 2, (e.height - b) / 2
            self.redraw()

    def _to_grid(self, px, py):
        if not self.state or self.cs <= 0:
            return None
        x, y, n = round((px - self.ox) / self.cs), round((py - self.oy) / self.cs), self.state['n']
        return (x, y) if 0 <= x <= n and 0 <= y <= n else None

    def _to_px(self, gx, gy):
        return self.ox + gx * self.cs, self.oy + gy * self.cs

    def _hover(self, pos):
        if pos != self.hover_pos:
            self.hover_pos = pos
            self.redraw()

    def on_left(self, e):
        if self.state and not self.state['is_game_over'] and (pos := self._to_grid(e.x, e.y)):
            self.send({'action': 'CLICK', 'x': pos, 'y': pos})

    def redraw(self):
        st = self.state
        if not st or not hasattr(self, 'canvas') or not self.canvas.winfo_exists():
            return
        self.canvas.delete("all")
        n, cs = st['n'], self.cs
        sx, sy = self._to_px(0, 0)
        ex, ey = self._to_px(n, n)

        for i in range(n + 1):
            _, yl = self._to_px(0, i)
            xl, _ = self._to_px(i, 0)
            self.canvas.create_line(sx, yl, ex, yl, fill="#BDBDBD")
            self.canvas.create_line(xl, sy, xl, ey, fill="#BDBDBD")

        for t in st['territories']:
            pts = [c for px, py in t['points'] for c in self._to_px(px, py)]
            self.canvas.create_polygon(pts, fill="", outline="#E53935" if t['owner'] == 'R' else "#111", width=3)

        for w in st['walls']:
            self.canvas.create_line(*self._to_px(*w['p1']), *self._to_px(*w['p2']),
                                    fill="#E53935" if w['owner'] == 'R' else "#111", width=2.5)

        if st['wall_start'] and self.hover_pos and st['current_player'] == st['your_color']:
            self.canvas.create_line(*self._to_px(*st['wall_start']), *self._to_px(*self.hover_pos),
                                    fill="#FF9800", width=2, dash=(4, 4))

        r = max(4.0, min(14.0, cs / 5.5))
        for y in range(n + 1):
            for x in range(n + 1):
                cell = st['grid'][y][x]
                if cell != '.':
                    cx, cy = self._to_px(x, y)
                    self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                            fill="#E53935" if cell == 'R' else "#111", outline="")
                if st['wall_start'] == [x, y]:
                    cx, cy = self._to_px(x, y)
                    self.canvas.create_oval(cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3, outline="#FF9800", width=2)

        yc, cp = st['your_color'], st['current_player']
        self.you_lbl.config(text=f"Вы: {'Чёрные (B)' if yc == 'B' else 'Красные (R)'}", fg="#111" if yc == 'B' else "#E53935")
        self.turn_lbl.config(text="ВАШ ХОД" if yc == cp else "Ход соперника...", fg="#2E7D32" if yc == cp else "#777")
        self.score_lbl.config(text=f"Чёрные: {st['scores']['B']}  |  Красные: {st['scores']['R']}")
        if st.get('msg'):
            self.msg_lbl.config(text=st['msg'], fg="#333")


if __name__ == "__main__":
    root = tk.Tk()
    NetDotsClient(root)
    root.mainloop()
