# utils/capture/loopback.py
#
# 16.11.2026 (2.0): שמע המשחק במחשב - WASAPI loopback (מה שיוצא לרמקולים) דרך pyaudiowpatch. ל-ffmpeg אין קלט wasapi,
# אז ה-PCM נשלח אליו בחיבור TCP מקומי: ffmpeg מאזין (-i tcp://127.0.0.1:<port>?listen=1) והשולח כאן מתחבר.
#
# מלכודת: WASAPI loopback לא מוסר כלום בזמן שקט. בלי תיקון, השמע "מתקצר" ונבלע מול הווידאו (פער שגדל עם כל הפסקה במשחק).
# PcmPacer קובע כמה בייטים *היו צריכים* לצאת לפי השעון, ומשלים שקט (אפסים) כשהתור ריק - הזרם נשאר צמוד לזמן אמת.
#
# 17.11.2026 (2.0.1), מהבדיקה המעמיקה:
#   - connected: אירוע שנדלק כשהחיבור ל-ffmpeg קם. המנוע מחכה לו, ולא מכריז "מקליט" על ffmpeg שעוד מחכה לשמע.
#   - ה-loopback נפתח במספר הערוצים של ההתקן עצמו (5.1 / 7.1 באוזניות סראונד ובמקלטי HDMI לא נפתחים כסטריאו),
#     וההמרה לסטריאו נעשית כאן (to_stereo). ffmpeg ממשיך לקבל סטריאו.
#   - אחרי החיבור ה-timeout של השליחה ארוך: ffmpeg שעדיין פותח מצלמה לא קורא את השמע כמה שניות, ו-2 שניות קטעו את
#     שמע המשחק לכל ההקלטה.
#
# 28.12.2026: אוזניות שנותקו או התקן השמעה שהוחלף באמצע - קודם ההקלטה המשיכה עם שקט עד הסוף. בודקים כל שנייה מה התקן ברירת
# המחדל (default_device_id), ועוברים להתקן החדש. ffmpeg ממשיך לקבל את אותו פורמט (convert), והשקט שבין לבין מושלם ע"י PcmPacer.
import collections
import ctypes
import os
import socket
import threading
import time
from typing import Any, Callable, Deque, Optional

SAMPLE_BYTES = 2           # s16le
TICK_SECONDS = 0.01
CONNECT_TIMEOUT_SECONDS = 10.0
SEND_TIMEOUT_SECONDS = 30.0
MAX_LEAD_SECONDS = 60.0
DEVICE_CHECK_SECONDS = 1.0
DEVICE_LOST = "התקן השמע נותק באמצע ההקלטה, ומאז אין בה שמע משחק"


class PcmPacer:
    """מקבל חתיכות PCM כשהן מגיעות (push), ומוציא בדיוק את מה שהשעון דורש (pull): מהתור, ושקט כשהוא ריק.
    יותר מדי בתור (מעל max_lag_seconds) - הישן נזרק, כדי שהשמע לא ייגרר מאחור."""

    def __init__(self, rate: int, channels: int, max_lag_seconds: float = 0.5, clock: Callable[[], float] = time.monotonic):
        self.frame_bytes = SAMPLE_BYTES * channels
        self.bytes_per_second = rate * self.frame_bytes
        self.max_lag_bytes = int(max_lag_seconds * self.bytes_per_second) // self.frame_bytes * self.frame_bytes
        self._clock = clock
        self._start: Optional[float] = None
        self._sent = 0
        self._queue: Deque[bytes] = collections.deque()
        self._queued = 0
        self._lock = threading.Lock()

    def push(self, data: bytes) -> None:
        with self._lock:
            self._queue.append(data)
            self._queued += len(data)
            while self._queued > self.max_lag_bytes and len(self._queue) > 1:
                self._queued -= len(self._queue.popleft())

    def clear(self) -> None:
        """זורק את מה שבתור ומתחיל את השעון מחדש."""
        with self._lock:
            self._queue.clear()
            self._queued = 0
        self._start, self._sent = None, 0

    def pull(self) -> bytes:
        now = self._clock()
        if self._start is None:
            self._start = now
        due = int((now - self._start) * self.bytes_per_second) // self.frame_bytes * self.frame_bytes - self._sent
        if due <= 0:
            return b""
        out = bytearray()
        with self._lock:
            while self._queue and len(out) < due:
                chunk = self._queue.popleft()
                take = due - len(out)
                out += chunk[:take]
                if len(chunk) > take:
                    self._queue.appendleft(chunk[take:])
                self._queued -= min(len(chunk), take)
        if len(out) < due:
            out += bytes(due - len(out))      # שקט
        self._sent += len(out)
        return bytes(out)


