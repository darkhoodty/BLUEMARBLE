"""Host-side news copy and balancing data. No presentation-only randomness here."""

NEWS_WEIGHTS = {
    ('all', 10): 7, ('all', -10): 4, ('current', 20): 5, ('fund', 15): 15,
    ('earthquake', 0): 5, ('asteroid', 0): 3, ('tsunami', 0): 4,
    ('flood', 3): 6, ('land_rise', 4): 10, ('price_crash', 3): 8, ('war', 0): 4,
    ('festival', 0): 8, ('urban_renewal', 0): 7, ('recession', 0): 6,
    ('recovery', 0): 5, ('relief', 30): 3,
}
DESTRUCTIVE_NEWS = {'earthquake', 'asteroid', 'war'}
RENT_SUSPENSIONS = {'flood', 'tsunami', 'price_crash'}
RECOVERABLE_EVENTS = RENT_SUSPENSIONS | {'recession'}
TIMED_NEWS = {
    'flood': (5, 10), 'tsunami': (10, 15), 'price_crash': (5, 10),
    'land_rise': (5, 10), 'tourism_boom': (5, 10), 'festival': (5, 8),
    'urban_renewal': (5, 8), 'recession': (5, 8),
}

# Each title, scene-setting sentence and actual result are composed separately.
NEWS_COPY = {
    'stimulus': (
        ['소비쿠폰 풀린다…세계 경제에 온기', '각국 공동 부양책, 여행 시장 다시 활짝', '가계 지원 예산 통과…지갑에 여유'],
        ['각국이 소비 회복을 위한 공동 지원책을 발표했습니다.', '상권에 활기를 더하기 위한 긴급 예산이 집행됩니다.']),
    'austerity': (
        ['긴급 재정 부담금 신설…모두 분담', '재정 적자 경보, 긴축 정책 시행', '세계 공동 부담금…지출 조정 필요'],
        ['정부들이 재정 안정을 위한 공동 분담안을 확정했습니다.', '불어난 공공 지출을 줄이기 위한 조치가 시행됩니다.']),
    'current': (
        ['행운의 여행객 선정…특별 보너스 지급', '여행 캠페인 당첨자 발표', '오늘의 주인공에게 깜짝 선물'],
        ['세계 관광 협회가 행운의 여행객에게 보너스를 전달합니다.', '여행 응원 캠페인의 특별 수상자가 선정됐습니다.']),
    'fund': (
        ['사회복지기금에 기부 행렬', '국제 자선 경매 수익, 공동 기금으로', '공동 기금 확충…다음 방문객 주목'],
        ['국제 모금 행사에서 마련한 성금이 공동 기금에 전달됐습니다.', '지역 사회를 돕기 위한 기부금이 적립됩니다.']),
    'earthquake': (
        ['{city} 지진 발생…건물 안전 점검', '{city} 뒤흔든 강진, 피해 확인 중', '{city} 긴급 속보…건물 내진 성능 시험대'],
        ['강한 진동이 감지돼 건물별 피해 조사가 시작됐습니다.', '구조 당국이 높은 건물부터 안전 상태를 확인하고 있습니다.']),
    'asteroid': (
        ['{city} 소행성 충돌…충돌구 관광 급부상', '{city} 하늘 가른 불덩이, 재건 뒤 관광 기회', '{city}에 남은 거대한 흔적…관광객 몰린다'],
        ['충돌로 건물이 파괴됐지만 새로 생긴 충돌구가 관광 명소로 주목받고 있습니다.', '피해 현장 복구와 함께 운석 관람 수요가 빠르게 늘고 있습니다.']),
    'tsunami': (
        ['{city} 지진해일…장기 침수 경보', '{city} 해일 덮쳤다, 긴 배수 작업 예고', '{city} 수위 급상승…시설 운영 장기 중단'],
        ['거대한 해일로 도시 곳곳이 물에 잠겨 배수 작업이 시작됐습니다.', '침수 피해가 넓어 시설이 정상화되기까지 시간이 필요합니다.']),
    'flood': (
        ['{city} 집중호우…일시 운영 중단', '{city} 배수 비상, 통행료 징수 멈춰', '{city} 물에 잠긴 거리…복구 작업 착수'],
        ['갑작스러운 호우로 시설 운영이 잠시 중단됩니다.', '배수 시설 정비가 끝날 때까지 임시 휴업에 들어갑니다.']),
    'land_rise': (
        ['{city} 개발 호재…땅값 들썩', '{city} 신도심 인기 급등, 임대 수요 확대', '{city} 교통망 개통…부동산 시장 훈풍'],
        ['새로운 교통망과 개발 계획이 도시의 인기를 끌어올리고 있습니다.', '상권에 방문객과 투자 수요가 함께 몰리고 있습니다.']),
    'price_crash': (
        ['{city} 집값 급락…임대료 동결 조치', '{city} 부동산 쇼크, 당분간 무료 개방', '{city} 공실 급증…통행료 수입 끊겨'],
        ['급격히 얼어붙은 시장을 안정시키기 위한 임시 조치가 시행됩니다.', '부동산 수요가 위축돼 시설이 한동안 수입을 얻지 못합니다.']),
    'war': (
        ['{city} 전쟁 발발…도시 시설 피해', '{city} 무력 충돌 격화, 기반 시설 붕괴', '{city} 긴급 대피령…전쟁 피해 확산 우려'],
        ['현지 무력 충돌로 도시 기반 시설이 파괴됐습니다.', '충돌이 확대되며 건물과 시설이 큰 피해를 입었습니다.']),
    'world_war': (
        ['지역 충돌, 세계전쟁으로 번졌다', '세계전쟁 비상…모든 도시 안전 점검', '전 세계로 확산된 전쟁, 건물 피해 집계'],
        ['20% 확률의 확전이 발생해 모든 국가가 영향을 받습니다.', '전쟁이 전 세계로 번져 국가별 건물 피해 판정이 진행됩니다.']),
    'festival': (
        ['{city} 세계 문화 축제 개막', '{city} 야간 축제 흥행…숙박 수요 쑥', '{city} 국제 박람회, 관광객 발길 이어져'],
        ['한정 기간 열리는 문화 행사에 관광객이 몰리고 있습니다.', '공연과 전시가 잇따르며 도시의 방문 수요가 증가했습니다.']),
    'urban_renewal': (
        ['{city} 재건 보조금…건설비 절반 지원', '{city} 도시 재생 사업, 건설 문턱 낮춘다', '{city} 친환경 건축 지원안 통과'],
        ['도시 재건을 돕기 위한 한시적 건설 보조금이 마련됐습니다.', '지역 건축 시장을 활성화하기 위해 공사 비용을 지원합니다.']),
    'recession': (
        ['{city} 경기 둔화…방문객 지출 줄어', '{city} 관광 비수기, 수익성 일시 하락', '{city} 소비 위축…상권 회복 기다린다'],
        ['여행 수요가 줄면서 시설의 수입이 일시적으로 감소합니다.', '지역 상권이 잠시 숨을 고르며 임대 수익이 줄고 있습니다.']),
    'recovery': (
        ['{city} 긴급 복구 완료…다시 열린 도시', '{city} 정상화 선언, 시설 운영 재개', '{city} 민관 합동 복구…악재 걷혔다'],
        ['복구 인력과 긴급 자금 투입으로 정상 운영 여건을 되찾았습니다.', '현지 지원팀이 피해 수습과 시장 정상화 작업을 마쳤습니다.']),
    'relief': (
        ['재도약 지원책…어려운 여행객 먼저 돕는다', '격차 완화 기금, 자산 적은 플레이어 지원', '다시 시작할 기회…재도전 지원금 지급'],
        ['현금과 부동산, 보유 주식을 합산해 지원 대상을 정했습니다.', '세계 여행 협회가 자산이 적은 플레이어의 재도전을 응원합니다.']),
}


def event_catalog(news_effects):
    bad = {'earthquake', 'war', 'asteroid', 'missile'} | RECOVERABLE_EVENTS
    catalog = {}
    for name, description, target, _ in news_effects:
        tone = 'neutral' if target in {'all', 'fund'} else 'bad' if target in bad else 'good'
        catalog[target] = dict(name=name, description=description, tone=tone,
                               icon={'good': '↑', 'bad': '↓', 'neutral': '◇'}[tone],
                               timed=target in TIMED_NEWS)
    catalog['tourism_boom'] = dict(name='관광객 증가', description='통행료가 2배가 됩니다.', tone='good', icon='↑', timed=True)
    catalog['missile'] = dict(name='미사일 공격', description='건물 파괴 판정이 적용되었습니다.', tone='bad', icon='↓', timed=False)
    return catalog
