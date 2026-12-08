import os
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, messagebox

from . import i18n
from .history import last_run_line
from .i18n import render, t
from .state import ROOT, RUNTIME, Store, taipei_now

STATUSES = ('running', 'complete', 'partial', 'stalled', 'unconfirmed', 'login_required', 'verification_required',
            'error', 'interrupted', 'ready', 'cancelled', 'setup_required', 'waiting')


def status_text(status):
    return t('gui.status.' + status) if status in STATUSES else status


def launch():
    root = tk.Tk()
    startup = Store()
    try:
        i18n.set_lang(startup.language())
    finally:
        startup.close()
    root.title('Civit Helper')
    root.geometry('800x700')
    root.minsize(780, 680)
    root.configure(bg='#f4f6fa')
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('TFrame', background='#f4f6fa')
    style.configure('TLabel', background='#f4f6fa', font=('Microsoft JhengHei UI', 10))
    style.configure('Title.TLabel', font=('Microsoft JhengHei UI', 21, 'bold'))
    style.configure('Progress.TLabel', font=('Microsoft JhengHei UI', 16, 'bold'))
    style.configure('Rewards.TLabel', font=('Microsoft JhengHei UI', 13, 'bold'))
    style.configure('TCheckbutton', background='#f4f6fa', font=('Microsoft JhengHei UI', 10))
    style.configure('TNotebook', background='#f4f6fa')
    style.configure('TButton', font=('Microsoft JhengHei UI', 10), padding=(12, 8))
    frame = ttk.Frame(root, padding=26)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='Civit Helper', style='Title.TLabel').pack(anchor='w')
    ttk.Label(frame, text=t('gui.subtitle')).pack(anchor='w', pady=(6, 18))
    progress = ttk.Label(frame, style='Progress.TLabel')
    progress.pack(anchor='w')
    rewards_label = ttk.Label(frame, style='Rewards.TLabel')
    rewards_label.pack(anchor='w', pady=(4, 0))
    date_label = ttk.Label(frame)
    date_label.pack(anchor='w', pady=(6, 14))
    status = ttk.Label(frame, wraplength=610)
    status.pack(anchor='w')
    last_run_label = ttk.Label(frame, foreground='#566274')
    last_run_label.pack(anchor='w', pady=(2, 0))
    detail = ttk.Label(frame, wraplength=610)
    detail.pack(anchor='w', pady=(6, 16))
    warning = ttk.Label(frame, wraplength=610, foreground='#b00020', font=('Microsoft JhengHei UI', 10, 'bold'))
    buttons = ttk.Frame(frame)
    buttons.pack(anchor='w')
    state = {'child': None, 'log': None}
    controls = []

    def restart():
        # Same pattern as the other tools: the language applies after a restart, never live.
        if messagebox.askyesno('Language Changed',
                               'Restart the app to apply the new language.\n\nRestart now?', parent=root):
            try:
                subprocess.Popen([sys.executable, str(ROOT / 'app.py'), 'gui'], cwd=ROOT, close_fds=True)
            except OSError:
                return
            root.destroy()

    def open_settings():
        if state.get('settings') and state['settings'].winfo_exists():
            state['settings'].lift()
            return
        store = Store()
        try:
            saved = store.settings()
            saved_language = store.language() or i18n.DEFAULT_LANG
        finally:
            store.close()
        window = tk.Toplevel(root)
        state['settings'] = window
        window.title(t('set.title'))
        window.geometry('500x360')
        window.resizable(False, False)
        window.configure(bg='#f4f6fa')
        window.transient(root)
        language_row = ttk.Frame(window, padding=(12, 12, 12, 0))
        language_row.pack(fill='x')
        ttk.Label(language_row, text='Language:').pack(side='left', padx=(0, 8))  # fixed English: readable in any language
        names = dict(i18n.LANGUAGES)
        language_var = tk.StringVar(value=names[saved_language])
        ttk.Combobox(language_row, textvariable=language_var, values=list(names.values()), width=14,
                     state='readonly').pack(side='left')
        tabs = ttk.Notebook(window)
        tabs.pack(fill='both', expand=True, padx=12, pady=(8, 0))
        daily = ttk.Frame(tabs, padding=16)
        tabs.add(daily, text=t('set.tab_daily'))
        ttk.Label(daily, text=t('set.hint'), wraplength=420).pack(anchor='w', pady=(0, 10))
        variables = {}
        for key in ('heart', 'follow', 'claim', 'thumbs', 'post'):
            text = t('set.' + key)
            variables[key] = tk.BooleanVar(value=saved[key])
            ttk.Checkbutton(daily, text=text, variable=variables[key]).pack(anchor='w', pady=2)
        bottom = ttk.Frame(window, padding=(12, 8))
        bottom.pack(fill='x')

        def save():
            store = Store()
            try:
                store.set_settings({k: v.get() for k, v in variables.items()})
                code = next((c for c, name in i18n.LANGUAGES if name == language_var.get()), saved_language)
                changed = code != saved_language
                if changed:
                    store.set_language(code)
            finally:
                store.close()
            window.destroy()
            if changed:
                from .bridge import set_extension_language
                set_extension_language(code)
                restart()

        ttk.Button(bottom, text=t('set.save'), command=save).pack(side='right')
        ttk.Button(bottom, text=t('set.cancel'), command=window.destroy).pack(side='right', padx=(0, 8))

    def start(command):
        if state['child'] and state['child'].poll() is None:
            messagebox.showinfo(t('gui.dlg.busy_title'), t('gui.dlg.busy'))
            return
        RUNTIME.mkdir(exist_ok=True)
        stream = open(RUNTIME / 'launcher.log', 'ab')
        state['log'] = stream
        state['child'] = subprocess.Popen(
            [sys.executable, str(ROOT / 'app.py'), command], cwd=ROOT,
            stdout=stream, stderr=stream, creationflags=subprocess.CREATE_NO_WINDOW)
        detail.configure(text=t('gui.started') + (t('gui.started_login') if command == 'login' else t('gui.started_other')))

    for command in ('run', 'login', 'inspect', 'doctor'):
        button = ttk.Button(buttons, text=t('gui.btn.' + command), command=lambda cmd=command: start(cmd))
        button.pack(side='left', padx=(0, 8))
        controls.append(button)
    ttk.Button(buttons, text=t('gui.btn.settings'), command=open_settings).pack(side='left', padx=(0, 8))

    def view_logs():
        from .history import row_fields
        window = tk.Toplevel(root)
        window.title(t('logs.title'))
        window.geometry('1040x560')
        tabs = ttk.Notebook(window)
        tabs.pack(fill='both', expand=True)

        # Human view: one row per task run.
        summary = ttk.Frame(tabs, padding=8)
        tabs.add(summary, text=t('logs.tab_summary'))
        columns = [(key, t('col.' + key), width) for key, width in
                   (('time', 130), ('source', 70), ('result', 110), ('heart', 85), ('follow', 85), ('day', 110),
                    ('duration', 85), ('note', 350))]
        table = ttk.Treeview(summary, columns=[c for c, _, _ in columns], show='headings')
        for key, title, width in columns:
            table.heading(key, text=title)
            table.column(key, width=width, anchor='w' if key == 'note' else 'center', stretch=key == 'note')
        scroll = ttk.Scrollbar(summary, orient='vertical', command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        table.pack(side='left', fill='both', expand=True)
        scroll.pack(side='right', fill='y')
        store = Store()
        try:
            runs = store.history()
        finally:
            store.close()
        for run in runs:
            fields = row_fields(run)
            table.insert('', 'end', values=[fields[key] for key, _, _ in columns])
        if not runs:
            table.insert('', 'end', values=[t('logs.empty')] + [''] * (len(columns) - 1))

        # Technical view for AI / debugging.
        technical = ttk.Frame(tabs)
        tabs.add(technical, text=t('logs.tab_tech'))
        text = tk.Text(technical, wrap='word', font=('Consolas', 10))
        text.pack(fill='both', expand=True)
        path = RUNTIME / 'logs' / 'civit.log'
        content = path.read_text(encoding='utf-8', errors='replace')[-60000:] if path.exists() else t('logs.empty')
        text.insert('1.0', content)
        text.configure(state='disabled')
        text.see('end')

    ttk.Button(frame, text=t('gui.btn.logs'), command=view_logs).pack(anchor='w', pady=(12, 0))
    def extension_folder():
        from .bridge import ensure_extension_config
        ensure_extension_config()
        os.startfile(ROOT / 'extension')

    ttk.Button(frame, text=t('gui.btn.ext_folder'), command=extension_folder).pack(anchor='w', pady=(10, 0))
    ttk.Label(frame, text=t('gui.hint'),
              foreground='#566274').pack(anchor='w', pady=(16, 0))

    def refresh():
        try:
            store = Store()
            try:
                data = store.status()
            finally:
                store.close()
            counts = data['progress']
            goal = data['targets']
            enabled = data['settings']
            heart_text = f'{counts["heart"]} / {goal["heart"]}' if enabled['heart'] else t('gui.disabled')
            follow_text = f'{counts["follow"]} / {goal["follow"]}' if enabled['follow'] else t('gui.disabled')
            progress.configure(text=t('gui.progress', heart=heart_text, follow=follow_text))
            def reward_text(key):
                if not enabled[key]:
                    return t('gui.disabled')
                return t('gui.done') if data['rewards_done'][key] else t('gui.todo')
            rewards_label.configure(text=t('gui.rewards', claim=reward_text('claim'), thumbs=reward_text('thumbs'),
                                           post=reward_text('post')))
            if data['warnings']:
                warning.configure(text='\n'.join('⚠ ' + render(text) for text in data['warnings'].values()))
                warning.pack(anchor='w', pady=(0, 12), before=buttons)
            else:
                warning.pack_forget()
            date_label.configure(text=t('gui.date', day=data['day'], pending=data['pending']))
            run = data['last_run']
            status.configure(text=status_text(run['status']) if run else t('gui.no_run'))
            last_run_label.configure(text=last_run_line(run))
            if run:
                detail.configure(text=render(run['message']))
            child = state['child']
            busy = child is not None and child.poll() is None
            for button in controls:
                button.configure(state='disabled' if busy else 'normal')
            if child is not None and not busy:
                if child.returncode == 5:
                    detail.configure(text=t('gui.busy_other'))
                elif child.returncode not in (0, 2):
                    detail.configure(text=t('gui.start_failed'))
                state['child'] = None
                if state['log']:
                    state['log'].close()
                    state['log'] = None
        except Exception:
            status.configure(text=t('gui.read_failed'))
        root.after(2000, refresh)

    refresh()
    root.mainloop()
