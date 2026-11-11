"""Integration checks for the local HTTP UI and its existing TCP session."""
import json
import socket
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from test_network import wait_until
from web_app import BrowserGame, make_server


class WebTests(unittest.TestCase):
    def setUp(self):
        self.app = BrowserGame()
        self.server = make_server(self.app)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f'http://127.0.0.1:{self.server.server_port}'

    def tearDown(self):
        self.app.close()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(2)

    def post(self, path, body, token=True):
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['X-Game-Token'] = self.app.token
        request = Request(self.url + path, json.dumps(body).encode(), headers)
        with urlopen(request, timeout=8) as response:
            return json.load(response)

    def test_assets_and_solo_actions(self):
        for path in ('/', '/app.js', '/style.css', '/events.css', '/fx.js', '/fx.css'):
            with urlopen(self.url + path) as response:
                self.assertEqual(response.status, 200)
                self.assertGreater(len(response.read()), 100)
        self.post('/api/start', {'mode': 'solo'})
        self.post('/api/cheat', {'kind': 'move', 'player': 0, 'city': 1})
        self.post('/api/action', {'action': 'buy'})
        self.post('/api/action', {'action': 'build'})
        self.post('/api/cheat', {'kind': 'items', 'player': 0})
        with urlopen(self.url + '/api/state') as response:
            state = json.load(response)['state']
        self.assertEqual(state['owners'][1], 0)
        self.assertEqual(state['levels'][1], 1)
        self.assertEqual(state['players'][0]['passes'], 1)
        self.assertEqual(state['players'][0]['money'], 999999)

    def test_request_token_and_multiplayer_cheat_guard(self):
        with self.assertRaises(HTTPError) as denied:
            self.post('/api/start', {'mode': 'solo'}, token=False)
        self.assertEqual(denied.exception.code, 403)
        denied.exception.close()
        with self.assertRaises(HTTPError) as denied:
            self.post('/api/cheat', {'kind': 'items'})
        self.assertEqual(denied.exception.code, 400)
        denied.exception.close()

    def test_browser_bridge_preserves_tcp_sync(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        guest = BrowserGame()
        try:
            self.post('/api/start', {'mode': 'host', 'port': port})
            self.assertTrue(wait_until(lambda: 'Waiting' in self.app.snapshot()['status']))
            guest.start({'mode': 'join', 'port': port, 'address': '127.0.0.1'})
            self.assertTrue(wait_until(lambda: guest.snapshot()['connected']))
            self.post('/api/action', {'action': 'roll'})
            self.assertTrue(wait_until(lambda: bool(guest.snapshot()['state']['dice'])))
            self.assertTrue(wait_until(lambda: self.app.snapshot()['state'] == guest.snapshot()['state']))
            with self.assertRaises(ValueError):
                guest.command('/api/cheat', {'kind': 'items'})
        finally:
            guest.close()


if __name__ == '__main__':
    unittest.main()
