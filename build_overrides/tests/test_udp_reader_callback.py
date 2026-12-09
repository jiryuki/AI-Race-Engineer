import socket
import threading
import unittest

from telemetry.udp_reader import UDPReader


class UDPReaderCallbackTests(unittest.TestCase):
    def test_callback_receives_each_datagram(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        event = threading.Event()
        received = []

        def callback(payload, address, received_at):
            received.append((payload, address, received_at))
            event.set()

        reader = UDPReader("127.0.0.1", port, capture_enabled=False, on_packet=callback)
        reader.start()
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                sender.sendto(b"test-packet", ("127.0.0.1", port))
            self.assertTrue(event.wait(2.0), "UDP callback was not invoked")
            self.assertEqual(received[0][0], b"test-packet")
            self.assertEqual(received[0][1][0], "127.0.0.1")
            self.assertGreater(received[0][2], 0)
        finally:
            reader.stop()

    def test_callback_exception_does_not_stop_listener(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        event = threading.Event()

        def callback(_payload, _address, _received_at):
            event.set()
            raise RuntimeError("test callback failure")

        reader = UDPReader("127.0.0.1", port, capture_enabled=False, on_packet=callback)
        reader.start()
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                sender.sendto(b"first", ("127.0.0.1", port))
                sender.sendto(b"second", ("127.0.0.1", port))
            self.assertTrue(event.wait(2.0))
            self.assertTrue(reader._thread.is_alive())
        finally:
            reader.stop()


if __name__ == "__main__":
    unittest.main()
