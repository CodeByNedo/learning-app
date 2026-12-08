"""Optional topmost timer; the desktop monitor remains responsible for alerts."""
import ctypes
import json
import queue
import re
import sys
import threading
import tkinter as tk
from pathlib import Path
from urllib.request import Request, urlopen


def subject_abbreviation(subject):
    explicit = (subject.get('abbreviation') or '').strip()
    if explicit:
        return explicit[:4]
    words = re.findall(r'[^\W_]+', subject.get('name') or '', flags=re.UNICODE)
    meaningful = [word for word in words if word.lower() not in {'i','u','za','na','od','do','o','the','and','of','to','for'}] or words
    if len(meaningful) > 1:
        return ''.join(word[0] for word in meaningful)[:4].upper()
    return meaningful[0][:3].upper() if meaningful else 'AJDE'


def display_state(state, english=False):
    timer = state.get('timer')
    if not timer:
        return {'subject': 'Ajde.', 'status': 'No active session' if english else 'Nema aktivnog učenja', 'clock': '00:00:00', 'paused': False, 'active': False, 'code': 'AJDE'}
    subject = next((s for s in state['subjects'] if s['id'] == timer['subject_id']), {})
    paused = timer['segment_at'] is None
    remaining = timer.get('break_remaining_seconds')
    seconds = remaining if remaining is not None else timer['seconds']
    seconds = max(0, int(seconds))
    status = ('Studying' if english else 'Učenje')
    if paused:
        status = (('Break finished' if english else 'Pauza je završena') if remaining == 0 else ('Break' if english else 'Pauza'))
    return dict(subject=subject.get('name', 'Ajde.'), code=subject_abbreviation(subject),
        status=status, clock=f'{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d}', paused=paused, active=True)


def should_show_timer(timer, app_focused, dismissed_session):
    return bool(timer and not app_focused and timer['started_at'] != dismissed_session)


def main_window_focused(parent_hwnd):
    if not parent_hwnd:
        return False
    user = ctypes.windll.user32
    user.GetForegroundWindow.restype = ctypes.c_void_p
    user.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    user.GetAncestor.restype = ctypes.c_void_p
    foreground = user.GetForegroundWindow()
    return foreground == parent_hwnd or user.GetAncestor(foreground, 3) == parent_hwnd


def main():
    payload = json.loads(sys.argv[1])
    english = payload.get('language') == 'en'
    base = payload['url'].rstrip('/')
    root = tk.Tk()
    root.withdraw()
    root.iconbitmap(str(Path(__file__).resolve().parent / 'assets' / 'ajde.ico'))
    root.title('Ajde. · Timer' if english else 'Ajde. · Tajmer')
    root.attributes('-topmost', True)
    root.attributes('-toolwindow', True)
    root.overrideredirect(True)
    root.resizable(False, False)
    root.geometry(f'224x38+{max(0, root.winfo_screenwidth()-249)}+80')
    root.configure(highlightthickness=1, highlightbackground='#51765f')
    updates = queue.Queue()
    commands = queue.Queue()
    stopped = threading.Event()
    latest = None
    moving = [0, 0]
    dismissed_session = None
    visible = False

    def request(path, data=None):
        req = Request(base + '/api/' + path, data=json.dumps(data).encode() if data is not None else None,
            headers={'Content-Type': 'application/json', 'X-Timer-Source': 'floating-timer'})
        with urlopen(req, timeout=2) as response:
            return json.load(response)

    def worker():
        while not stopped.is_set():
            try:
                try:
                    action, data = commands.get_nowait()
                    request('timer/' + action, data)
                except queue.Empty:
                    pass
                updates.put(request('state'))
            except Exception:
                updates.put(None)
            stopped.wait(.5)

    header = tk.Frame(root)
    header.pack(fill='both', expand=True, padx=7, pady=3)
    subject = tk.Label(header, font=('Segoe UI', 9, 'bold'), anchor='w', width=4)
    subject.pack(side='left')
    clock = tk.Label(header, text='00:00:00', font=('Consolas', 14, 'bold'), anchor='w')
    clock.pack(side='left', padx=(4, 3))
    def toggle():
        if not latest or not latest.get('timer'):
            return
        timer = latest['timer']
        data = {'timed_break': True}
        if timer['segment_at'] is None:
            data.update(expected_started_at=timer['started_at'], expected_elapsed_seconds=timer['elapsed_seconds'], expected_break_until=timer['break_until'])
        control.configure(state='disabled')
        commands.put(('resume' if timer['segment_at'] is None else 'pause', data))
    control = tk.Button(header, text='Ⅱ', command=toggle, relief='flat', borderwidth=0, highlightthickness=0, font=('Segoe UI', 10), cursor='hand2', width=2, padx=0, pady=0, takefocus=True)
    control.pack(side='left', padx=(2, 0))
    back = tk.Button(header, text='↗', command=lambda: print('open', flush=True), relief='flat', borderwidth=0, highlightthickness=0, cursor='hand2', font=('Segoe UI', 10), width=2, padx=0, pady=0)
    back.pack(side='left', padx=(14, 3))
    close_button = tk.Button(header, text='×', command=lambda: close(), relief='flat', borderwidth=0, highlightthickness=0, cursor='hand2', font=('Segoe UI', 12), width=2, padx=0, pady=0)
    close_button.pack(side='right')
    def drag_start(event):
        moving[:] = [event.x_root-root.winfo_x(), event.y_root-root.winfo_y()]
    def drag(event):
        root.geometry(f'{event.x_root-moving[0]:+d}{event.y_root-moving[1]:+d}')
    for widget in (header, subject, clock):
        widget.bind('<Button-1>', drag_start)
        widget.bind('<B1-Motion>', drag)
    def update():
        nonlocal latest, visible
        found = False
        while True:
            try:
                value = updates.get_nowait()
                found = True
            except queue.Empty:
                break
        if found:
            if value is None:
                clock.configure(text='··:··:··')
                control.configure(state='disabled')
            else:
                latest = value
                view = display_state(value, english)
                dark = value.get('settings', {}).get('theme') == 'dark'
                if view['paused']:
                    bg, fg = ('#302d25', '#edcc88') if dark else ('#f3eee0', '#8d6a2e')
                else:
                    bg, fg = ('#244539', '#d2eadc') if dark else ('#edf2e7', '#295a45')
                root.configure(bg=bg)
                for widget in (header, subject, clock, back, control, close_button):
                    widget.configure(bg=bg)
                for widget in (subject, clock, back, control, close_button):
                    widget.configure(fg=fg)
                subject.configure(text=view['code'])
                clock.configure(text=view['clock'])
                root.title(f"Ajde. · {view['status']} · {view['subject']}")
                root.configure(highlightbackground=fg)
                control.configure(text='▶' if view['paused'] else 'Ⅱ', state='normal' if view['active'] else 'disabled')
        timer = latest.get('timer') if latest else None
        show = should_show_timer(timer, main_window_focused(payload.get('parent_hwnd', 0)), dismissed_session)
        if show and not visible:
            root.deiconify()
            root.attributes('-topmost', True)
            visible = True
        elif not show and visible:
            root.withdraw()
            visible = False
        root.after(200, update)
    def close():
        nonlocal dismissed_session, visible
        dismissed_session = latest['timer']['started_at'] if latest and latest.get('timer') else None
        root.withdraw()
        visible = False
    root.protocol('WM_DELETE_WINDOW', close)
    threading.Thread(target=worker, daemon=True).start()
    update()
    try:
        root.mainloop()
    finally:
        stopped.set()


if __name__ == '__main__':
    main()
