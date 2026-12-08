"""Native, topmost checkpoint dialog. Kept separate from the WebView GUI loop."""
import ctypes
import json
import math
import struct
import sys
import threading
import tkinter as tk
import wave
import winsound
from pathlib import Path


def play_chime():
    from app_paths import data_directory
    path = data_directory() / 'checkpoint.wav'
    path.parent.mkdir(parents=True, exist_ok=True)
    samples = []
    rate = 22050
    for frequency in (660, 880):
        length = int(rate * 0.16)
        for index in range(length):
            envelope = math.sin(math.pi * index / length) ** 2
            samples.append(int(5500 * envelope * math.sin(2 * math.pi * frequency * index / rate)))
    with wave.open(str(path), 'wb') as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(rate)
        sound.writeframes(struct.pack('<' + 'h' * len(samples), *samples))
    winsound.PlaySound(str(path), winsound.SND_FILENAME)


class BreakAlarm:
    """Windows media playback stays independent of the suspended web renderer."""
    def __init__(self, root, seconds):
        self.root = root
        self.seconds = seconds if type(seconds) is int and seconds in (15, 30, 60, 120, 300) else 60
        self.opened = False
        self.job = None

    def command(self, text):
        return ctypes.windll.winmm.mciSendStringW(text, None, 0, None)

    def start(self):
        path = Path(__file__).resolve().parent / 'static' / 'break-alarm.mp3'
        if self.command(f'open "{path}" type mpegvideo alias ajde_break_alarm') != 0:
            return
        self.opened = True
        self.command('play ajde_break_alarm repeat')
        self.job = self.root.after(self.seconds * 1000, self.stop)

    def stop(self):
        if self.job is not None:
            self.root.after_cancel(self.job)
            self.job = None
        if self.opened:
            self.command('stop ajde_break_alarm')
            self.command('close ajde_break_alarm')
            self.opened = False


def main():
    payload = json.loads(sys.argv[1])
    english = payload.get('language') == 'en'
    root = tk.Tk()
    finished_break = payload.get('kind') == 'break'
    root.title(('Ajde. — Break finished' if english else 'Ajde. — Pauza je završena') if finished_break else ('Ajde. — Study break' if english else 'Ajde. — Vrijeme za pauzu'))
    root.configure(bg='#f6f7f2')
    root.resizable(False, False)
    width, height = 530, 330
    root.geometry(f'{width}x{height}+{(root.winfo_screenwidth()-width)//2}+{(root.winfo_screenheight()-height)//2}')
    root.attributes('-topmost', True)
    finished_break = payload.get('kind') == 'break'
    title = ('Break is over.' if english else 'Pauza je završena.') if finished_break else ('Time for a small break.' if english else 'Vrijeme je za malu pauzu.')
    tk.Label(root, text=title, font=('Segoe UI', 20, 'bold'), bg='#f6f7f2', fg='#243d34').pack(pady=(27, 10))
    tk.Label(root, text=payload['subject'], wraplength=440, font=('Segoe UI', 12), bg='#f6f7f2', fg='#243d34').pack()
    message = 'Your timer is paused. What next?' if english else 'Tajmer je pauziran. Kako nastavljamo?'
    tk.Label(root, text=message, font=('Segoe UI', 11), bg='#f6f7f2', fg='#728474').pack(pady=20)

    alarm = BreakAlarm(root, payload.get('alarm_seconds', 60)) if finished_break else None

    def choose(action):
        if alarm:
            alarm.stop()
        print(action, flush=True)
        root.destroy()

    buttons = tk.Frame(root, bg='#f6f7f2')
    buttons.pack(pady=8)
    for text, action in [('Continue' if english else 'Nastavi', 'resume'),
                         (('Stay paused' if english else 'Ostani na pauzi') if finished_break else ('Break' if english else 'Pauza'), 'pause'),
                         ('Finish' if english else 'Završi', 'finish')]:
        tk.Button(buttons, text=text, command=lambda value=action: choose(value),
                  font=('Segoe UI', 11), bg='#295a45', fg='white', relief='flat',
                  padx=18, pady=9, cursor='hand2').pack(side='left', padx=5)
    if alarm:
        def mute():
            alarm.stop()
            mute_button.configure(text='Muted' if english else 'Utišano', state='disabled')
        mute_button = tk.Button(root, text='Mute alarm' if english else 'Utišaj alarm', command=mute,
            font=('Segoe UI', 11), bg='#e5e9df', fg='#243d34', relief='flat', padx=18, pady=7)
        mute_button.pack(pady=7)
        root.after(150, alarm.start)
    root.protocol('WM_DELETE_WINDOW', lambda: choose('pause'))
    root.after(100, root.lift)
    # Topmost requests visibility without forcibly stealing keyboard input from a game.
    if not finished_break:
        threading.Thread(target=play_chime, daemon=True).start()
    try:
        root.mainloop()
    finally:
        if alarm:
            alarm.stop()


if __name__ == '__main__':
    main()
