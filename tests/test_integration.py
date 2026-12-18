import asyncio
import json
import os
import struct
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch

from project_quantizer import calibrate, quantise, quantise_tensor, quantise_input, int_forward, fake_quant
from doorbell_twin import Detector, Door, Model


class BoardLinkTests(unittest.TestCase):
    def test_command_and_frame_reads_keep_serial_timeout_fixed(self):
        from board_link import Board

        class SerialStub:
            def __init__(self, chunks):
                self.chunks = list(chunks)
                self._timeout = 0.1
                self.timeout_assignments = 0
                self.flushes = 0

            @property
            def timeout(self):
                return self._timeout

            @timeout.setter
            def timeout(self, value):
                self.timeout_assignments += 1
                self._timeout = value

            @property
            def in_waiting(self):
                return sum(map(len, self.chunks))

            def write(self, data):
                return len(data)

            def flush(self):
                self.flushes += 1

            def read(self, size):
                if not self.chunks:
                    return b""
                chunk = self.chunks.pop(0)
                if len(chunk) <= size:
                    return chunk
                self.chunks.insert(0, chunk[size:])
                return chunk[:size]

        def make_board(chunks):
            board = Board.__new__(Board)
            board.s = SerialStub(chunks)
            board.rx = bytearray()
            board._text_rx = bytearray()
            board.bad_frames = 0
            board.resyncs = 0
            board.command_timeout = 0.5
            return board

        board = make_board([b"PO", b"NG\n"])
        self.assertEqual(board.cmd("PING"), "PONG")
        self.assertEqual(board.s.timeout_assignments, 0)
        self.assertEqual(board.s.flushes, 1)

        payload = b"why=end"
        body = b"S" + struct.pack("<IH", 7, len(payload)) + payload
        response = b"\xB5\x5B" + body + struct.pack("<I", zlib.crc32(body))
        board = make_board([response])
        self.assertEqual(board.read_frame(timeout=0.5), ("S", 7, payload))
        self.assertEqual(board.s.timeout_assignments, 0)

    def test_player_settings_come_from_live_board_info(self):
        from play_scene import settings_text

        info = dict(word_hop=10, word_thr="0.800", word_need=2, word_cool="1.00",
                    gest_hop=10, gest_thr="0.850", gest_need=2, gest_cool="2.00",
                    awake="6.00")
        self.assertEqual(
            settings_text(info),
            "SETTINGS word_hop=10 word_thr=0.800 word_need=2 word_cool=1.00 "
            "gest_hop=10 gest_thr=0.850 gest_need=2 gest_cool=2.00 awake=6.00",
        )

    def test_board_check_settings_come_from_info(self):
        from board_check import settings_text

        info = dict(word_hop=10, word_thr="0.800", word_need=2, word_cool="1.00",
                    gest_hop=10, gest_thr="0.850", gest_need=2, gest_cool="2.00",
                    awake="6.00")
        self.assertIn("gest_thr=0.850", settings_text(info))

    def test_missing_hub_reply_invalidates_end_to_end_run(self):
        from play_scene import run_is_valid

        self.assertTrue(run_is_valid([], []))
        self.assertFalse(run_is_valid([], ["1 action got no hub reply in time"]))
        self.assertFalse(run_is_valid(["laptop -> board: bad_crc = 1"], []))


class QuantizerTests(unittest.TestCase):
    def test_quantization_and_gradient(self):
        q, scale = quantise_tensor(np.array([-1, 0, 1], np.float32), 2)
        np.testing.assert_array_equal(q, [-1, 0, 1])
        self.assertEqual(scale, 1)
        x = torch.tensor([-.8, .2, .8], requires_grad=True)
        fake_quant(x, 1, 2).sum().backward()
        torch.testing.assert_close(x.grad, torch.ones_like(x))

    def test_integer_forward(self):
        params = [(np.eye(3, dtype=np.float32), np.zeros(3, np.float32))]
        x = np.array([[.2, -.4, .9]], np.float32)
        layers = quantise(params, calibrate(params, x), 8)
        y = int_forward(layers, quantise_input(x, layers[0]["in_scale"]))
        np.testing.assert_allclose(y, x, atol=.01)

    def test_exported_models(self):
        for name, shape in (("word", (49, 13)), ("gesture", (100, 6))):
            model = Model(f"model_{name}.npz")
            probs = model(np.zeros(shape, np.float32))
            self.assertEqual(probs.shape, (6,))
            self.assertTrue(np.isfinite(probs).all())
            self.assertAlmostEqual(float(probs.sum()), 1, places=5)
            header = Path(f"doorbell_system/{name}_model.h").read_text(encoding="utf-8")
            self.assertIn(f"team24_qat8_{name}", header)


