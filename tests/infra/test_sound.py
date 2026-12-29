# tests/infra/test_sound.py


from utils.shared import sound


def test_beep_thread_calls_winsound_beep_with_given_args(monkeypatch):
    calls = []
    monkeypatch.setattr(sound.winsound, "Beep", lambda freq, duration: calls.append((freq, duration)))

    sound._beep_thread(523, 80)

    assert calls == [(523, 80)]


def test_beep_thread_swallows_exceptions_from_winsound(monkeypatch):
    monkeypatch.setattr(sound.winsound, "Beep", lambda *a: (_ for _ in ()).throw(RuntimeError("no audio device")))

    sound._beep_thread(523, 80)  # לא אמור לזרוק - כשל בהשמעת צליל לא אמור להפיל את הריצה


def test_beep_thread_does_nothing_on_non_windows_platform(monkeypatch):
    monkeypatch.setattr(sound.sys, "platform", "linux")
    calls = []
    monkeypatch.setattr(sound.winsound, "Beep", lambda freq, duration: calls.append((freq, duration)))

    sound._beep_thread(523, 80)

    assert calls == []


def test_play_board_sound_spawns_a_daemon_thread_targeting_beep_thread(monkeypatch):
    started = {}

    class _FakeThread:
        def __init__(self, target, args, daemon):
            started["target"] = target
            started["args"] = args
            started["daemon"] = daemon

        def start(self):
            started["started"] = True

    monkeypatch.setattr(sound.threading, "Thread", _FakeThread)

    sound.play_board_sound(523, 80)

    assert started["target"] is sound._beep_thread
    assert started["args"] == (523, 80)
    assert started["daemon"] is True
    assert started["started"] is True
