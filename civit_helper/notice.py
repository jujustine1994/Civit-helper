import math
import time
import tkinter as tk
from tkinter import ttk

from .i18n import t


def requires_warning(command, source):
    return command == 'run' and source == 'scheduled'


class Countdown:
    def __init__(self, seconds=180, now=time.monotonic):
        self.now = now
        self.deadline = now() + seconds
        self.cancelled = False

    def cancel(self):
        self.cancelled = True

    def remaining(self):
        return max(0, math.ceil(self.deadline - self.now()))

    def decision(self):
        if self.cancelled:
            return 'cancelled'
        return 'execute' if self.remaining() == 0 else 'waiting'


def confirm_scheduled_run():
    """Closing this notice cancels this invocation; timeout allows execution."""
    countdown = Countdown()
    window = tk.Tk()
    window.title(t('notice.window'))
    window.geometry('550x260')
    window.resizable(False, False)
    window.attributes('-topmost', True)
    frame = ttk.Frame(window, padding=24)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text=t('notice.head'),
              font=('Microsoft JhengHei UI', 16, 'bold')).pack(anchor='w')
    label = ttk.Label(frame, font=('Microsoft JhengHei UI', 25, 'bold'))
    label.pack(anchor='w', pady=(10, 8))
    ttk.Label(frame, text=t('notice.body'),
              font=('Microsoft JhengHei UI', 10)).pack(anchor='w')

    def cancel():
        countdown.cancel()
        window.destroy()

    ttk.Button(frame, text=t('notice.cancel'), command=cancel).pack(anchor='e', pady=(12, 0))
    window.protocol('WM_DELETE_WINDOW', cancel)

    def tick():
        remaining = countdown.remaining()
        label.configure(text=f'{remaining // 60:02d}:{remaining % 60:02d}')
        if countdown.decision() == 'execute':
            window.destroy()
        else:
            window.after(200, tick)

    tick()
    window.mainloop()
    return countdown.decision() == 'execute'
