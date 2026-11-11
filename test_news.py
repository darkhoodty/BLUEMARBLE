"""Gameplay regressions for balanced news, recovery and network-sized state."""
import random
import unittest
from unittest.mock import patch

from network import JsonLines, encode
from news_config import DESTRUCTIVE_NEWS, NEWS_WEIGHTS
from rules import BOARD, Game, NEWS_EFFECTS


class NewsTests(unittest.TestCase):
    def setUp(self):
        self.game = Game(random.Random(42))
        self.game.random_city = lambda: 15
        self.state = self.game.state
        self.state['owners'][15] = 0
        self.state['levels'][15] = 3

    def test_initial_grace_and_destruction_cooldown(self):
        for turn in range(8):
            self.state['turn_count'] = turn
            self.assertFalse(DESTRUCTIVE_NEWS & {r[2] for r in self.game.news_candidates()})
        self.state['turn_count'] = 8
        self.assertTrue(DESTRUCTIVE_NEWS <= {r[2] for r in self.game.news_candidates()})
        self.game.publish_news(0, 'earthquake')
        self.state['turn_count'] = 15
        self.assertFalse(DESTRUCTIVE_NEWS & {r[2] for r in self.game.news_candidates()})
        self.state['turn_count'] = 16
        self.assertIn('war', {r[2] for r in self.game.news_candidates()})
        self.assertNotIn('earthquake', {r[2] for r in self.game.news_candidates()})

    def test_weighted_pool_and_no_immediate_repeats(self):
        self.assertEqual(sum(NEWS_WEIGHTS.values()), 100)
        self.assertEqual({(r[2], r[3]) for r in NEWS_EFFECTS}, set(NEWS_WEIGHTS))
        last = None
        for turn in range(0, 200, 5):
            self.state['turn_count'] = turn
            self.game.publish_news(0)
            self.assertNotEqual(self.state['news']['target'], last)
            last = self.state['news']['target']

    def test_tsunami_keeps_buildings_and_expires(self):
        self.game.publish_news(0, 'tsunami')
        duration = self.state['active_events'][0]['turns_left']
        self.assertIn(duration, range(10, 16))
        self.assertEqual(self.state['levels'][15], 3)
        self.assertEqual(self.game.rent_for(15), 0)
        for _ in range(duration):
            self.game.expire_events()
        self.assertEqual(self.game.rent_for(15), BOARD[15]['price'] // 4 * 14)

    def test_asteroid_rebuilding_benefits_from_tourism(self):
        self.game.publish_news(0, 'asteroid')
        self.assertEqual(self.state['levels'][15], 0)
        self.assertEqual(self.game.rent_for(15), BOARD[15]['price'] // 4 * 2)
        self.state['players'][0]['pos'] = 15
        self.state['phase'] = 'manage'
        self.assertTrue(self.game.act(0, 'build'))
        self.assertEqual(self.game.rent_for(15), BOARD[15]['price'] // 4 * 3 * 2)

    def test_local_war_and_world_war_have_distinct_damage(self):
        with patch.object(self.game.rng, 'random', return_value=.9):
            self.game.publish_news(0, 'war')
        self.assertEqual(self.state['levels'][15], 0)
        self.assertTrue(self.state['visual_events'][-1]['destroyed_all'])
        self.state['levels'][15] = self.state['levels'][31] = 3
        with patch.object(self.game.rng, 'random', return_value=.1):
            self.game.publish_news(0, 'war')
        self.assertEqual((self.state['levels'][15], self.state['levels'][31]), (0, 0))
        self.assertTrue(self.state['visual_events'][-1]['global_war'])
        self.assertIsNone(self.state['news']['city'])

    def test_buff_cap_recession_and_toll_suspension(self):
        base = self.game.rent_for(15)
        for kind in ('festival', 'land_rise', 'tourism_boom'):
            self.game.add_event(kind, 15, 5)
        self.assertEqual(self.game.rent_for(15), base * 2)
        self.game.add_event('recession', 15, 5)
        self.assertEqual(self.game.rent_for(15), base)
        self.game.add_event('flood', 15, 5)
        self.assertEqual(self.game.rent_for(15), 0)

    def test_build_discount_affordability_and_snapshot_match(self):
        self.state['players'][0].update(pos=15, money=8)
        self.state.update(phase='manage')
        self.state['levels'][15] = 0
        self.game.add_event('urban_renewal', 15, 5)
        cost = self.game.build_cost(15)
        self.assertEqual(cost, 8)
        self.assertEqual(self.game.snapshot()['city_stats'][15]['build_cost'], cost)
        self.assertTrue(self.game.act(0, 'build'))
        self.assertEqual(self.state['players'][0]['money'], 0)

    def test_recovery_removes_only_negative_effects(self):
        for kind in ('flood', 'tsunami', 'price_crash', 'recession', 'festival'):
            self.game.add_event(kind, 15, 6)
        self.game.publish_news(0, 'recovery')
        self.assertEqual([e['type'] for e in self.state['active_events']], ['festival'])
        self.assertEqual(self.state['levels'][15], 3)

    def test_refresh_does_not_stack_and_relief_uses_total_assets(self):
        self.game.add_event('festival', 15, 7)
        self.game.add_event('festival', 15, 5)
        self.assertEqual(self.state['active_events'], [dict(type='festival', city=15, turns_left=7)])
        self.state['players'][0]['money'] = 250  # Less cash, but more property.
        self.game.publish_news(0, 'relief')
        self.assertEqual([p['money'] for p in self.state['players']], [250, 330])

    def test_varied_copy_and_bounded_tcp_snapshot(self):
        headlines = set()
        for _ in range(12):
            self.game.publish_news(0, 'festival')
            headlines.add(self.state['news']['headline'].split(': ', 1)[1])
        self.assertGreaterEqual(len(headlines), 3)
        # A late game accumulates city reports, stock histories and visual outcomes.
        self.game.random_city = lambda: self.game.rng.choice([i for i, t in enumerate(BOARD) if t['kind'] == 'city'])
        for turn in range(160):
            self.state['turn_count'] = turn
            self.game.expire_events()
            self.game.publish_news(0, NEWS_EFFECTS[turn % len(NEWS_EFFECTS)][2])
            snapshot = self.game.snapshot()
            frame = encode(dict(type='state', state=snapshot))
            self.assertLess(len(frame), 65536)
            self.assertEqual(JsonLines().feed(frame)[0]['state'], snapshot)


if __name__ == '__main__':
    unittest.main()
