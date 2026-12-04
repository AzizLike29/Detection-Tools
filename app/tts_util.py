import sys
import time
from pathlib import Path
from threading import Thread

import pygame
from gtts import gTTS

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared_state import RUNTIME_DIR

speaking = False
_pygame_ready = False


def _cleanup_stale_tts():
    """Hapus sisa file TTS lama di runtime/"""
    for stale_path in RUNTIME_DIR.glob("_tts*.mp3"):
        try:
            stale_path.unlink(missing_ok=True)
        except OSError:
            pass


def _ensure_mixer():
    """Inisialisasi pygame mixer sekali saja"""
    global _pygame_ready
    if not _pygame_ready:
        pygame.mixer.init()
        _pygame_ready = True


def ucap(text):
    """Ucapkan teks Indonesia lewat TTS di thread terpisah"""
    global speaking
    if speaking:
        return
    speaking = True

    def speak_worker():
        global speaking
        _ensure_mixer()
        audio_path = RUNTIME_DIR / f"_tts_{time.time_ns()}.mp3"
        try:
            gTTS(text, lang="id").save(str(audio_path))
            pygame.mixer.music.stop()
            pygame.mixer.music.load(str(audio_path))
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                time.sleep(0.05)
            pygame.mixer.music.unload()
            print(f"TTS ok {text}")
        except Exception as error:
            print(f"TTS error {error}")
        finally:
            speaking = False
            try:
                audio_path.unlink(missing_ok=True)
            except OSError:
                pass

    Thread(target=speak_worker, daemon=True).start()


# Bersihkan sisa TTS saat modul dimuat
_cleanup_stale_tts()
