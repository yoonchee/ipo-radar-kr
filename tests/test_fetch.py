"""wait_for_network: the scheduled run waits out a just-woken Mac's missing DNS.

    python3 -m unittest discover tests
"""

import os
import socket
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from ipo_radar import fetch  # noqa: E402


def resolver(failures):
    """Fails *failures* times the way a woken Mac does, then resolves."""
    calls = []

    def resolve(host, port):
        calls.append(host)
        if len(calls) <= failures:
            raise socket.gaierror(8, "nodename nor servname provided, or not known")
        return [("ok",)]
    return resolve, calls


class WaitForNetworkTest(unittest.TestCase):
    def setUp(self):
        self.slept = []

    def wait(self, failures, budget=180.0):
        resolve, calls = resolver(failures)
        waited = fetch.wait_for_network(budget_s=budget, step_s=10.0, resolve=resolve,
                                        sleep=self.slept.append)
        return waited, calls

    def test_online_costs_nothing(self):
        self.assertEqual(self.wait(0), (0.0, ["www.38.co.kr"]))
        self.assertEqual(self.slept, [])

    def test_waits_until_dns_answers(self):
        waited, calls = self.wait(3)
        self.assertEqual(waited, 30.0)
        self.assertEqual(len(calls), 4)

    def test_gives_up_at_the_budget(self):
        # Offline for good: return, and let the first fetch fail loudly.
        waited, calls = self.wait(10 ** 6, budget=60.0)
        self.assertEqual(waited, 60.0)
        self.assertEqual(len(calls), 7)


if __name__ == "__main__":
    unittest.main()