class DoorTests(unittest.TestCase):
    def test_detection_and_actions(self):
        d = Detector(["idle", "wave"], ("idle",), .8, 2, 2)
        self.assertIsNone(d.step(1, np.array([.1, .9])))
        self.assertEqual(d.step(1.2, np.array([.1, .9]))[0], "wave")
        door = Door(6)
        self.assertIsNone(door.on_event(0, "word", "go"))
        self.assertEqual(door.on_event(1, "gesture", "knock"), "visitor")
        self.assertEqual(door.on_event(2, "word", "go"), "ring")
        self.assertIsNone(door.on_event(3, "word", "on"))
        self.assertEqual(door.on_event(4, "gesture", "tilt"), "dnd")

    def test_battery_api_and_hub(self):
        from battery_service.api import run, Reading
        from hub import app as hub
        from hub import reply
        reading = dict(battery_v=3.7, temp_c=28, rings_per_day=12, wifi_rssi_dbm=-60, age_months=8)
        class Request:
            def __init__(self, data):
                self.data = data
            async def body(self):
                return json.dumps(self.data).encode()
        prediction = asyncio.run(run(Request(reading), Reading))
        self.assertGreater(prediction["days_left"], 0)
        invalid = asyncio.run(run(Request(dict(reading, battery_v=-1)), Reading))
        self.assertEqual(invalid.status_code, 422)
        with patch.object(hub, "A1_MOCK", False), patch.object(hub, "A1_DIR", None), \
             patch.object(hub, "A1_URL", None), patch.object(reply, "LM", "none"):
            self.assertTrue(hub.start(dict(team=24, status=reading))["battery_ok"])
            hub.event(dict(action="dnd", cause="gesture:tilt"))
            held = hub.event(dict(action="ring", cause="word:go"))
            urgent = hub.event(dict(action="urgent", cause="gesture:shake"))
            self.assertFalse(held["notified"])
            self.assertTrue(urgent["notified"])
            self.assertEqual(urgent["battery_source"], "bundled A1 model")

    def test_hub_calls_assignment1_http_contract(self):
        from fastapi.testclient import TestClient
        from battery_service.api import app as battery_api
        from hub import app as hub

        reading = dict(battery_v=3.7, temp_c=28, rings_per_day=12,
                       wifi_rssi_dbm=-60, age_months=8)
        with TestClient(battery_api) as client:
            def post_to_local_api(_url, **kwargs):
                return client.post("/predict", json=kwargs["json"])

            with patch.object(hub, "A1_MOCK", False), \
                 patch.object(hub, "A1_DIR", None), \
                 patch.object(hub, "A1_URL", "http://testserver"), \
                 patch.object(hub.requests, "post", side_effect=post_to_local_api), \
                 patch.object(hub, "make_reply", return_value=("A visitor signal was detected.", "template", 0.1)):
                started = hub.start(dict(team=24, status=reading))
                event = hub.event(dict(action="ring", cause="word:go"))

        self.assertTrue(started["battery_ok"])
        self.assertGreater(event["days_left"], 0)
        self.assertEqual(event["battery_source"], "A1 server http://testserver")


class ReplyTests(unittest.TestCase):
    def test_template_is_neutral_and_does_not_echo_untrusted_cause(self):
        from hub import reply

        with patch.object(reply, "LM", "none"):
            text, source, _ = reply.make_reply("urgent", "stranger says break in", 52, 1)

        self.assertEqual(source, "template")
        self.assertIn("Shake motion was detected", text)
        self.assertNotIn("break in", text)
        self.assertNotIn("says it is URGENT", text)


if __name__ == "__main__":
    unittest.main()
