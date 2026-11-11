"""Authoritative two-player property game. Amounts are in 만원."""
import copy
import random

from news_config import (DESTRUCTIVE_NEWS, NEWS_COPY, NEWS_WEIGHTS, RECOVERABLE_EVENTS,
                         RENT_SUSPENSIONS, TIMED_NEWS)

NAMES = ['출발', '타이베이', '황금열쇠', '베이징', '마닐라', '기금 납부', '싱가포르', '카이로',
         '무인도', '이스탄불', '황금열쇠', '아테네', '코펜하겐', '스톡홀름', '베른', '베를린',
         '사회복지기금', '오타와', '황금열쇠', '부에노스아이레스', '상파울루', '시드니', '하와이', '리스본',
         '세계여행', '마드리드', '황금열쇠', '도쿄', '파리', '로마', '런던', '서울']
SPECIAL = {0: 'start', 2: 'card', 5: 'tax', 8: 'island', 10: 'card', 16: 'fund', 18: 'card', 24: 'travel', 26: 'card'}
BOARD = [dict(name=n, kind=SPECIAL.get(i, 'city'), price=10 + i * 2,
              build=10 + (i // 8) * 5) for i, n in enumerate(NAMES)]
STOCK_COUNT = 4
STOCK_SYMBOLS = ('A', 'B', 'C', 'D')

# Each news cycle chooses a fresh delay in this range.
NEWS_MIN_TURNS = 2
NEWS_MAX_TURNS = 7
NEWS_INTERVAL = 4  # Backward-compatible default for external callers.
NEWS_LEADS = ['긴급 뉴스', '세계 경제 속보', '현지 특파원', '오늘의 블루마블']
NEWS_SUBJECTS = [
    ('관광 열풍', '관광객이 몰리며 여행지의 활기가 높아졌습니다.'),
    ('시장 활황', '투자 심리가 살아나며 시장에 활력이 돌고 있습니다.'),
    ('교통 호재', '새로운 교통망이 개통되어 이동이 한층 편리해졌습니다.'),
    ('기상 악화', '갑작스러운 날씨 변화로 모두가 지출을 줄이고 있습니다.'),
]
NEWS_EFFECTS = [
    ('소비 진작', '모든 플레이어가 경기 부양금 10만원을 받습니다.', 'all', 10),
    ('긴축 재정', '모든 플레이어가 긴급 부담금 10만원을 냅니다.', 'all', -10),
    ('행운의 주인공', '현재 플레이어가 특별 보너스 20만원을 받습니다.', 'current', 20),
    ('공동 기금', '사회복지기금에 15만원이 적립됩니다.', 'fund', 15),
    ('지진 발생', '무작위 국가에서 지진이 발생했습니다.', 'earthquake', 0),
    ('소행성 충돌', '건물을 파괴하고 관광객 증가로 통행료가 잠시 2배가 됩니다.', 'asteroid', 0),
    ('지진해일', '건물은 침수 피해를 입고 일반적인 땅값 하락보다 오래 통행료가 중단됩니다.', 'tsunami', 0),
    ('침수 경보', '침수된 땅은 잠시 통행료를 받을 수 없습니다.', 'flood', 3),
    ('땅값 상승', '해당 땅의 통행료가 일정 기간 2배가 됩니다.', 'land_rise', 4),
    ('집값 폭락', '해당 땅은 일정 기간 통행료를 받지 못합니다.', 'price_crash', 3),
    ('전쟁 발발', '한 국가의 건물을 모두 파괴합니다. 20% 확률로 세계전쟁으로 번집니다.', 'war', 0),
    ('세계 문화 축제', '5~8턴 동안 통행료가 1.5배가 됩니다.', 'festival', 0),
    ('도시 재건 지원', '5~8턴 동안 건설비가 50% 할인됩니다.', 'urban_renewal', 0),
    ('경기 침체', '5~8턴 동안 통행료가 절반으로 감소합니다.', 'recession', 0),
    ('긴급 복구', '도시의 통행료 감소·중단 효과를 해제합니다. 피해가 없으면 5턴 건설 할인을 줍니다.', 'recovery', 0),
    ('재도약 지원금', '총자산이 적은 플레이어에게 30만원을 지급합니다.', 'relief', 30),
]


class Game:
    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        stock_cities = self.rng.sample([i for i, tile in enumerate(BOARD) if tile['kind'] == 'city'], STOCK_COUNT)
        stocks = [dict(symbol=STOCK_SYMBOLS[index], name=f'{BOARD[city]["name"]} 연계주', city=city,
                       price=100, history=[100]) for index, city in enumerate(stock_cities)]
        self.state = dict(players=[dict(money=300, pos=0, jail=0, laps=0, passes=0, missiles=0) for _ in range(2)],
                          owners=[-1]*32, levels=[0]*32, turn=0, phase='roll', dice=[],
                          fund=0, winner=None, turn_count=0, news=None, news_history=[], city_news=[],
                          active_events=[], pending_rent=None, last_destructive_turn=-999, next_news_turn=self.rng.randint(NEWS_MIN_TURNS, NEWS_MAX_TURNS),
                          stocks=stocks,
                          stock_holdings=[[0]*STOCK_COUNT for _ in range(2)],
                          visual_seq=0, visual_events=[],
                          logs=['게임 시작! 플레이어 1이 먼저 진행합니다.'])

    def snapshot(self):
        snapshot = copy.deepcopy(self.state)
        snapshot['city_stats'] = [dict(rent=self.rent_for(i), build_cost=self.build_cost(i))
                                  for i in range(len(BOARD))]
        return snapshot

    def log(self, message):
        self.state['logs'] = (self.state['logs'] + [message])[-40:]

    def visual(self, kind, city=None, title='', steps=None, **details):
        """Share the authoritative outcome of an effect with both clients."""
        self.state['visual_seq'] += 1
        event = dict(id=self.state['visual_seq'], kind=kind, city=city,
                     title=title, steps=steps or [], **details)
        self.state['visual_events'] = (self.state['visual_events'] + [event])[-24:]

    def remember_city_news(self, article):
        """Keep the latest incident for each city so newer headlines don't erase its marker."""
        if article.get('target') == 'war' and article.get('city') is None:
            cities = [i for i, tile in enumerate(BOARD) if tile['kind'] == 'city']
        else:
            cities = []
            city = article.get('city')
            if type(city) is int and BOARD[city]['kind'] == 'city':
                cities.append(city)
            cities.extend(i for i in article.get('cities', [])
                          if type(i) is int and BOARD[i]['kind'] == 'city' and i not in cities)
        for city in cities:
            self.state['city_news'] = [item for item in self.state['city_news'] if item['city'] != city]
            self.state['city_news'].append(dict(city=city, target=article.get('target'),
                                                headline=article['headline'], body=article['body'],
                                                turn=article['turn']))
        self.state['city_news'] = self.state['city_news'][-64:]

    def update_stocks(self, city=None, direction=1):
        """Move the related stock and keep a short price history for the graph."""
        for stock in self.state['stocks']:
            if city is not None and stock['city'] != city:
                continue
            percent = self.rng.randint(10, 25) * direction
            stock['price'] = max(10, int(stock['price'] * (100 + percent) / 100))
            stock['history'] = (stock['history'] + [stock['price']])[-20:]

    def trade_stock(self, who, stock_index, buy):
        if type(stock_index) is not int or not 0 <= stock_index < len(self.state['stocks']):
            return False
        stock = self.state['stocks'][stock_index]
        holdings = self.state['stock_holdings'][who]
        if buy:
            if self.state['players'][who]['money'] < stock['price']:
                return False
            self.state['players'][who]['money'] -= stock['price']
            holdings[stock_index] += 1
            self.log(f'P{who+1}: {stock["symbol"]} 주식 1주 매수')
            self.visual('headline', stock['city'], '주식 매수', effect='stock_buy')
        elif holdings[stock_index]:
            self.state['players'][who]['money'] += stock['price']
            holdings[stock_index] -= 1
            self.log(f'P{who+1}: {stock["symbol"]} 주식 1주 매도')
            self.visual('headline', stock['city'], '주식 매도', effect='stock_sell')
        else:
            return False
        return True

    def apply_earthquake(self, city, steps=None):
        """Collapse buildings from hotel to villa, stopping at the first miss."""
        collapsed = 0
        destruction_chances = {3: 0.3, 2: 0.5, 1: 0.7}
        for level in (3, 2, 1):
            if self.state['levels'][city] < level:
                continue
            destroyed = self.rng.random() < destruction_chances[level]
            if steps is not None:
                steps.append(dict(level=level, chance=int(destruction_chances[level] * 100),
                                  destroyed=destroyed))
            if not destroyed:
                break
            self.state['levels'][city] -= 1
            collapsed += 1
        return collapsed

    def random_city(self):
        return self.rng.choice([i for i, tile in enumerate(BOARD) if tile['kind'] == 'city'])

    def add_event(self, event_type, city=None, turns=0):
        # Repeated news refreshes the remaining duration, never stacks copies.
        matches = [e for e in self.state['active_events'] if e['type'] == event_type and e['city'] == city]
        remaining = max([turns] + [e['turns_left'] for e in matches])
        self.state['active_events'] = [e for e in self.state['active_events'] if e not in matches]
        self.state['active_events'].append(dict(type=event_type, city=city, turns_left=remaining))

    def expire_events(self):
        remaining = []
        for event in self.state['active_events']:
            event['turns_left'] -= 1
            if event['turns_left'] > 0:
                remaining.append(event)
        self.state['active_events'] = remaining

    def city_event(self, city, event_type):
        return any(event['city'] == city and event['type'] == event_type
                   for event in self.state['active_events'])

    def build_cost(self, city):
        cost = BOARD[city]['build']
        return (cost + 1) // 2 if self.city_event(city, 'urban_renewal') else cost

    def rent_for(self, city):
        if BOARD[city]['kind'] != 'city':
            return 0
        if any(self.city_event(city, kind) for kind in RENT_SUSPENSIONS):
            return 0
        rent = (BOARD[city]['price'] // 4) * [1, 3, 7, 14][self.state['levels'][city]]
        # Strongest bonus wins; recession halves the resulting rent. Never compound bonuses.
        multiplier = 2 if any(self.city_event(city, kind) for kind in ('land_rise', 'tourism_boom')) else (
            1.5 if self.city_event(city, 'festival') else 1)
        if self.city_event(city, 'recession'):
            multiplier *= .5
        return int(rent * multiplier)

    def net_worth(self, who):
        return (self.state['players'][who]['money']
                + sum(BOARD[i]['price'] + self.state['levels'][i] * BOARD[i]['build']
                      for i, owner in enumerate(self.state['owners']) if owner == who)
                + sum(count * stock['price'] for count, stock in
                      zip(self.state['stock_holdings'][who], self.state['stocks'])))

    def news_candidates(self):
        previous = (self.state['news'] or {}).get('target')
        turn = self.state['turn_count']
        destructive_allowed = turn >= 8 and turn - self.state['last_destructive_turn'] >= 8
        return [row for row in NEWS_EFFECTS if row[2] != previous
                and (row[2] not in DESTRUCTIVE_NEWS or destructive_allowed)]

    def publish_news(self, current_player, forced_target=None):
        """Select on the host, apply once, then publish the same article and outcome to both peers."""
        forced = [row for row in NEWS_EFFECTS if row[2] == forced_target]
        if forced:
            name, description, target, amount = self.rng.choice(forced)
        else:
            candidates = self.news_candidates()
            name, description, target, amount = self.rng.choices(
                candidates, weights=[NEWS_WEIGHTS[(row[2], row[3])] for row in candidates], k=1)[0]
        if target in DESTRUCTIVE_NEWS:
            self.state['last_destructive_turn'] = self.state['turn_count']
        city = None
        cities = []
        duration = 0
        copy_key = 'stimulus' if target == 'all' and amount > 0 else 'austerity' if target == 'all' else target
        result = ''
        visual = dict(kind='headline', title=name, effect=target, who=current_player)
        if target in DESTRUCTIVE_NEWS or target in TIMED_NEWS or target == 'recovery':
            city = self.random_city()
            visual.update(kind='disaster', city=city, before=self.state['levels'][city])

        if target == 'earthquake':
            steps = []
            collapsed = self.apply_earthquake(city, steps)
            cities = [city] if collapsed else []
            result = (f'호텔 30% → 빌딩 50% → 별장 70% 순서로 판정합니다. '
                      f'건물 {collapsed}단계 파괴.' if collapsed else
                      '건물이 없거나 첫 판정을 버텨 건물 피해가 없습니다.')
            visual.update(steps=steps)
            self.update_stocks(city, -1)
        elif target == 'asteroid':
            before = self.state['levels'][city]
            self.state['levels'][city] = 0
            cities = [city] if before else []
            duration = self.rng.randint(*TIMED_NEWS['tourism_boom'])
            self.add_event('tourism_boom', city, duration)
            result = f'건물 {before}단계 전부 파괴. 직접 재건해야 합니다. 관광객 증가로 {duration}턴간 통행료 2배.'
            visual.update(destroyed_all=True)
            self.update_stocks(city, -1)
        elif target in TIMED_NEWS:
            duration = self.rng.randint(*TIMED_NEWS[target])
            self.add_event(target, city, duration)
            if target in RENT_SUSPENSIONS:
                result = f'건물은 유지됩니다. {duration}턴 동안 통행료를 받지 못합니다.'
            elif target == 'urban_renewal':
                result = f'{duration}턴 동안 건설비가 50% 할인됩니다. 할인된 비용은 올림 처리합니다.'
            elif target == 'recession':
                result = f'{duration}턴 동안 통행료가 절반으로 줄어듭니다.'
            else:
                result = f'{duration}턴 동안 통행료가 {"1.5" if target == "festival" else "2"}배가 됩니다.'
            self.update_stocks(city, -1 if target in RECOVERABLE_EVENTS else 1)
        elif target == 'war':
            if self.rng.random() < .2:
                copy_key = 'world_war'
                all_steps = {}
                total = 0
                for index, tile in enumerate(BOARD):
                    if tile['kind'] != 'city':
                        continue
                    steps = []
                    before = self.state['levels'][index]
                    collapsed = self.apply_earthquake(index, steps)
                    all_steps[index] = (before, steps)
                    total += collapsed
                    if collapsed:
                        cities.append(index)
                    self.update_stocks(index, -1)
                focus = cities[0] if cities else city
                visual.update(city=focus, before=all_steps[focus][0], steps=all_steps[focus][1],
                              global_war=True, title='세계전쟁')
                city = None
                result = f'모든 국가에 호텔 30% → 빌딩 50% → 별장 70% 순차 파괴 판정. 총 {total}단계 파괴.'
            else:
                before = self.state['levels'][city]
                self.state['levels'][city] = 0
                cities = [city] if before else []
                result = f'해당 국가 건물 {before}단계가 전부 파괴되었습니다. 다른 국가는 영향을 받지 않습니다.'
                visual.update(destroyed_all=True)
                self.update_stocks(city, -1)
        elif target == 'recovery':
            affected = sorted({e['city'] for e in self.state['active_events'] if e['type'] in RECOVERABLE_EVENTS})
            if affected:
                city = self.rng.choice(affected)
                self.state['active_events'] = [e for e in self.state['active_events']
                                              if not (e['city'] == city and e['type'] in RECOVERABLE_EVENTS)]
                result = '침수·지진해일·집값 폭락·경기 침체 효과를 해제했습니다. 기존 건물은 그대로 유지됩니다.'
            else:
                duration = 5
                self.add_event('urban_renewal', city, duration)
                result = '현재 복구할 악재가 없어 대신 5턴 동안 건설비 50% 할인을 지원합니다.'
            visual.update(city=city, before=self.state['levels'][city])
            self.update_stocks(city, 1)
        elif target == 'relief':
            worth = [self.net_worth(who) for who in (0, 1)]
            who = self.rng.choice([i for i in (0, 1) if worth[i] == min(worth)])
            self.state['players'][who]['money'] += amount
            result = f'총자산이 적은 P{who+1}에게 재도약 지원금 {amount}만원을 지급합니다.'
            visual.update(who=who, amount=amount)
        elif target == 'all':
            for player in self.state['players']:
                player['money'] = max(0, player['money'] + amount)
            result = description
            visual.update(amount=amount)
            self.update_stocks(self.random_city(), 1 if amount > 0 else -1)
        elif target == 'current':
            self.state['players'][current_player]['money'] += amount
            result = f'P{current_player+1}에게 특별 보너스 {amount}만원 지급.'
            visual.update(amount=amount)
            self.update_stocks(self.random_city(), 1)
        else:
            self.state['fund'] += amount
            result = description
            visual.update(amount=amount)

        headlines, details = NEWS_COPY[copy_key]
        city_name = BOARD[city]['name'] if city is not None else ''
        previous_headline = (self.state['news'] or {}).get('headline', '')
        titles = [line.format(city=city_name) for line in headlines]
        title = self.rng.choice([line for line in titles if line not in previous_headline] or titles)
        article = dict(headline=f'{self.rng.choice(NEWS_LEADS)}: {title}',
                       body=f'{self.rng.choice(details)} {result}', target=target,
                       turn=self.state['turn_count'], city=city, cities=cities)
        visual.update(subtitle=result)
        if duration:
            visual['duration'] = duration
        self.visual(**visual)
        self.state['news'] = article
        self.remember_city_news(article)
        self.state['news_history'] = (self.state['news_history'] + [article['headline']])[-12:]
        self.log(f'📰 {article["headline"]}')
        self.log(article['body'])

    def advance_turn(self, who):
        self.state['turn_count'] += 1
        self.state['turn'], self.state['phase'] = 1-who, 'roll'
        self.expire_events()
        if self.state['turn_count'] >= self.state['next_news_turn']:
            self.publish_news(self.state['turn'])
            delay = self.rng.randint(NEWS_MIN_TURNS, NEWS_MAX_TURNS)
            self.state['next_news_turn'] = self.state['turn_count'] + delay

    def pay(self, who, amount, recipient=None):
        p = self.state['players'][who]
        # Automatically liquidate improvements, then land, at half cost.
        while p['money'] < amount:
            owned = [i for i, o in enumerate(self.state['owners']) if o == who]
            if not owned:
                break
            i = max(owned, key=lambda x: self.state['levels'][x])
            if self.state['levels'][i]:
                self.state['levels'][i] -= 1
                value = BOARD[i]['build']//2
            else:
                self.state['owners'][i] = -1
                value = BOARD[i]['price']//2
            p['money'] += value
            self.log(f'P{who+1}: {BOARD[i]["name"]} 자산 매각 +{value}')
        paid = min(p['money'], amount)
        p['money'] -= paid
        if recipient is not None:
            self.state['players'][recipient]['money'] += paid
        if paid < amount:
            self.state['winner'] = 1-who
            self.state['phase'] = 'over'
            self.log(f'P{who+1} 파산! P{2-who} 승리')
        return paid

    def resolve_rent(self, who, use_pass):
        pending = self.state['pending_rent']
        if not pending or pending['who'] != who:
            return False
        if use_pass:
            if self.state['players'][who]['passes'] <= 0:
                return False
            self.state['players'][who]['passes'] -= 1
            self.state['pending_rent'] = None
            self.state['phase'] = 'manage'
            self.log(f'P{who+1}: 통행권 사용, 통행료 면제')
            self.visual('headline', self.state['players'][who]['pos'], '통행권 사용', effect='pass')
            return True
        self.state['pending_rent'] = None
        self.pay(who, pending['amount'], pending['owner'])
        self.visual('headline', self.state['players'][who]['pos'], '통행료 지불', effect='rent', who=who, amount=-pending['amount'])
        if self.state['winner'] is None:
            self.state['phase'] = 'manage'
        return True

    def land(self, who):
        s = self.state
        p = s['players'][who]
        i = p['pos']
        tile = BOARD[i]
        self.log(f'P{who+1}: {tile["name"]} 도착')
        if tile['kind'] == 'city':
            owner = s['owners'][i]
            if owner not in (-1, who):
                rent = self.rent_for(i)
                self.log(f'P{who+1} → P{owner+1} 통행료 {rent}')
                if rent:
                    if p['passes']:
                        s['pending_rent'] = dict(who=who, owner=owner, amount=rent)
                        s['phase'] = 'rent'
                        self.log('통행권을 사용하거나 통행료를 지불하세요.')
                    else:
                        self.pay(who, rent, owner)
                        self.visual('headline', i, '통행료 지불', effect='rent', who=who, amount=-rent)
        elif tile['kind'] == 'tax':
            s['fund'] += self.pay(who, 20)
            self.log('사회복지기금 20 납부')
        elif tile['kind'] == 'fund':
            self.log(f'사회복지기금 {s["fund"]} 수령')
            p['money'] += s['fund']
            s['fund'] = 0
        elif tile['kind'] == 'island':
            p['jail'] = 2
            self.log('무인도: 다음 2턴 휴식')
        elif tile['kind'] == 'travel':
            self.log('세계여행: 목적지를 선택하세요 (비용 10)')
            s['phase'] = 'travel'
        elif tile['kind'] == 'card':
            card = self.rng.randrange(7)
            if card < 2:
                p['money'] += 30 if card == 0 else 50
                self.log(f'황금열쇠: 보너스 {30 if card == 0 else 50} 수령')
            elif card == 2:
                self.log('황금열쇠: 수리비 30 납부')
                self.pay(who, 30)
            elif card == 3:
                p['pos'] = 0
                p['money'] += 30
                self.log('황금열쇠: 출발로 이동, 월급 30 수령')
            elif card == 5:
                p['passes'] += 1
                self.log('황금열쇠: 통행권 획득 (1회용)')
            elif card == 6:
                p['missiles'] += 1
                self.log('황금열쇠: 미사일 발사권 획득')
            else:
                p['pos'], p['jail'] = 8, 2
                self.log('황금열쇠: 무인도로 이동, 2턴 휴식')
            self.visual('headline', title='황금열쇠', effect='card')

    def act(self, who, action, target=None):
        s = self.state
        if type(who) is not int or who != s['turn'] or s['winner'] is not None:
            return False
        p = s['players'][who]
        i = p['pos']
        if action in ('use_pass', 'pay_rent') and s['phase'] == 'rent':
            return self.resolve_rent(who, action == 'use_pass')
        if action == 'roll' and s['phase'] == 'roll':
            if p['jail']:
                p['jail'] -= 1
                self.log(f'P{who+1} 무인도 휴식 (남은 횟수 {p["jail"]})')
                self.advance_turn(who)
                return True
            s['dice'] = [self.rng.randint(1, 6), self.rng.randint(1, 6)]
            self.visual('dice', title=f'P{who+1} 주사위', dice=list(s['dice']),
                        who=who, from_pos=i, to_pos=(i + sum(s['dice'])) % 32)
            new = i + sum(s['dice'])
            if new >= 32:
                p['laps'] += 1
                salary = 30 + (p['laps']-1) * 10
                p['money'] += salary
                self.log(f'P{who+1} 출발 통과: {p["laps"]}바퀴 보너스 {salary}')
                self.visual('headline', title='출발 보너스', effect='salary', who=who, amount=salary)
            p['pos'] = new % 32
            s['phase'] = 'manage'
            self.land(who)
        elif action == 'travel' and s['phase'] == 'travel' and type(target) is int and 0 <= target < 32 and target != 24:
            if p['money'] < 10:
                return False
            p['money'] -= 10
            p['pos'] = target
            s['phase'] = 'manage'
            self.land(who)
        elif action in ('stock_buy', 'stock_sell'):
            return self.trade_stock(who, target, action == 'stock_buy')
        elif action == 'missile' and s['phase'] == 'manage' and p['missiles'] and type(target) is int and 0 <= target < 32 and BOARD[target]['kind'] == 'city':
            p['missiles'] -= 1
            before = s['levels'][target]
            steps = []
            collapsed = self.apply_earthquake(target, steps)
            self.visual('disaster', target, '미사일 공격', steps, effect='missile', before=before)
            self.update_stocks(target, -1)
            article = dict(headline=f'미사일 발사: {BOARD[target]["name"]}',
                           body=f'{BOARD[target]["name"]}의 건물 {collapsed}단계가 피해를 입었습니다.',
                           target='missile', turn=s['turn_count'], city=target,
                           cities=[target] if before != s['levels'][target] else [])
            s['news'] = article
            self.remember_city_news(article)
            s['news_history'] = (s['news_history'] + [article['headline']])[-8:]
            self.log(f'🛰️ {article["headline"]}')
            self.log(article['body'])
        elif action == 'buy' and s['phase'] == 'manage' and BOARD[i]['kind'] == 'city' and s['owners'][i] == -1 and p['money'] >= BOARD[i]['price']:
            p['money'] -= BOARD[i]['price']
            s['owners'][i] = who
            self.log(f'P{who+1}: {BOARD[i]["name"]} 구매')
            self.visual('property', i, '땅 구매', effect='buy', who=who, amount=-BOARD[i]['price'])
        elif action == 'build' and s['phase'] == 'manage' and s['owners'][i] == who and s['levels'][i] < 3 and p['money'] >= self.build_cost(i):
            cost = self.build_cost(i)
            p['money'] -= cost
            s['levels'][i] += 1
            self.log(f'{BOARD[i]["name"]}: {s["levels"][i]}단계 건물 건설')
            self.visual('property', i, ['','별장 건설','빌딩 건설','호텔 건설'][s['levels'][i]], effect='build', level=s['levels'][i], who=who, amount=-cost)
        elif action == 'end' and s['phase'] in ('manage', 'travel'):
            self.advance_turn(who)
        else:
            return False
        return True
