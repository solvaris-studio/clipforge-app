# utils/shared/sound.py
import sys
import threading
import winsound

def _beep_thread(freq, duration):
    if sys.platform == "win32":
        try:
            winsound.Beep(freq, duration)
        except Exception:
            pass

def play_board_sound(freq, duration):
    """מנגן צליל ב-Thread נפרד כדי למנוע תקיעה של ה-UI"""
    threading.Thread(target=_beep_thread, args=(freq, duration), daemon=True).start()
