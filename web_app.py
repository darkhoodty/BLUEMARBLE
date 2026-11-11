"""Local browser UI bridge. Game peers still use network.Session's TCP transport."""
import ipaddress
import json
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from network import LocalSession, Session, local_ipv4_addresses
from rules import BOARD, NEWS_EFFECTS
from news_config import NEWS_WEIGHTS, event_catalog

ASSETS = Path(__file__).with_name('web')
ACTIONS = {'roll', 'buy', 'build', 'travel', 'end', 'use_pass', 'pay_rent',
           'missile', 'stock_buy', 'stock_sell'}


class BrowserGame:
    def __init__(self, solo=False):
        self.lock = threading.RLock()
        self.session = None
        self.mode = None
        self.me = 0
        self.generation = 0
        self.token = secrets.token_urlsafe(32)
        self.ips = local_ipv4_addresses()
        if solo:
            self.start({'mode': 'solo'})

    def close(self):
        with self.lock:
            if self.session:
                self.session.close()
                thread = getattr(self.session, 'thread', None)
                if thread and thread.is_alive():
                    thread.join(6)
            self.session = None
            self.mode = None

    def start(self, data):
        mode = data.get('mode')
        if mode not in ('solo', 'host', 'join'):
            raise ValueError('게임 모드를 선택하세요.')
        port = int(data.get('port', 5000))
        if not 1 <= port <= 65535:
            raise ValueError('포트는 1~65535 사이여야 합니다.')
        address = str(ipaddress.IPv4Address(data.get('address', ''))) if mode == 'join' else ''
        with self.lock:
            self.close()
            self.session = LocalSession() if mode == 'solo' else Session(mode == 'host', address, port)
            self.mode, self.me = mode, 1 if mode == 'join' else 0
            self.generation += 1
            self.session.start()

    def snapshot(self):
        with self.lock:
            state, status, connected = self.session.snapshot() if self.session else (None, '', False)
            return dict(state=state, status=status, connected=connected, mode=self.mode,
                        me=self.me, generation=self.generation, board=BOARD, ips=self.ips,
                        event_catalog=event_catalog(NEWS_EFFECTS),
                        news_types=[dict(name=row[0], description=row[1], target=row[2], amount=row[3],
                                         weight=NEWS_WEIGHTS[(row[2], row[3])])
                                    for row in NEWS_EFFECTS])

    def command(self, path, data):
        with self.lock:
            if path == '/api/start':
                self.start(data)
            elif path == '/api/leave':
                self.close()
            elif path == '/api/action':
                if not self.session:
                    raise ValueError('먼저 게임을 시작하세요.')
                action, target = data.get('action'), data.get('target')
                if action not in ACTIONS:
                    raise ValueError('알 수 없는 행동입니다.')
                if target is not None and type(target) is not int:
                    raise ValueError('목적지는 정수여야 합니다.')
                self.session.action(action, target)
            elif path == '/api/cheat':
                if not isinstance(self.session, LocalSession):
                    raise ValueError('치트는 혼자 테스트 모드에서만 사용할 수 있습니다.')
                game = self.session.game
                state = game.state
                who = int(data.get('player', state['turn']))
                if who not in (0, 1):
                    raise ValueError('플레이어를 선택하세요.')
                kind = data.get('kind')
                if kind == 'move':
                    city = int(data.get('city', 0))
                    if not 0 <= city < len(BOARD):
                        raise ValueError('올바른 칸을 선택하세요.')
                    state['players'][who].update(pos=city, jail=0)
                    state.update(turn=who, phase='manage', pending_rent=None)
                    game.log(f'[치트] P{who+1}: {BOARD[city]["name"]}으로 이동')
                elif kind == 'items':
                    state['players'][who]['passes'] += 1
                    state['players'][who]['missiles'] += 1
                    game.log(f'[치트] P{who+1}: 통행권·미사일 발사권 획득')
                elif kind == 'news':
                    target = data.get('target')
                    if target is not None and target not in {row[2] for row in NEWS_EFFECTS}:
                        raise ValueError('올바른 뉴스를 선택하세요.')
                    game.publish_news(state['turn'], target)
                else:
                    raise ValueError('알 수 없는 치트입니다.')
                self.session.refresh()
            else:
                raise ValueError('알 수 없는 요청입니다.')


def make_server(app, port=0):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send(self, body, content_type='application/json; charset=utf-8', status=200):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == '/api/state':
                self.send(app.snapshot())
                return
            assets = {'/': ('index.html', 'text/html; charset=utf-8'),
                      '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
                      '/style.css': ('style.css', 'text/css; charset=utf-8'),
                      '/events.css': ('events.css', 'text/css; charset=utf-8'),
                      '/fx.js': ('fx.js', 'text/javascript; charset=utf-8'),
                      '/fx.css': ('fx.css', 'text/css; charset=utf-8')}
            if self.path not in assets:
                self.send({'error': 'Not found'}, status=404)
                return
            name, content_type = assets[self.path]
            try:
                body = (ASSETS / name).read_bytes()
            except FileNotFoundError:
                self.send({'error': f'웹 화면 파일이 없습니다: web/{name}. 프로젝트 전체를 복사한 뒤 다시 실행하세요.'}, status=503)
                return
            if name == 'index.html':
                body = body.replace(b'__TOKEN__', app.token.encode())
            self.send(body, content_type)

        def do_POST(self):
            if self.headers.get('X-Game-Token') != app.token:
                self.send({'error': 'Invalid session token'}, status=403)
                return
            try:
                length = int(self.headers.get('Content-Length', 0))
                if not 0 < length <= 4096:
                    raise ValueError('요청 크기가 올바르지 않습니다.')
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError('잘못된 요청입니다.')
                app.command(self.path, data)
                self.send({'ok': True})
            except (ValueError, TypeError) as exc:
                self.send({'error': str(exc)}, status=400)

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


def run(solo=False, open_browser=True, port=0):
    missing = [name for name in ('index.html', 'style.css', 'events.css', 'app.js', 'fx.js', 'fx.css') if not (ASSETS / name).is_file()]
    if missing:
        raise SystemExit('웹 화면 파일이 없습니다: ' + ', '.join('web/' + name for name in missing))
    app = BrowserGame(solo)
    server = make_server(app, port)
    url = f'http://127.0.0.1:{server.server_port}/'
    print(f'Blue Marble: {url}\n종료하려면 터미널에서 Ctrl+C를 누르세요.', flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever(poll_interval=.2)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.close()
