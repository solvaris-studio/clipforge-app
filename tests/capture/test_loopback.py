# tests/capture/test_loopback.py
#
# utils/capture/loopback.py: PcmPacer - שמע המשחק נשאר צמוד לשעון גם כש-WASAPI לא מוסר כלום בזמן שקט. שעון מדומה.
from utils.capture.loopback import PcmPacer


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_silence_is_padded_so_audio_keeps_pace_with_the_clock():
    clock = Clock()
    pacer = PcmPacer(rate=1000, channels=2, clock=clock)     # 4000 בייט לשנייה
    assert pacer.pull() == b""                               # רגע ההתחלה
    clock.now += 0.5
    out = pacer.pull()
    assert out == bytes(2000)                                # חצי שנייה של שקט, בלי שום PCM מ-WASAPI


def test_real_audio_is_sent_first_and_the_rest_of_the_tick_is_silence():
    clock = Clock()
    pacer = PcmPacer(rate=1000, channels=2, clock=clock)
    pacer.pull()
    pacer.push(b"\x01" * 400)
    clock.now += 0.25                                        # 1000 בייט "בזמן"
    out = pacer.pull()
    assert out[:400] == b"\x01" * 400 and out[400:] == bytes(600)


def test_audio_beyond_the_tick_waits_for_the_next_one():
    clock = Clock()
    pacer = PcmPacer(rate=1000, channels=2, clock=clock)
    pacer.pull()
    pacer.push(b"\x02" * 3000)
    clock.now += 0.5
    assert pacer.pull() == b"\x02" * 2000
    clock.now += 0.25
    assert pacer.pull() == b"\x02" * 1000


def test_a_backlog_is_trimmed_instead_of_drifting_behind():
    pacer = PcmPacer(rate=1000, channels=2, max_lag_seconds=0.5, clock=Clock())
    for _ in range(10):
        pacer.push(b"\x03" * 1000)
    assert pacer._queued <= 2000


def test_output_never_splits_a_frame():
    clock = Clock()
    pacer = PcmPacer(rate=1000, channels=2, clock=clock)
    pacer.pull()
    clock.now += 0.0013                                      # 5.2 בייט - נחתך ל-4 (פריים שלם)
    assert len(pacer.pull()) % 4 == 0



def test_surround_is_folded_to_stereo_with_the_centre_in_both_sides():
    import struct

    from utils.capture import loopback
    frame = struct.pack("<6h", 1000, 2000, 500, 9999, 100, 200)        # FL FR FC LFE BL BR
    left, right = struct.unpack("<2h", loopback.to_stereo(frame, 6))
    assert (left, right) == (1420, 2490)                               # FL + 0.7*FC + 0.7*BL ; ה-LFE נזרק
    assert loopback.to_stereo(b"\x01\x02\x03\x04", 2) == b"\x01\x02\x03\x04"
    loud = struct.pack("<6h", 32000, 32000, 32000, 0, 32000, 32000)
    assert struct.unpack("<2h", loopback.to_stereo(loud, 6)) == (32767, 32767)      # בלי גלישה
    assert len(loopback.to_stereo(frame * 3 + b"\x00\x01", 6)) == 12   # שארית של פריים חלקי נזרקת


def test_the_sender_says_when_it_is_connected():
    from utils.capture import loopback
    sender = loopback.LoopbackSender(1, 48000, 2)
    assert not sender.connected.is_set() and sender.error is None


def test_clearing_the_pacer_drops_what_was_queued_and_restarts_its_clock():
    from utils.capture import loopback
    clock = Clock()
    pacer = loopback.PcmPacer(48000, 2, clock=clock)
    pacer.push(b"\x01" * 4000)
    pacer.pull()
    clock.now += 0.5
    pacer.clear()
    assert pacer.pull() == b""                                   # השעון התחיל מחדש: עוד לא עבר זמן
    clock.now += 0.01
    assert pacer.pull() == bytes(1920)                           # 10ms של שקט - מה שהיה בתור נזרק


