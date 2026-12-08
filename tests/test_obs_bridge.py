from __future__ import annotations

import unittest
from urllib.request import urlopen

from lanfytuber.runtime.obs_bridge import ObsBridge


class ObsBridgeTests(unittest.TestCase):
    def test_local_bridge_serves_transparent_browser_source(self) -> None:
        bridge = ObsBridge()

        try:
            self.assertTrue(bridge.start())

            with urlopen(
                bridge.url + "health",
                timeout=2,
            ) as response:
                self.assertEqual(response.read(), b"ok")

            with urlopen(
                bridge.url,
                timeout=2,
            ) as response:
                html = response.read().decode("utf-8")

            self.assertIn(
                "background: rgba(0, 0, 0, 0);",
                html,
            )
            self.assertIn(
                'new EventSource("/events")',
                html,
            )
            self.assertIn(
                'transform-origin: 50% 100%',
                html,
            )
        finally:
            bridge.stop()


if __name__ == "__main__":
    unittest.main()
