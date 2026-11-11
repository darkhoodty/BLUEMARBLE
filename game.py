"""Tkinter board UI; all socket operations run on a worker thread."""
import tkinter as tk
from tkinter import ttk
import ipaddress
import math
import random
from network import LocalSession, Session, DEFAULT_PORT, local_ipv4_addresses
from rules import BOARD, STOCK_COUNT, NEWS_EFFECTS

CITY_FLAGS = {
    '타이베이': '대만', '베이징': '중국', '마닐라': '필리핀', '싱가포르': '싱가포르',
    '카이로': '이집트', '이스탄불': '터키', '아테네': '그리스', '코펜하겐': '덴마크',
    '스톡홀름': '스웨덴', '베른': '스위스', '베를린': '독일', '오타와': '캐나다',
    '부에노스아이레스': '아르헨티나', '상파울루': '브라질', '시드니': '호주',
    '하와이': '미국', '리스본': '포르투갈', '마드리드': '스페인', '도쿄': '일본',
    '파리': '프랑스', '로마': '이탈리아', '런던': '영국', '서울': '대한민국',
}

class GameApp:
    def __init__(self, root, solo=False):
        self.root, self.session = root, None
        root.title('LAN 세계여행 보드게임 · 2인')
        root.protocol('WM_DELETE_WINDOW', self.quit)
        if solo:
            self.start(False, '', 0, solo=True)
        else:
            self.menu()
        root.after(100, self.tick)
    def clear(self):
        for child in self.root.winfo_children():
            child.destroy()
    def menu(self):
        if self.session:
            self.session.close()
            self.session = None
        self.clear()
        f = ttk.Frame(self.root, padding=35)
        f.pack()
        ttk.Label(f, text='세계여행 보드게임', font=('맑은 고딕', 22, 'bold')).pack(pady=15)
        ttk.Label(f, text='같은 Wi-Fi / LAN에서 두 노트북으로 플레이').pack()
        ttk.Label(f, text='호스트 IP (참가할 때 입력)').pack(pady=(20, 0))
        address = ttk.Entry(f, width=32)
        address.pack(pady=5)
        ttk.Label(f, text='포트 (두 노트북에서 동일하게 설정)').pack()
        port = ttk.Entry(f)
        port.insert(0, str(DEFAULT_PORT))
        port.pack(pady=5)
        error = ttk.Label(f, foreground='red')
        error.pack()
        def start(host):
            try:
                number = int(port.get())
                if not 1 <= number <= 65535:
                    raise ValueError()
                ip = '' if host else str(ipaddress.IPv4Address(address.get().strip()))
            except ValueError:
                error.config(text='올바른 IPv4 주소와 포트(1~65535)를 입력하세요.')
                return
            self.start(host, ip, number)
        ttk.Button(f, text='방 만들기 (플레이어 1)', command=lambda: start(True)).pack(fill='x', pady=7)
        ttk.Button(f, text='참가하기 (플레이어 2)', command=lambda: start(False)).pack(fill='x', pady=7)
        ttk.Button(f, text='혼자 테스트 (P1/P2 수동 조작)', command=lambda: self.start(False, '', 0, solo=True)).pack(fill='x', pady=7)
    def start(self, host, address, port, solo=False):
        self.clear()
        self.solo = solo
        self.me = 0 if host or solo else 1
        self.session = LocalSession() if solo else Session(host, address, port)
        self.status = ttk.Label(self.root, padding=5)
        self.status.pack()
        ips = '혼자 테스트 모드' if solo else (', '.join(local_ipv4_addresses()) if host else address)
        player_text = 'P1/P2 수동 테스트' if solo else f'내 플레이어: P{self.me+1}'
        ttk.Label(self.root, text=f'{player_text} | 호스트 IP: {ips} | 포트: {port}').pack()
        body = ttk.Frame(self.root)
        body.pack()
        self.canvas = tk.Canvas(body, width=720, height=720, bg='#eef2e9', highlightthickness=0)
        self.canvas.pack(side='left')
        self.canvas.bind('<Button-1>', self.select)
        panel = ttk.Frame(body, padding=15, width=290)
        panel.pack(side='left', fill='y')
        self.info = ttk.Label(panel, font=('맑은 고딕', 11), justify='left')
        self.info.pack(anchor='w', pady=12)
        self.detail = ttk.Label(panel, wraplength=260)
        self.detail.pack(pady=10)
        ttk.Label(panel, text='건물 색상: 별장 빨강 · 빌딩 노랑 · 호텔 파랑').pack(pady=4)
        self.buttons = {}
        for action, label in [('roll', '주사위 굴리기'), ('buy', '현재 땅 구매'), ('build', '현재 땅 건설 / 증축'), ('travel', '선택한 칸으로 세계여행'), ('end', '턴 종료')]:
            self.buttons[action] = ttk.Button(panel, text=label, command=lambda a=action: self.perform_action(a))
            self.buttons[action].pack(fill='x', pady=4)
        self.rent_buttons = {
            'use_pass': ttk.Button(panel, text='통행권 사용 (1회용)', command=lambda: self.perform_action('use_pass')),
            'pay_rent': ttk.Button(panel, text='통행료 지불', command=lambda: self.perform_action('pay_rent')),
        }
        for button in self.rent_buttons.values():
            button.pack(fill='x', pady=2)
        self.missile_button = ttk.Button(panel, text='미사일 발사 (선택한 국가)', command=lambda: self.perform_action('missile', self.selected))
        self.missile_button.pack(fill='x', pady=4)
        if solo:
            ttk.Button(panel, text='테스트 치트 메뉴', command=self.show_cheats).pack(fill='x', pady=5)
        ttk.Button(panel, text='로그 보기', command=self.show_logs).pack(fill='x', pady=(8, 3))
        ttk.Button(panel, text='주식 그래프 보기', command=self.show_stocks).pack(fill='x', pady=3)
        self.stock_labels = []
        self.stock_buttons = []
        self.stock_flag_canvases = []
        for stock_index in range(STOCK_COUNT):
            row = ttk.Frame(panel)
            row.pack(fill='x', pady=1)
            flag_canvas = tk.Canvas(row, width=34, height=22, highlightthickness=0)
            flag_canvas.pack(side='left', padx=(0, 2))
            label = ttk.Label(row, text='', width=18)
            label.pack(side='left')
            buy = ttk.Button(row, text='매수', width=5, command=lambda i=stock_index: self.perform_action('stock_buy', i))
            buy.pack(side='left', padx=1)
            sell = ttk.Button(row, text='매도', width=5, command=lambda i=stock_index: self.perform_action('stock_sell', i))
            sell.pack(side='left', padx=1)
            self.stock_labels.append(label)
            self.stock_buttons.append((buy, sell))
            self.stock_flag_canvases.append(flag_canvas)
        ttk.Button(panel, text='나가기 / 메인 메뉴', command=self.menu).pack(fill='x')
        self.selected = 0
        self.last = None
        self.dice_animating = False
        self.dice_preview = None
        self.display_positions = None
        self.movement_path = None
        self.movement_player = None
        self.movement_target = None
        self.shake_city = None
        self.shake_frames = 0
        self.explosion_cities = set()
        self.explosion_frames = 0
        self.last_news_turn = None
        self.visual_seen = 0
        self.visual_queue = []
        self.active_visual = None
        self.visual_frame = 0
        self.landing_impact = 0
        self.session.start()
    def rect(self, i):
        if i <= 8:
            x, y = 8-i, 8
        elif i <= 16:
            x, y = 0, 16-i
        elif i <= 24:
            x, y = i-16, 0
        else:
            x, y = 8, i-24
        return x*80, y*80

    def draw_flag(self, canvas, x, y, width, height, country):
        """Draw a compact, recognizable vector flag without external image files."""
        canvas.create_rectangle(x, y, x+width, y+height, fill='white', outline='#333333')
        def rect(x1, y1, x2, y2, fill):
            canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=fill)
        def line(x1, y1, x2, y2, fill, width=3):
            canvas.create_line(x1, y1, x2, y2, fill=fill, width=width)
        blue, red, yellow, green = '#176bc0', '#e53935', '#ffd21f', '#168447'
        if country == '대한민국':
            canvas.create_oval(x+width*.35, y+height*.2, x+width*.65, y+height*.8, fill=red, outline=red)
            canvas.create_arc(x+width*.35, y+height*.2, x+width*.65, y+height*.8, start=90, extent=180, fill=blue, outline=blue)
            line(x+5, y+5, x+15, y+12, '#222222', 2); line(x+5, y+10, x+15, y+17, '#222222', 2)
            line(x+width-15, y+height-12, x+width-5, y+height-5, '#222222', 2)
        elif country in ('일본', '터키'):
            rect(x, y, x+width, y+height, red if country == '터키' else 'white')
            canvas.create_oval(x+width*.38, y+height*.25, x+width*.62, y+height*.75, fill=red if country == '일본' else 'white', outline='')
        elif country == '대만':
            rect(x, y, x+width, y+height, red); rect(x, y, x+width*.45, y+height*.55, '#183f9e')
            canvas.create_oval(x+width*.16, y+height*.12, x+width*.29, y+height*.4, fill='white', outline='white')
        elif country == '중국':
            rect(x, y, x+width, y+height, red); canvas.create_oval(x+5, y+4, x+13, y+12, fill=yellow, outline=yellow)
        elif country == '필리핀':
            rect(x, y, x+width, y+height/2, blue); rect(x, y+height/2, x+width, y+height, red)
            canvas.create_polygon(x, y, x+width*.42, y+height/2, x, y+height, fill='white', outline='white')
        elif country in ('독일', '스페인', '이집트'):
            colors = [('#222222', red, yellow), (red, yellow, red), (red, 'white', '#222222')][('독일','스페인','이집트').index(country)]
            for index, color in enumerate(colors): rect(x, y+index*height/3, x+width, y+(index+1)*height/3, color)
        elif country in ('프랑스', '이탈리아', '캐나다', '포르투갈'):
            if country == '캐나다': parts = (red, 'white', red)
            elif country == '포르투갈': parts = (green, red, red)
            elif country == '프랑스': parts = (blue, 'white', red)
            else: parts = (green, 'white', red)
            for index, color in enumerate(parts): rect(x+index*width/3, y, x+(index+1)*width/3, y+height, color)
        elif country in ('덴마크', '스웨덴', '스위스'):
            base = red if country in ('덴마크','스위스') else blue
            cross = 'white' if country != '스웨덴' else yellow
            rect(x, y, x+width, y+height, base)
            line(x+width*.35, y, x+width*.35, y+height, cross, 4); line(x, y+height*.5, x+width, y+height*.5, cross, 4)
        elif country in ('아르헨티나', '그리스'):
            for index in range(3): rect(x, y+index*height/3, x+width, y+(index+1)*height/3, blue if index != 1 else 'white')
            if country == '그리스':
                line(x, y+height*.25, x+width, y+height*.25, 'white', 2); line(x, y+height*.75, x+width, y+height*.75, 'white', 2)
        elif country == '브라질':
            rect(x, y, x+width, y+height, green); canvas.create_polygon(x+width/2, y+3, x+width-4, y+height/2, x+width/2, y+height-3, x+4, y+height/2, fill=yellow, outline=yellow)
        elif country == '싱가포르':
            rect(x, y, x+width, y+height/2, red); rect(x, y+height/2, x+width, y+height, 'white')
            canvas.create_oval(x+5, y+4, x+13, y+12, fill='white', outline='white')
            canvas.create_oval(x+8, y+4, x+15, y+12, fill=red, outline=red)
        elif country == '영국':
            rect(x, y, x+width, y+height, '#183f9e')
            line(x, y, x+width, y+height, 'white', 4); line(x+width, y, x, y+height, 'white', 4)
            line(x+width/2, y, x+width/2, y+height, 'white', 4); line(x, y+height/2, x+width, y+height/2, 'white', 4)
            line(x+width/2, y, x+width/2, y+height, red, 2); line(x, y+height/2, x+width, y+height/2, red, 2)
        elif country == '미국':
            for index in range(7):
                rect(x, y+index*height/7, x+width, y+(index+1)*height/7, red if index % 2 == 0 else 'white')
            rect(x, y, x+width*.45, y+height*.55, '#183f9e')
        elif country == '호주':
            rect(x, y, x+width, y+height, '#064b9b'); rect(x, y, x+width*.45, y+height*.55, '#183f9e')
            line(x, y, x+width*.45, y+height*.55, 'white', 2); line(x+width*.45, y, x, y+height*.55, 'white', 2)
            canvas.create_oval(x+width*.65, y+height*.25, x+width*.75, y+height*.4, fill='white', outline='white')
            canvas.create_oval(x+width*.78, y+height*.55, x+width*.86, y+height*.68, fill='white', outline='white')
        else:
            rect(x, y, x+width, y+height, '#dddddd')
        canvas.create_rectangle(x, y, x+width, y+height, outline='#333333')

    def draw_die(self, canvas, center_x, center_y, value, size=54):
        left, top = center_x-size/2, center_y-size/2
        canvas.create_rectangle(left, top, left+size, top+size, fill='white', outline='#333333', width=2)
        positions = {
            1: [(0.5, 0.5)],
            2: [(0.28, 0.28), (0.72, 0.72)],
            3: [(0.28, 0.28), (0.5, 0.5), (0.72, 0.72)],
            4: [(0.28, 0.28), (0.72, 0.28), (0.28, 0.72), (0.72, 0.72)],
            5: [(0.28, 0.28), (0.72, 0.28), (0.5, 0.5), (0.28, 0.72), (0.72, 0.72)],
            6: [(0.28, 0.24), (0.72, 0.24), (0.28, 0.5), (0.72, 0.5), (0.28, 0.76), (0.72, 0.76)],
        }
        pip = max(4, size/10)
        for px, py in positions.get(value, []):
            x, y = left + size*px, top + size*py
            canvas.create_oval(x-pip, y-pip, x+pip, y+pip, fill='#1b4f9c', outline='#1b4f9c')

    def perform_action(self, action, target=None):
        if action == 'roll':
            self.animate_roll()
        else:
            self.session.action(action, self.selected if target is None else target)

    def show_cheats(self):
        """Open developer controls only for the in-process solo test mode."""
        if not self.solo or not self.session:
            return
        window = tk.Toplevel(self.root)
        window.title('테스트 치트 메뉴')
        window.geometry('360x460')
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill='both', expand=True)
        state, _, _ = self.session.snapshot()
        ttk.Label(frame, text='현재 조작 플레이어').pack(anchor='w')
        player_var = tk.IntVar(value=state['turn'])
        ttk.Combobox(frame, textvariable=player_var, values=(0, 1), state='readonly', width=8).pack(anchor='w', pady=3)
        ttk.Label(frame, text='이동할 칸 번호 (0~31)').pack(anchor='w', pady=(8, 0))
        position_var = tk.IntVar(value=state['players'][state['turn']]['pos'])
        ttk.Spinbox(frame, from_=0, to=31, textvariable=position_var, width=8).pack(anchor='w', pady=3)

        def move_player():
            who = player_var.get()
            position = max(0, min(31, position_var.get()))
            game = self.session.game
            game.state['players'][who]['pos'] = position
            game.state['turn'] = who
            game.state['phase'] = 'manage'
            game.log(f'[치트] P{who+1}를 {BOARD[position]["name"]}으로 이동')
            self.session.refresh()

        ttk.Button(frame, text='선택 위치로 이동', command=move_player).pack(fill='x', pady=4)
        ttk.Separator(frame).pack(fill='x', pady=8)
        ttk.Label(frame, text='즉시 발생시킬 뉴스').pack(anchor='w')
        news_values = [('random', '랜덤 뉴스')] + [(item[2], item[1]) for item in NEWS_EFFECTS]
        news_var = tk.StringVar(value='random')
        news_box = ttk.Combobox(frame, textvariable=news_var, values=[label for _, label in news_values], state='readonly')
        news_box.current(0)
        news_box.pack(fill='x', pady=3)

        def publish_cheat_news():
            selected_label = news_box.get()
            target = next((value for value, label in news_values if label == selected_label), None)
            game = self.session.game
            game.publish_news(game.state['turn'], None if target == 'random' else target)
            self.session.refresh()

        ttk.Button(frame, text='뉴스 즉시 방영', command=publish_cheat_news).pack(fill='x', pady=4)

        def grant_items():
            who = player_var.get()
            player = self.session.game.state['players'][who]
            player['passes'] += 1
            player['missiles'] += 1
            self.session.game.log(f'[치트] P{who+1} 통행권·미사일 발사권 획득')
            self.session.refresh()

        ttk.Button(frame, text='통행권 + 미사일 발사권 지급', command=grant_items).pack(fill='x', pady=4)

        def auto_turn():
            if not self.solo:
                return
            game = self.session.game
            game.state['turn'] = player_var.get()
            game.state['phase'] = 'roll'
            self.perform_action('roll')
            window.after(1700, finish_auto_turn)

        def finish_auto_turn():
            if self.session.game.state['phase'] in ('manage', 'travel'):
                self.perform_action('end')

        ttk.Button(frame, text='자동으로 주사위 굴리고 턴 넘기기', command=auto_turn).pack(fill='x', pady=4)
        ttk.Label(frame, text='뉴스 종류는 국가/효과가 랜덤으로 적용됩니다.', foreground='#666').pack(pady=10)

    def show_logs(self):
        if not self.session:
            return
        state, _, _ = self.session.snapshot()
        window = tk.Toplevel(self.root)
        window.title('게임 로그')
        window.geometry('430x360')
        text = tk.Text(window, wrap='word', font=('맑은 고딕', 10))
        text.pack(fill='both', expand=True, padx=8, pady=8)
        text.insert('end', '\n'.join(state['logs']))
        text.config(state='disabled')

    def show_stocks(self):
        if not self.session:
            return
        state, _, _ = self.session.snapshot()
        window = tk.Toplevel(self.root)
        window.title('주식 시장')
        window.geometry('600x390')
        canvas = tk.Canvas(window, width=560, height=270, bg='white')
        canvas.pack(padx=10, pady=8)
        colors = ['#d32f2f', '#1976d2', '#f57c00', '#388e3c']
        for index, stock in enumerate(state['stocks']):
            history = stock['history']
            maximum = max(history); minimum = min(history)
            points = []
            for step, value in enumerate(history):
                px = 40 + step * 500 / max(1, len(history)-1)
                py = 230 - (value-minimum) * 180 / max(1, maximum-minimum)
                points.extend((px, py))
            if len(points) >= 4:
                canvas.create_line(*points, fill=colors[index], width=3, smooth=True)
            canvas.create_text(45 + index*125, 250, text=f'{stock["symbol"]}: {stock["price"]}만원', fill=colors[index], anchor='w')

    def animate_roll(self, frame=0):
        if self.dice_animating and frame == 0:
            return
        if frame == 0:
            self.dice_animating = True
        if frame < 8:
            self.dice_preview = (random.randint(1, 6), random.randint(1, 6))
            self.last = None
            self.root.after(75, lambda: self.animate_roll(frame+1))
            return
        self.dice_preview = None
        self.session.action('roll', self.selected)
        self.dice_animating = False
        self.last = None

    def start_movement(self, state):
        if self.movement_path is not None:
            return
        actual = [player['pos'] for player in state['players']]
        if self.display_positions is None:
            self.display_positions = actual
            return
        for who, (old, new) in enumerate(zip(self.display_positions, actual)):
            if old == new:
                continue
            distance = (new - old) % 32
            path = [(old + step) % 32 for step in range(1, distance + 1)]
            self.movement_player = who
            self.movement_target = actual
            self.movement_path = path if distance <= 12 else [new]
            self.root.after(90, self.animate_movement)
            break

    def animate_movement(self):
        if not self.movement_path:
            return
        self.display_positions[self.movement_player] = self.movement_path.pop(0)
        self.last = None
        if self.movement_path:
            self.root.after(120, self.animate_movement)
        else:
            self.display_positions = list(self.movement_target)
            self.movement_player = None
            self.movement_target = None
            self.movement_path = None
            self.landing_impact = 4
            self.last = None

    def start_shake(self, city):
        self.shake_city = city
        self.shake_frames = 10
        self.last = None
        self.root.after(55, self.animate_shake)

    def animate_shake(self):
        if self.shake_frames <= 0:
            self.shake_city = None
            self.last = None
            return
        self.shake_frames -= 1
        self.last = None
        self.root.after(55, self.animate_shake)

    def start_explosion(self, cities):
        if not cities:
            return
        self.explosion_cities = set(cities)
        self.explosion_frames = 14
        self.last = None
        self.root.after(65, self.animate_explosion)

    def animate_explosion(self):
        if self.explosion_frames <= 0:
            self.explosion_cities = set()
            self.last = None
            return
        self.explosion_frames -= 1
        self.last = None
        self.root.after(65, self.animate_explosion)

    def tile_offset(self, city):
        if self.shake_city == city:
            return random.choice((-4, 0, 4)), random.choice((-3, 0, 3))
        return 0, 0
    def select(self, event):
        for i in range(32):
            x, y = self.rect(i)
            if x <= event.x < x+80 and y <= event.y < y+80:
                self.selected, self.last = i, None
                break
    def tick(self):
        if self.session:
            s, status, connected = self.session.snapshot()
            self.start_movement(s)
            for event in s.get('visual_events', []):
                if event['id'] > self.visual_seen:
                    self.visual_queue.append(event)
                    self.visual_seen = event['id']
            if self.active_visual is None and self.visual_queue:
                self.active_visual = self.visual_queue.pop(0)
                self.visual_frame = 0
            elif self.active_visual is not None:
                self.visual_frame += 1
                if self.visual_frame >= self.visual_duration(self.active_visual):
                    self.active_visual = None
                    self.visual_frame = 0
            if self.landing_impact:
                self.landing_impact -= 1
            self.status.config(text=status)
            key = (s, connected, self.selected, tuple(self.display_positions or []),
                   self.shake_frames, self.explosion_frames, self.visual_frame, self.landing_impact,
                   self.active_visual['id'] if self.active_visual else None)
            if self.last != key:
                self.last = key
                self.draw(s, connected)
        self.root.after(100, self.tick)

    def visual_duration(self, event):
        if event['kind'] == 'disaster':
            return 27 + 13 * len(event.get('steps', []))
        return 18

    def draw_visual(self, canvas, state):
        event = self.active_visual
        if not event:
            return
        frame = self.visual_frame
        kind = event['kind']
        effect = event.get('effect', '')
        palette = {
            'earthquake': ('#a76332', '#fff1d6'),
            'war': ('#9b1c1c', '#ffe0d9'),
            'missile': ('#9b1c1c', '#ffe0d9'),
            'asteroid': ('#983b17', '#ffe3ad'),
            'tsunami': ('#17689a', '#d7f4ff'),
            'flood': ('#187bb4', '#dcf6ff'),
            'land_rise': ('#c08716', '#fff4cf'),
            'price_crash': ('#705287', '#f1e6ff'),
            'build': ('#1b8164', '#defbed'),
            'buy': ('#1b8164', '#defbed'),
        }
        accent, paper = palette.get(effect, ('#295b88', '#eaf4ff'))
        city = event.get('city')
        # A stippled veil leaves the board visible while drawing the eye to the event.
        canvas.create_rectangle(79, 155, 640, 640, fill='#172a31', stipple='gray50', outline='')
        if city is not None:
            tx, ty = self.rect(city)
            progress = min(1.0, frame / 8)
            progress = progress * progress * (3 - 2 * progress)
            cx = tx + 40 + (360 - (tx + 40)) * progress
            cy = ty + 40 + (345 - (ty + 40)) * progress
            size = 80 + 220 * progress
            if kind == 'disaster' and frame >= 8 and effect in ('earthquake', 'war', 'missile', 'asteroid'):
                if frame % 4 < 2:
                    cx += 5 if frame % 2 else -5
                    cy += 3 if frame % 3 else -3
            left, top = cx-size/2, cy-size/2
            canvas.create_rectangle(left-7, top-7, left+size+7, top+size+7,
                                    fill=accent, outline='#ffffff', width=3)
            canvas.create_rectangle(left, top, left+size, top+size, fill=paper, outline='#ffffff', width=3)
            flag = CITY_FLAGS.get(BOARD[city]['name'])
            if flag and progress > .35:
                self.draw_flag(canvas, left+size-73, top+18, 54, 36, flag)
            canvas.create_text(cx, top+70*progress, text=BOARD[city]['name'],
                               font=('맑은 고딕', max(10, int(10+17*progress)), 'bold'), fill=accent)
            if progress > .55:
                if kind == 'property':
                    shown_level = event.get('level', state['levels'][city])
                else:
                    steps = event.get('steps', [])
                    destroyed = sum(step['destroyed'] for step in steps)
                    shown_level = state['levels'][city] + destroyed
                    if event.get('before') is not None:
                        shown_level = event['before']
                    if frame >= 20:
                        completed = min(len(steps), max(0, (frame-20)//13))
                        shown_level -= sum(step['destroyed'] for step in steps[:completed])
                    if effect in ('asteroid', 'tsunami') and frame >= 18:
                        shown_level = 0
                for level in range(max(0, min(3, shown_level))):
                    bx = cx - 88 + level*88
                    color = ('#e53935', '#ffd21f', '#168de2')[level]
                    canvas.create_rectangle(bx-25, top+size-93, bx+25, top+size-32,
                                            fill=color, outline='#24313b', width=3)
                    canvas.create_polygon(bx-29, top+size-93, bx, top+size-112,
                                          bx+29, top+size-93, fill=color, outline='#24313b')
            if kind == 'disaster' and frame >= 9:
                phase = frame - 9
                if effect in ('flood', 'tsunami'):
                    water = min(175, phase * 9)
                    canvas.create_rectangle(left+4, top+size-water, left+size-4, top+size-4,
                                            fill='#2594da', stipple='gray50', outline='')
                    for n in range(3):
                        wx = left+35+n*85
                        wy = top+size-water+10+8*math.sin(frame*.8+n)
                        canvas.create_arc(wx-24, wy-8, wx+24, wy+8, start=0, extent=180,
                                          outline='white', width=3)
                elif effect == 'earthquake':
                    for n in range(4):
                        fx = left+35+n*66
                        canvas.create_line(fx, top+size-5, fx+13, top+size-30,
                                           fx+4, top+size-48, fill=accent, width=3)
                elif effect in ('war', 'missile', 'asteroid'):
                    for n in range(12):
                        angle = n*math.pi/6
                        radius = min(125, phase*9)
                        px, py = cx+math.cos(angle)*radius, cy+math.sin(angle)*radius
                        canvas.create_line(cx, cy, px, py,
                                           fill='#ffca28' if n%2 else '#ff5722', width=4)
                    canvas.create_oval(cx-18, cy-18, cx+18, cy+18,
                                       fill='#fff4a3', outline='#ff5722', width=3)
                else:
                    for n in range(9):
                        angle = n*math.pi*2/9+frame*.1
                        px, py = cx+math.cos(angle)*110, cy+math.sin(angle)*110
                        canvas.create_text(px, py, text='✦', fill=accent,
                                           font=('맑은 고딕', 21, 'bold'))
            if kind == 'property' and frame >= 8:
                burst = min(115, (frame-8)*14)
                for n in range(12):
                    angle = n*math.pi/6
                    px, py = cx+math.cos(angle)*burst, cy+math.sin(angle)*burst
                    canvas.create_text(px, py, text='✦' if n%2 else '◆',
                                       fill='#f5c542' if n%2 else accent,
                                       font=('맑은 고딕', 15, 'bold'))
        else:
            canvas.create_rectangle(148, 250, 572, 450, fill=paper, outline=accent, width=5)
            if kind == 'dice':
                dice = event.get('dice', [])
                if len(dice) == 2:
                    for n, value in enumerate(dice):
                        self.draw_die(canvas, 320+n*80, 365, value, 64)
        canvas.create_text(360, 188, text=event.get('title', ''),
                           font=('맑은 고딕', 30 if kind == 'disaster' else 25, 'bold'),
                           fill=accent)
        steps = event.get('steps', [])
        if kind == 'disaster' and steps and frame >= 20:
            index = min(len(steps)-1, (frame-20)//13)
            step = steps[index]
            step_frame = (frame-20)%13
            chance = f'{step["chance"]}%'
            label = ('호텔', '빌딩', '별장')[3-step['level']]
            canvas.create_text(360, 527, text=f'{label} 파괴 확률',
                               font=('맑은 고딕', 17, 'bold'), fill='white')
            if step_frame < 5:
                canvas.create_text(360, 575, text=chance, font=('맑은 고딕', 44, 'bold'), fill='#fff4a3')
            elif step['destroyed']:
                for n, char in enumerate(chance):
                    dx = (n-1)*20 + (step_frame-5)*(n-1)*12
                    dy = (step_frame-5)*(8+n*3)
                    canvas.create_text(360+dx, 575+dy, text=char,
                                       font=('맑은 고딕', 36, 'bold'), fill='#ff7556')
                for n in range(12):
                    angle = n*math.pi/6
                    radius = (step_frame-4)*11
                    px = 360+math.cos(angle)*radius
                    py = 575+math.sin(angle)*radius
                    canvas.create_polygon(px, py-5, px+5, py+4, px-5, py+4,
                                          fill='#ffb459' if n%2 else '#ff6b54', outline='')
                canvas.create_text(360, 625, text='파괴!', font=('맑은 고딕', 19, 'bold'), fill='#ffb49d')
            else:
                for n in range(8):
                    angle = n*math.pi/4+step_frame*.2
                    canvas.create_text(360+math.cos(angle)*72, 575+math.sin(angle)*35,
                                       text='✦', fill='#fff5a8', font=('맑은 고딕', 20))
                canvas.create_text(360, 575, text=chance+' 방어!',
                                   font=('맑은 고딕', 29, 'bold'), fill='#fff9d2')
        elif kind == 'disaster' and not steps and frame > 16:
            canvas.create_text(360, 560, text='건물 피해 없음' if effect in ('earthquake', 'war', 'missile') else event['title'],
                               font=('맑은 고딕', 20, 'bold'), fill='white')
        if event.get('global_war') and frame >= 9:
            for index, tile in enumerate(BOARD):
                if tile['kind'] != 'city':
                    continue
                bx, by = self.rect(index)
                radius = 5 + (frame % 6)*2
                canvas.create_oval(bx+40-radius, by+40-radius, bx+40+radius, by+40+radius,
                                   fill='#ff9f1c', outline='#ff5722', width=2)
        if kind == 'disaster' and effect in ('earthquake', 'war', 'missile', 'asteroid', 'tsunami') and frame >= 9:
            offset = 3 if frame % 2 else -3
            canvas.move('all', offset, 0)
        elif kind in ('property', 'dice', 'headline') and 8 <= frame <= 13:
            canvas.move('all', 2 if frame % 2 else -2, 0)
    def draw(self, s, connected):
        c = self.canvas
        c.delete('all')
        colors = ['#c5e5ff', '#ffd6ad']
        for i, tile in enumerate(BOARD):
            x, y = self.rect(i)
            offset_x, offset_y = self.tile_offset(i)
            x += offset_x; y += offset_y
            owner, level = s['owners'][i], s['levels'][i]
            c.create_rectangle(x+1,y+1,x+79,y+79,fill=colors[owner] if owner >= 0 else '#fffdf5', outline='#178365' if i == self.selected else '#c1c6c0', width=3 if i == self.selected else 1)
            label = tile['name']
            if tile['kind'] == 'city':
                label += f'\n{tile["price"]}만원'
                if owner >= 0:
                    label += f'\nP{owner+1} ' + ['대지','별장','빌딩','호텔'][level]
                flag = CITY_FLAGS.get(tile['name'])
                if flag:
                    self.draw_flag(c, x+48, y+5, 27, 17, flag)
            c.create_text(x+40,y+30,text=label,font=('맑은 고딕',9),width=76)
            if tile['kind'] == 'city' and level:
                building_colors = ['#e53935', '#ffd21f', '#168de2']
                for building_index in range(level):
                    bx = x + 6 + building_index * 23
                    by = y + 54
                    color = building_colors[building_index]
                    c.create_rectangle(bx, by, bx+18, by+19, fill=color, outline='#333333', width=1)
                    c.create_polygon(bx+2, by, bx+9, by-5, bx+16, by,
                                     fill=color, outline='#333333')
            flooded = any(event['type'] == 'flood' and event['city'] == i for event in s.get('active_events', []))
            if flooded:
                c.create_rectangle(x+2, y+45, x+78, y+78, fill='#4aa9e8', stipple='gray50', outline='#1b75bb')
                c.create_arc(x+8, y+50, x+32, y+62, start=180, extent=180, outline='white', width=2)
                c.create_arc(x+38, y+58, x+68, y+70, start=180, extent=180, outline='white', width=2)
            if i in self.explosion_cities and self.explosion_frames:
                cx, cy = x+40, y+37
                radius = 13 + (self.explosion_frames % 4) * 3
                c.create_oval(cx-radius, cy-radius, cx+radius, cy+radius, fill='#ff8c00', outline='#d32f2f', width=2)
                c.create_polygon(cx, cy-radius-8, cx+6, cy-5, cx+radius+8, cy,
                                 cx+5, cy+6, cx, cy+radius+8, cx-6, cy+6,
                                 cx-radius-8, cy, cx-5, cy-5, fill='#ffd21f', outline='#d32f2f')
        for who, p in enumerate(s['players']):
            position = self.display_positions[who] if self.display_positions else p['pos']
            x,y = self.rect(position)
            x += 20 + who*35
            if self.movement_player == who:
                c.create_oval(x-16, y+52, x+16, y+84, outline='#ffe174', width=3)
            c.create_oval(x-10,y+58,x+10,y+78,fill=['#176bc0','#d56816'][who],outline='white',width=2)
            c.create_text(x,y+68,text=str(who+1),fill='white')
        c.create_text(360,280,text='세계여행',font=('맑은 고딕',32,'bold'),fill='#215a4a')
        c.create_text(360,340,text='땅을 구매하고 건물을 세워\n상대에게 통행료를 받으세요.',font=('맑은 고딕',16),justify='center')
        dice = self.dice_preview or tuple(s['dice'])
        if len(dice) == 2:
            self.draw_die(c, 330, 415, dice[0])
            self.draw_die(c, 390, 415, dice[1])
            c.create_text(360,455,text=f'주사위: {dice[0]} + {dice[1]}',font=('맑은 고딕',14))
        else:
            c.create_text(360,415,text='주사위: —',font=('맑은 고딕',24))
        c.create_text(360,470,text=f'사회복지기금: {s["fund"]}만원',font=('맑은 고딕',14))
        turns_left = max(0, s['next_news_turn'] - s['turn_count'])
        c.create_text(360,505,text=f'다음 뉴스까지: {turns_left}턴',font=('맑은 고딕',16),fill='#8a3d16')
        news = s.get('news')
        if news:
            c.create_text(360,525,text=f'📰 {news["headline"]}\n{news["body"]}', anchor='n',
                          font=('맑은 고딕',11), width=470, justify='center', fill='#8a3d16')
            news_city = news.get('city')
            if news_city is not None:
                flag = CITY_FLAGS.get(BOARD[news_city]['name'])
                if flag:
                    self.draw_flag(c, 320, 575, 80, 40, flag)
        self.draw_visual(c, s)
        if self.landing_impact or (self.dice_animating and self.dice_preview):
            c.move('all', 2 if self.landing_impact % 2 else -2, 0)
        winner = s['winner']
        text = f'P{winner+1} 승리!' if winner is not None else f'현재 차례: P{s["turn"]+1}'
        money_text = '돈: 무한 (솔로 테스트)' if self.solo else f'내 돈: {s["players"][self.me]["money"]}만원'
        current_player = s['turn'] if self.solo else self.me
        p = s['players'][current_player]
        card_text = f'카드: 통행권 {p["passes"]}장 / 미사일 {p["missiles"]}장'
        self.info.config(text=text+'\n'+money_text+'\n'+card_text)
        tile = BOARD[self.selected]
        self.detail.config(text=f'선택: {tile["name"]}\n땅값 {tile["price"]} / 건설비 {tile["build"]}만원' if tile['kind']=='city' else f'선택: {tile["name"]}')
        active = (connected and self.movement_path is None and self.active_visual is None
                  and self.explosion_frames == 0 and (self.solo or s['turn']==self.me)
                  and winner is None)
        i = p['pos']
        rent_active = s['phase'] == 'rent' and s.get('pending_rent', {}).get('who') == current_player
        allowed = dict(roll=s['phase']=='roll' and not self.dice_animating, end=s['phase'] in ('manage','travel'), travel=s['phase']=='travel' and self.selected != 24 and p['money']>=10,
            buy=s['phase']=='manage' and BOARD[i]['kind']=='city' and s['owners'][i]==-1 and p['money']>=BOARD[i]['price'],
            build=s['phase']=='manage' and s['owners'][i]==current_player and s['levels'][i]<3 and p['money']>=BOARD[i]['build'])
        for a,b in self.buttons.items():
            b.config(state='normal' if active and allowed[a] else 'disabled')
        self.rent_buttons['use_pass'].config(state='normal' if active and rent_active and p['passes'] > 0 else 'disabled')
        self.rent_buttons['pay_rent'].config(state='normal' if active and rent_active else 'disabled')
        missile_target = self.selected if 0 <= self.selected < len(BOARD) else -1
        missile_allowed = (active and s['phase'] == 'manage' and p['missiles'] > 0 and
                           0 <= missile_target < len(BOARD) and BOARD[missile_target]['kind'] == 'city')
        self.missile_button.config(state='normal' if missile_allowed else 'disabled')
        stock_player = current_player if self.solo else self.me
        holdings = s['stock_holdings'][stock_player]
        for index, stock in enumerate(s['stocks']):
            country = CITY_FLAGS.get(BOARD[stock['city']]['name'])
            flag_canvas = self.stock_flag_canvases[index]
            flag_canvas.delete('all')
            if country:
                self.draw_flag(flag_canvas, 2, 2, 30, 18, country)
            self.stock_labels[index].config(text=f'{stock["symbol"]} {stock["name"]} {stock["price"]}만원 / {holdings[index]}주')
            buy, sell = self.stock_buttons[index]
            buy.config(state='normal' if active else 'disabled')
            sell.config(state='normal' if active and holdings[index] else 'disabled')
    def quit(self):
        if self.session:
            self.session.close()
        self.root.destroy()

def run(solo=False):
    root = tk.Tk()
    GameApp(root, solo=solo)
    root.mainloop()