def to_stereo(data: bytes, channels: int) -> bytes:
    """s16le עם channels ערוצים (סדר WASAPI: FL FR FC LFE BL BR SL SR) -> סטריאו. המרכז (דיבור) והאחוריים נכנסים לשני
    הצדדים ב-0.7, ה-LFE נזרק. סטריאו ומונו חוזרים כמו שהם."""
    if channels <= 2:
        return data
    import numpy as np
    frames = np.frombuffer(data[:len(data) // (SAMPLE_BYTES * channels) * SAMPLE_BYTES * channels], dtype="<i2").reshape(-1, channels).astype(np.float32)
    left, right = frames[:, 0].copy(), frames[:, 1].copy()
    if channels >= 3:
        left += 0.7 * frames[:, 2]
        right += 0.7 * frames[:, 2]
    for index in range(4, channels):             # אחוריים וצדדיים: זוגי = שמאל, אי-זוגי = ימין
        if index % 2 == 0:
            left += 0.7 * frames[:, index]
        else:
            right += 0.7 * frames[:, index]
    return np.clip(np.stack([left, right], axis=1), -32768, 32767).astype("<i2").tobytes()


def convert(data: bytes, channels: int, rate: int, out_channels: int, out_rate: int) -> bytes:
    """PCM של התקן אחד בפורמט שההקלטה התחילה בו (התקן חדש יכול להיות 44.1kHz, מונו או סראונד)."""
    data = to_stereo(data, channels)
    channels = min(channels, 2)
    if channels == out_channels and rate == out_rate:
        return data
    import numpy as np
    frames = np.frombuffer(data[:len(data) // (SAMPLE_BYTES * channels) * SAMPLE_BYTES * channels], dtype="<i2").reshape(-1, channels)
    if channels != out_channels:
        frames = np.repeat(frames, 2, axis=1) if out_channels == 2 else frames.mean(axis=1, keepdims=True)
    if rate != out_rate and len(frames):
        at = np.arange(int(round(len(frames) * out_rate / rate))) * rate / out_rate
        frames = np.stack([np.interp(at, np.arange(len(frames)), frames[:, c]) for c in range(out_channels)], axis=1)
    return np.clip(np.rint(frames), -32768, 32767).astype("<i2").tobytes()


def default_device_id() -> Optional[str]:
    """המזהה של התקן ההשמעה שהוא ברירת המחדל עכשיו, או None. ישר מ-Windows (IMMDeviceEnumerator): PortAudio קורא את רשימת
    ההתקנים פעם אחת כשהוא עולה, ולא רואה החלפה."""
    if os.name != "nt":
        return None

    class GUID(ctypes.Structure):
        _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]

    def method(obj, index, *argtypes):
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(table[index])

    ole = ctypes.OleDLL("ole32")
    enumerator, device, text = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    clsid, iid = GUID(), GUID()
    started = False
    try:
        try:
            ole.CoInitializeEx(None, 0)
            started = True
        except OSError:
            pass                                 # ה-thread כבר מאותחל אחרת (PortAudio) - אפשר להמשיך
        ole.CLSIDFromString("{BCDE0395-E52F-467C-8E3D-C4579291692E}", ctypes.byref(clsid))
        ole.CLSIDFromString("{A95664D2-9614-4F35-A746-DE8DB63617E6}", ctypes.byref(iid))
        ole.CoCreateInstance(ctypes.byref(clsid), None, 23, ctypes.byref(iid), ctypes.byref(enumerator))
        if method(enumerator, 4, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)(enumerator, 0, 0, ctypes.byref(device)):
            return None                          # אין התקן השמעה
        if method(device, 5, ctypes.c_void_p)(device, ctypes.byref(text)):
            return None
        return ctypes.wstring_at(text.value) if text.value else None
    except (OSError, ValueError):
        return None
    finally:
        if text.value:
            ctypes.WinDLL("ole32").CoTaskMemFree(text)
        for obj in (device, enumerator):
            if obj.value:
                method(obj, 2)(obj)              # Release
        if started:
            ctypes.WinDLL("ole32").CoUninitialize()


def available() -> bool:
    try:
        import pyaudiowpatch  # noqa: F401
        return True
    except Exception:
        return False


def default_format() -> Optional[tuple]:
    """(rate, channels) של ה-loopback של התקן ההשמעה הנוכחי, או None כשאין."""
    try:
        import pyaudiowpatch as pa
        audio = pa.PyAudio()
        try:
            device = audio.get_default_wasapi_loopback()
            return int(device["defaultSampleRate"]), max(1, min(2, int(device["maxInputChannels"])))
        finally:
            audio.terminate()
    except Exception:
        return None


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class LoopbackSender:
    """thread אחד: פותח את ה-loopback, מתחבר ל-ffmpeg ושולח PCM צמוד לשעון עד stop(). שגיאה - נשמרת ב-error."""

    def __init__(self, port: int, rate: int, channels: int):
        self.port, self.rate, self.channels = port, rate, channels
        self.start_mono = 0.0     # רגע ההתחלה המשותף של ההקלטה (time.monotonic()); 0 = בלי יישור
        self.error: Optional[str] = None
        self.connected = threading.Event()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="clipforge-loopback", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def _connect(self) -> Optional[socket.socket]:
        deadline = time.monotonic() + CONNECT_TIMEOUT_SECONDS
        while not self._stop.is_set() and time.monotonic() < deadline:
            try:
                return socket.create_connection(("127.0.0.1", self.port), timeout=2)
            except OSError:
                time.sleep(0.1)   # ffmpeg עוד לא מאזין
        return None

    def _open(self, pa: Any, pacer: PcmPacer) -> tuple:
        """(PyAudio, stream) על התקן ברירת המחדל של עכשיו. PyAudio חדש בכל פעם - כך הוא קורא מחדש את רשימת ההתקנים."""
        audio = pa.PyAudio()
        try:
            device = audio.get_default_wasapi_loopback()
            channels = max(1, int(device.get("maxInputChannels") or self.channels))   # סראונד נפתח כמו שהוא
            rate = int(device.get("defaultSampleRate") or self.rate)

            def on_audio(data, frame_count, time_info, status):
                pacer.push(convert(data, channels, rate, self.channels, self.rate))
                return (None, pa.paContinue)

            stream = audio.open(format=pa.paInt16, channels=channels, rate=rate, input=True,
                                input_device_index=device["index"], frames_per_buffer=int(rate * TICK_SECONDS),
                                stream_callback=on_audio)
            return audio, stream
        except BaseException:
            audio.terminate()
            raise

    @staticmethod
    def _close(audio: Any, stream: Any) -> None:
        for closer in (lambda: stream and stream.stop_stream(), lambda: stream and stream.close(), lambda: audio and audio.terminate()):
            try:
                closer()
            except Exception:
                pass

    @staticmethod
    def _alive(stream: Any) -> bool:
        try:
            return bool(stream.is_active())
        except Exception:
            return False

    def _run(self) -> None:
        try:
            import pyaudiowpatch as pa
        except Exception as e:
            self.error = f"pyaudiowpatch לא זמין: {e}"
            return
        pacer = PcmPacer(self.rate, self.channels)
        audio = stream = conn = None
        try:
            device_id = default_device_id()
            audio, stream = self._open(pa, pacer)
            conn = self._connect()
            if conn is None:
                self.error = "ffmpeg לא קיבל את חיבור השמע"
                return
            conn.settimeout(SEND_TIMEOUT_SECONDS)
            if self.start_mono:
                # 17.11.2026: הזרם מתחיל ברגע ההתחלה המשותף. שקט באורך הזמן שעבר מאז (ffmpeg נפתח, התחברנו), ומה שנאסף
                # לפני החיבור נזרק - כך הדגימה הראשונה של השמע האמיתי יושבת בדיוק בזמן שבו היא הוקלטה.
                pacer.clear()
                lead = min(MAX_LEAD_SECONDS, max(0.0, time.monotonic() - self.start_mono))
                conn.sendall(bytes(int(lead * self.rate) * pacer.frame_bytes))
            self.connected.set()
            next_check = time.monotonic() + DEVICE_CHECK_SECONDS
            while not self._stop.is_set():
                chunk = pacer.pull()
                if chunk:
                    conn.sendall(chunk)
                if time.monotonic() >= next_check:
                    now_id = default_device_id()
                    if (now_id and now_id != device_id) or not self._alive(stream):
                        self._close(audio, stream)
                        audio = stream = None
                        try:
                            audio, stream = self._open(pa, pacer)
                            device_id, self.error = now_id, None
                        except Exception:        # אין כרגע התקן השמעה: שקט, ומנסים שוב בעוד שנייה
                            self.error = DEVICE_LOST
                    next_check = time.monotonic() + DEVICE_CHECK_SECONDS
                time.sleep(TICK_SECONDS)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass   # ffmpeg סגר את הקלט - סוף רגיל של ההקלטה, לא שגיאה
        except OSError as e:
            if not self._stop.is_set():
                self.error = f"שמע המשחק נקטע: {e}"
        except Exception as e:
            self.error = f"שמע המשחק: {e}"
        finally:
            self._close(audio, stream)
            if conn is not None:
                conn.close()
