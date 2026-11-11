import socket
import time
import unittest
import random
from network import LocalSession, Session, JsonLines, encode
from rules import Game, BOARD, NEWS_MIN_TURNS, NEWS_MAX_TURNS

def wait_until(fn, timeout=5):
    end = time.monotonic()+timeout
    while time.monotonic()<end:
        if fn(): return True
        time.sleep(.02)
    return False
class RulesTests(unittest.TestCase):
    def test_purchase_build_rent(self):
        g=Game(); s=g.state
        s['players'][0]['pos']=1; s['phase']='manage'
        self.assertTrue(g.act(0,'buy'))
        self.assertTrue(g.act(0,'build'))
        self.assertEqual(s['players'][0]['money'],300-BOARD[1]['price']-BOARD[1]['build'])
        s['players'][1]['pos']=1
        g.land(1)
        self.assertEqual(s['players'][1]['money'],300-(BOARD[1]['price']//4)*3)
        self.assertFalse(g.act(1,'end'))
    def test_bankruptcy(self):
        g=Game(); g.state['players'][0]['money']=0
        g.state['owners'][1]=0; g.state['levels'][1]=1
        g.pay(0,100,1)
        self.assertEqual(g.state['winner'],1)
        self.assertEqual(g.state['owners'][1],-1)
        self.assertFalse(g.act(0,'roll'))
    def test_travel_and_island(self):
        g=Game(); s=g.state
        s['players'][0]['pos']=24; g.land(0)
        self.assertFalse(g.act(0,'travel',32))
        self.assertTrue(g.act(0,'travel',8))
        self.assertEqual(s['players'][0]['jail'],2)
        g.act(0,'end'); g.state['turn']=0
        self.assertTrue(g.act(0,'roll'))
        self.assertEqual(s['players'][0]['jail'],1)

    def test_news_is_composed_after_turn_interval(self):
        g=Game(random.Random(7)); s=g.state
        first_news_turn=s['next_news_turn']
        self.assertTrue(NEWS_MIN_TURNS <= first_news_turn <= NEWS_MAX_TURNS)
        for _ in range(first_news_turn - 1):
            who=s['turn']; s['phase']='manage'
            self.assertTrue(g.act(who, 'end'))
            self.assertIsNone(s['news'])
        who=s['turn']; s['phase']='manage'
        self.assertTrue(g.act(who, 'end'))
        self.assertEqual(s['turn_count'], first_news_turn)
        self.assertIsNotNone(s['news'])
        self.assertIn(':', s['news']['headline'])
        self.assertTrue(s['news']['body'])
        self.assertEqual(s['news_history'], [s['news']['headline']])
        next_delay=s['next_news_turn']-s['turn_count']
        self.assertTrue(NEWS_MIN_TURNS <= next_delay <= NEWS_MAX_TURNS)

    def test_earthquake_collapses_in_order_and_stops_on_miss(self):
        g=Game(); g.state['levels'][1]=3
        rolls=iter((0.1, 0.6))
        g.rng.random=lambda: next(rolls)
        steps=[]
        self.assertEqual(g.apply_earthquake(1, steps), 1)
        self.assertEqual(g.state['levels'][1], 2)
        self.assertEqual(steps, [dict(level=3, chance=30, destroyed=True),
                                 dict(level=2, chance=50, destroyed=False)])

    def test_forced_disaster_records_visual_outcome(self):
        g=Game(random.Random(4)); s=g.state
        g.random_city=lambda: 1
        s['levels'][1]=3
        rolls=iter((0.1, 0.6))
        g.rng.random=lambda: next(rolls)
        g.publish_news(0, 'earthquake')
        event=s['visual_events'][-1]
        self.assertEqual((event['kind'], event['city'], event['before']), ('disaster', 1, 3))
        self.assertEqual([step['destroyed'] for step in event['steps']], [True, False])
        self.assertEqual(s['levels'][1], 2)

    def test_timed_land_events_change_rent(self):
        g=Game(); s=g.state
        s['owners'][1]=0; s['levels'][1]=1; s['players'][1]['pos']=1
        g.add_event('land_rise', 1, 2)
        g.land(1)
        self.assertEqual(s['players'][1]['money'], 300-(BOARD[1]['price']//4)*3*2)
        s['players'][1]['money']=300
        g.add_event('price_crash', 1, 2)
        g.land(1)
        self.assertEqual(s['players'][1]['money'], 300)

    def test_stock_buy_sell_and_price_history(self):
        g=Game(random.Random(3)); s=g.state
        self.assertTrue(g.act(0, 'stock_buy', 0))
        self.assertEqual(s['stock_holdings'][0][0], 1)
        old_price=s['stocks'][0]['price']
        g.update_stocks(s['stocks'][0]['city'], -1)
        self.assertLessEqual(s['stocks'][0]['price'], old_price)
        self.assertTrue(g.act(0, 'stock_sell', 0))
        self.assertEqual(s['stock_holdings'][0][0], 0)

    def test_local_session_runs_without_network(self):
        session=LocalSession()
        session.action('roll')
        state=session.snapshot()[0]
        self.assertEqual(state['turn'], 0)
        self.assertEqual(state['phase'], 'manage')
        session.action('end')
        self.assertEqual(session.snapshot()[0]['turn'], 1)
        session.action('roll')
        self.assertEqual(session.snapshot()[0]['turn'], 1)
        session.action('end')
        self.assertEqual(session.snapshot()[0]['turn'], 0)
        session.close()
        self.assertFalse(session.snapshot()[2])

    def test_framing(self):
        p=JsonLines(); b=encode({'x':1})
        self.assertEqual(p.feed(b[:3]),[])
        self.assertEqual(len(p.feed(b[3:]+b)),2)
        with self.assertRaises(ValueError): p.feed(b'x'*65537)
    def test_host_client_sync_and_disconnect(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1',0)); port=probe.getsockname()[1]
        h,c=Session(True,port=port),Session(False,'127.0.0.1',port)
        h.start()
        try:
            self.assertTrue(wait_until(lambda:'Waiting' in h.snapshot()[1]))
            c.start()
            self.assertTrue(wait_until(lambda:h.snapshot()[2] and c.snapshot()[2]))
            c.action('roll')
            time.sleep(.2)
            self.assertEqual(h.snapshot()[0]['dice'],[])
            h.action('roll')
            self.assertTrue(wait_until(lambda:bool(c.snapshot()[0]['dice'])))
            h.action('end')
            self.assertTrue(wait_until(lambda:c.snapshot()[0]['turn']==1))
            c.action('roll')
            self.assertTrue(wait_until(lambda:c.snapshot()[0]['phase']!='roll' or c.snapshot()[0]['turn']==0))
            self.assertTrue(wait_until(lambda:h.snapshot()[0]==c.snapshot()[0]))
            c.close()
            self.assertTrue(wait_until(lambda:not h.snapshot()[2]))
        finally:
            h.close(); c.close()
            h.thread.join(6)
            if c.thread.ident: c.thread.join(6)
            self.assertFalse(h.thread.is_alive())
    def test_cancel_waiting(self):
        h=Session(True,port=0); h.start()
        self.assertTrue(wait_until(lambda:'Waiting' in h.snapshot()[1]))
        h.close(); h.thread.join(2)
        self.assertFalse(h.thread.is_alive())

if __name__=='__main__': unittest.main()
