import socket
import threading
import json
import random
import uuid
from engine import GameEngine

HOST = '0.0.0.0'
PORT = 5555

rooms = {}  
lock = threading.Lock()


def send_msg(conn, data: dict):
    try:
        conn.sendall((json.dumps(data, ensure_ascii=False) + "\n").encode('utf-8'))
    except Exception:
        pass


def get_waiting_rooms():
    return [{'id': r['id'], 'name': r['name'], 'n': r['n']}
            for r in rooms.values() if len(r['players']) == 1]


def broadcast_state(room, msg=""):
    eng = room['engine']
    state = {
        'type': 'STATE',
        'n': eng.n,
        'grid': eng.grid,
        'walls': eng.walls,
        'territories': eng.territories,
        'current_player': eng.current_player,
        'placed_this_turn': eng.placed_this_turn,
        'wall_start': eng.wall_start,
        'scores': eng.scores,
        'is_game_over': eng.is_game_over,
        'winner': eng.winner,
        'msg': msg
    }
    for conn, color in list(room['players'].items()):
        payload = dict(state, your_color=color)
        send_msg(conn, payload)


def handle_client(conn):
    buf = ""
    current_room = None
    try:
        while True:
            chunk = conn.recv(4096).decode('utf-8')
            if not chunk:
                break
            buf += chunk
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                if not line.strip():
                    continue
                req = json.loads(line)
                action = req.get('action')

                with lock:
                    if action == 'LIST':
                        send_msg(conn, {'type': 'ROOMS', 'rooms': get_waiting_rooms()})

                    elif action == 'CREATE':
                        rid = str(uuid.uuid4())[:6]
                        n = max(4, min(20, int(req.get('n', 10))))
                        name = req.get('name', f"Игра {rid}")
                        room = {'id': rid, 'name': name, 'n': n, 'engine': GameEngine(n), 'players': {conn: None}}
                        rooms[rid] = room
                        current_room = room
                        send_msg(conn, {'type': 'WAITING', 'room_id': rid})

                    elif action == 'JOIN':
                        rid = req.get('room_id')
                        room = rooms.get(rid)
                        if not room or len(room['players']) != 1:
                            send_msg(conn, {'type': 'ERROR', 'msg': 'Комната недоступна'})
                            continue
                        p1 = next(iter(room['players'].keys()))
                        colors = ['B', 'R']
                        random.shuffle(colors)  # Случайный выбор первого хода
                        room['players'] = {p1: colors[0], conn: colors[1]}
                        current_room = room
                        broadcast_state(room, "Игра началась! Первый ход у Чёрных (B)")

                    elif action == 'CLICK' and current_room and len(current_room['players']) == 2:
                        eng = current_room['engine']
                        color = current_room['players'].get(conn)
                        if eng.current_player != color:
                            send_msg(conn, {'type': 'ERROR', 'msg': 'Сейчас не ваш ход!'})
                            continue
                        ok, msg = eng.handle_node_click(req['x'], req['y'])
                        broadcast_state(current_room, msg)

                    elif action == 'CANCEL_TURN' and current_room:
                        eng = current_room['engine']
                        if eng.current_player == current_room['players'].get(conn):
                            eng.cancel_turn()
                            broadcast_state(current_room, "Действия в ходу отменены")

                    elif action == 'PROPOSE_END' and current_room:
                        for p_conn in current_room['players']:
                            if p_conn != conn:
                                send_msg(p_conn, {'type': 'END_OFFER'})

                    elif action == 'ACCEPT_END' and current_room:
                        current_room['engine'].finish_game()
                        broadcast_state(current_room, "Игра завершена по согласию сторон")

    except Exception:
        pass
    finally:
        with lock:
            if current_room and current_room['id'] in rooms:
                for p_conn in current_room['players']:
                    if p_conn != conn:
                        send_msg(p_conn, {'type': 'OPPONENT_LEFT'})
                del rooms[current_room['id']]
        conn.close()


if __name__ == "__main__":
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen()
    print(f"Сервер запущен на порту {PORT}. Ожидание игроков...")
    while True:
        c, _ = srv.accept()
        threading.Thread(target=handle_client, args=(c,), daemon=True).start()
