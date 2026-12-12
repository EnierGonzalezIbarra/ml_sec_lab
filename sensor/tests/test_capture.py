"""Tests de unidad para sensor/src/capture.py (AG4-T1).

Mockean nfstream para no requerir pcap real.
"""
import unittest
from unittest.mock import MagicMock, patch


class TestCapture(unittest.TestCase):
    def test_extract_flows_mapea_campos(self):
        import sys, types
        sys.path.insert(0, "sensor/src")
        # Mockear nfstream
        nf_mod = types.ModuleType("nfstream")
        class Flow:
            src_ip="1.2.3.4"; dst_ip="5.6.7.8"; src_port=1234; dst_port=80
            protocol=6; start_time=1.0; end_time=2.0; duration=1.0
            src_bytes=100; dst_bytes=200; src_packets=5; dst_packets=4
            src_tcp_flags=2; dst_tcp_flags=18
            src_window_size=65535; dst_window_size=65535
            src_ttl=64; dst_ttl=64; src_tos=0; dst_tos=0
            forward_status=0
            src_to_dst_avg_bytes=1e6; dst_to_src_avg_bytes=2e6
            src_to_dst_avg_packets=1e6; dst_to_src_avg_packets=1e6
            avg_rtt=1e6; std_rtt=1e5; max_rtt=2e6; min_rtt=5e5
            src_idle_time=1e6; dst_idle_time=1e6
            src_active_time=1e6; dst_active_time=1e6
            src_to_dst_avg_duration=0.1; dst_to_src_avg_duration=0.1
            src_to_dst_min_duration=0.05; dst_to_src_min_duration=0.05
            src_to_dst_max_duration=0.2; dst_to_src_max_duration=0.2
            src_to_dst_avg_piat=1e5; dst_to_src_avg_piat=1e5
            src_to_dst_std_piat=1e4; dst_to_src_std_piat=1e4
            src_to_dst_min_piat=1e4; dst_to_src_min_piat=1e4
            src_to_dst_max_piat=2e5; dst_to_src_max_piat=2e5
            tcp_handshake_duration=5e5
        class Streamer:
            def __iter__(self):
                yield Flow()
        nf_mod.NFStreamer = lambda **kw: Streamer()
        sys.modules["nfstream"] = nf_mod

        from capture import extract_flows
        flows = extract_flows("fake.pcap")
        self.assertEqual(len(flows), 1)
        f = flows[0]
        self.assertEqual(f["src_ip"], "1.2.3.4")
        self.assertEqual(f["dst_port"], 80)
        self.assertEqual(f["protocol"], 6)
        self.assertAlmostEqual(f["duration"], 1.0)

    def test_eliminar_identificadores(self):
        """preprocess elimina IPs y puertos (no son features)."""
        import sys, types
        sys.path.insert(0, "sensor/src")
        from preprocess import preprocess
        rows = [{"src_ip": "1.2.3.4", "dst_ip": "5.6.7.8", "src_port": 1234,
                 "dst_port": 80, "duration": 1.0, "src_bytes": 100}]
        out = preprocess(rows)
        self.assertNotIn("src_ip", out[0])
        self.assertNotIn("dst_ip", out[0])
        self.assertNotIn("src_port", out[0])
        self.assertNotIn("dst_port", out[0])
        self.assertEqual(out[0]["duration"], 1.0)
        self.assertEqual(out[0]["src_bytes"], 100)

    def test_hash_estable(self):
        import sys
        sys.path.insert(0, "sensor/src")
        from preprocess import hash_features
        rows = [{"duration": 1.0, "src_bytes": 100},
                {"duration": 2.0, "src_bytes": 200}]
        h1 = hash_features(rows)
        h2 = hash_features(rows)
        self.assertEqual(h1, h2)  # determinista
        self.assertTrue(len(h1) == 64)  # sha256 hex


if __name__ == "__main__":
    unittest.main()