def test_a_new_device_is_converted_to_the_format_the_recording_started_with():
    import struct

    from utils.capture import loopback
    assert loopback.convert(b"\x01\x02\x03\x04", 2, 48000, 2, 48000) == b"\x01\x02\x03\x04"
    assert struct.unpack("<4h", loopback.convert(struct.pack("<2h", 10, 20), 1, 48000, 2, 48000)) == (10, 10, 20, 20)
    second = struct.pack("<2h", 700, -700) * 44100
    out = loopback.convert(second, 2, 44100, 2, 48000)
    assert len(out) == 48000 * 4 and struct.unpack("<2h", out[:4]) == (700, -700) == struct.unpack("<2h", out[-4:])


class _FakePyAudio:
    """שני התקנים: "a" (48kHz) ו-"b" (44.1kHz). כל התקן שולח ערך אחד קבוע."""
    default, opened, broken = "a", [], False
    paInt16, paContinue = 8, 0

    class PyAudio:
        def get_default_wasapi_loopback(self):
            if _FakePyAudio.broken:
                raise OSError("no device")
            return {"index": 1, "maxInputChannels": 2, "defaultSampleRate": 48000 if _FakePyAudio.default == "a" else 44100}

        def open(self, rate, stream_callback, **kwargs):
            import struct
            import threading
            name = _FakePyAudio.default
            _FakePyAudio.opened.append((name, rate))
            stop = threading.Event()
            sample = struct.pack("<2h", *((1000, 1000) if name == "a" else (2000, 2000))) * (rate // 100)

            def feed():
                while not stop.wait(0.01):
                    stream_callback(sample, 0, None, 0)
            threading.Thread(target=feed, daemon=True).start()

            class Stream:
                def is_active(self):
                    return not stop.is_set()

                def stop_stream(self):
                    stop.set()

                def close(self):
                    stop.set()
            return Stream()

        def terminate(self):
            pass


def test_a_changed_playback_device_keeps_the_game_audio(monkeypatch):
    # קודם: אוזניות שנותקו באמצע = שקט עד סוף ההקלטה, בלי שום הודעה
    import socket
    import struct
    import sys
    import time

    from utils.capture import loopback
    monkeypatch.setitem(sys.modules, "pyaudiowpatch", _FakePyAudio)
    monkeypatch.setattr(_FakePyAudio, "opened", [])
    monkeypatch.setattr(loopback, "default_device_id", lambda: _FakePyAudio.default)
    monkeypatch.setattr(loopback, "DEVICE_CHECK_SECONDS", 0.05)
    with socket.create_server(("127.0.0.1", 0)) as server:
        sender = loopback.LoopbackSender(server.getsockname()[1], 48000, 2)
        sender.start()
        conn, _ = server.accept()
        conn.settimeout(5)

        def hears(value, seconds=10):
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                data = conn.recv(4096)
                if struct.pack("<h", value) in data:
                    return True
            return False

        assert hears(1000)
        monkeypatch.setattr(_FakePyAudio, "broken", True)          # נותק, ועוד אין התקן אחר
        monkeypatch.setattr(_FakePyAudio, "default", "b")
        deadline = time.monotonic() + 10
        while sender.error is None and time.monotonic() < deadline:
            conn.recv(4096)
        assert sender.error == loopback.DEVICE_LOST
        monkeypatch.setattr(_FakePyAudio, "broken", False)
        assert hears(2000) and sender.error is None
        assert _FakePyAudio.opened == [("a", 48000), ("b", 44100)]
        sender.stop()
        conn.close()


def test_windows_tells_which_device_is_the_default():
    import os

    from utils.capture import loopback
    ids = {loopback.default_device_id() for _ in range(20)}       # שוב ושוב: בלי קריסה ובלי דליפה של COM
    assert len(ids) == 1
    found = ids.pop()
    assert found is None or (os.name == "nt" and found.startswith("{"))
