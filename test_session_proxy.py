"""Automated tests for Lecture 07 — Client-Centric Session Proxy (V_read / V_write)."""

import unittest

from session_proxy import SessionProxy
from store import vector_ge


class TestLecture07(unittest.TestCase):
    def test_read_your_writes_stalls_and_recovers_stale_replica(self) -> None:
        proxy = SessionProxy()
        proxy.write("sess-1", "cart", ["item-1"], target="S1")
        # S2 has not received async gossip yet -> vector [0,0,0] < V_write [1,0,0]
        res = proxy.read("sess-1", "cart", target="S2")
        self.assertTrue(res["stalled"])
        self.assertIn("Read-Your-Writes", res["enforced"])
        self.assertEqual(res["value"], ["item-1"])
        self.assertEqual(res["fetched_ops"], ["S1#1"])
        self.assertTrue(vector_ge(proxy.stores["S2"].vector, res["v_write"]))

    def test_monotonic_reads_prevents_time_travel_on_stale_replica(self) -> None:
        proxy = SessionProxy()
        # External client writes on S2
        proxy.write("writer", "doc", "rev-2", target="S2")
        # Reader observes rev-2 on S2 -> V_read advances to [0,1,0]
        r1 = proxy.read("reader", "doc", target="S2")
        self.assertFalse(r1["stalled"])
        self.assertEqual(r1["value"], "rev-2")

        # Reader switches to stale S3 ([0,0,0]) -> proxy must enforce Monotonic Reads
        r2 = proxy.read("reader", "doc", target="S3")
        self.assertTrue(r2["stalled"])
        self.assertIn("Monotonic-Reads", r2["enforced"])
        self.assertEqual(r2["value"], "rev-2")
        self.assertEqual(r2["fetched_ops"], ["S2#1"])

    def test_multi_origin_write_set_recovery(self) -> None:
        proxy = SessionProxy()
        proxy.write("c1", "k1", "from-s1", target="S1")
        proxy.write("c1", "k2", "from-s2", target="S2")
        # Switch to S3 -> needs BOTH S1#1 and S2#1
        res = proxy.read("c1", "k1", target="S3")
        self.assertTrue(res["stalled"])
        self.assertEqual(set(res["fetched_ops"]), {"S1#1", "S2#1"})
        self.assertEqual(proxy.stores["S3"].read_local("k1"), "from-s1")
        self.assertEqual(proxy.stores["S3"].read_local("k2"), "from-s2")
        self.assertEqual(res["v_read"], {"S1": 1, "S2": 1, "S3": 0})


if __name__ == "__main__":
    unittest.main(verbosity=2)

