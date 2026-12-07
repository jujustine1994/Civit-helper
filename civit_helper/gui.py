import os
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, messagebox

from .history import last_run_line
from .state import ROOT, RUNTIME, Store, taipei_now

LABELS = {'running': '執行中', 'complete': '今日已完成', 'partial': '部分完成，等待補跑',
          'stalled': '搜尋停滯，等待補跑', 'unconfirmed': '操作結果待確認',
          'login_required': '請先登入', 'verification_required': '需要人工檢查',
          'error': '執行失敗，進度已保留', 'interrupted': '上次中斷，可補跑', 'ready': '已就緒',
          'cancelled': '已取消這次排程', 'setup_required': '請完成登入及擴充功能設定', 'waiting': '等待每日執行時間'}


def launch():
    root = tk.Tk()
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
    style.configure('TButton', font=('Microsoft JhengHei UI', 10), padding=(12, 8))
    frame = ttk.Frame(root, padding=26)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='Civit Helper', style='Title.TLabel').pack(anchor='w')
    ttk.Label(frame, text='日常 Chrome 擴充功能 · 每天 04:00 · 排程前 3 分鐘倒數').pack(anchor='w', pady=(6, 18))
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
    options = ttk.LabelFrame(frame, text='每日項目（勾選要自動執行的）', padding=(10, 6))
    options.pack(anchor='w', fill='x', pady=(0, 14))
    buttons = ttk.Frame(frame)
    buttons.pack(anchor='w')
    state = {'child': None, 'log': None}
    controls = []

    def load_settings():
        store = Store()
        try:
            return store.settings()
        finally:
            store.close()

    def save_setting(key, variable):
        store = Store()
        try:
            store.set_settings({key: variable.get()})
        finally:
            store.close()

    saved = load_settings()
    for key, text in [('heart', '愛心 50'), ('follow', '追蹤 3 位'), ('claim', '領取 Claim Buzz'),
                      ('thumbs', '點 👍 十張'), ('post', '發一篇 Post')]:
        variable = tk.BooleanVar(value=saved[key])
        box = ttk.Checkbutton(options, text=text, variable=variable,
                              command=lambda k=key, v=variable: save_setting(k, v))
        box.pack(side='left', padx=(0, 14))
        controls.append(box)

    def start(command):
        if state['child'] and state['child'].poll() is None:
            messagebox.showinfo('執行中', '請等目前工作結束；登入視窗需要由你親自完成登入。')
            return
        extra = []
        if command == 'run':
            store = Store()
            try:
                data = store.status()
            finally:
                store.close()
            done, goal = data['progress'], data['targets']
            if data['pending'] == 0 and not data['rewards_pending'] and all(done[k] >= goal[k] for k in goal):
                if not messagebox.askyesno(
                        '今天已執行過',
                        f'今天已完成：愛心 {done["heart"]}、追蹤 {done["follow"]}。\n\n'
                        '要再執行一整輪嗎？（再按 50 個新愛心、追蹤 3 位新作者）\n'
                        '04:00 的排程不受影響，照常執行。', parent=root):
                    return
                extra = ['--extra-round']
        RUNTIME.mkdir(exist_ok=True)
        stream = open(RUNTIME / 'launcher.log', 'ab')
        state['log'] = stream
        state['child'] = subprocess.Popen(
            [sys.executable, str(ROOT / 'app.py'), command] + extra, cwd=ROOT,
            stdout=stream, stderr=stream, creationflags=subprocess.CREATE_NO_WINDOW)
        detail.configure(text='已啟動。' + ('請在日常 Chrome 正常登入 Civitai。' if command == 'login' else '請確認日常 Chrome 已載入 Civit Helper；結果將自動更新。'))

    for label, command in [('立即執行', 'run'), ('登入／重新登入', 'login'), ('檢查網站', 'inspect'), ('連線診斷', 'doctor')]:
        button = ttk.Button(buttons, text=label, command=lambda cmd=command: start(cmd))
        button.pack(side='left', padx=(0, 8))
        controls.append(button)

    def view_logs():
        from .history import row_fields
        window = tk.Toplevel(root)
        window.title('Civit Helper · 執行紀錄')
        window.geometry('1040x560')
        tabs = ttk.Notebook(window)
        tabs.pack(fill='both', expand=True)

        # Human view: one row per task run.
        summary = ttk.Frame(tabs, padding=8)
        tabs.add(summary, text='執行紀錄')
        columns = [('time', '時間', 130), ('source', '方式', 60), ('result', '結果', 110), ('heart', '這次愛心', 75),
                   ('follow', '這次追蹤', 75), ('day', '當日累計', 110), ('duration', '耗時', 85), ('note', '說明', 360)]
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
            table.insert('', 'end', values=['尚無執行紀錄'] + [''] * (len(columns) - 1))

        # Technical view for AI / debugging.
        technical = ttk.Frame(tabs)
        tabs.add(technical, text='技術 log（除錯用）')
        text = tk.Text(technical, wrap='word', font=('Consolas', 10))
        text.pack(fill='both', expand=True)
        path = RUNTIME / 'logs' / 'civit.log'
        content = path.read_text(encoding='utf-8', errors='replace')[-60000:] if path.exists() else '尚無執行紀錄。'
        text.insert('1.0', content)
        text.configure(state='disabled')
        text.see('end')

    ttk.Button(frame, text='查看執行紀錄', command=view_logs).pack(anchor='w', pady=(12, 0))
    def extension_folder():
        from .bridge import ensure_extension_config
        ensure_extension_config()
        os.startfile(ROOT / 'extension')

    ttk.Button(frame, text='開啟擴充功能資料夾', command=extension_folder).pack(anchor='w', pady=(10, 0))
    ttk.Label(frame, text='首次使用：Chrome 載入 extension 資料夾 → 檢查網站 → 立即執行。\n手動執行不倒數；排程通知按 X 可取消當次。',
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
            heart_text = f'{counts["heart"]} / {goal["heart"]}' if enabled['heart'] else '未啟用'
            follow_text = f'{counts["follow"]} / {goal["follow"]}' if enabled['follow'] else '未啟用'
            progress.configure(text=f'❤️ 愛心 {heart_text}     ·     追蹤 {follow_text}')
            def reward_text(key):
                if not enabled[key]:
                    return '未啟用'
                return '✔ 已完成' if data['rewards_done'][key] else '待執行'
            rewards_label.configure(text=f'Claim Buzz {reward_text("claim")}     ·     👍 {reward_text("thumbs")}'
                                         f'     ·     Post {reward_text("post")}')
            if data['warnings']:
                warning.configure(text='\n'.join('⚠ ' + text for text in data['warnings'].values()))
                warning.pack(anchor='w', pady=(0, 12), before=options)
            else:
                warning.pack_forget()
            date_label.configure(text=f'台灣日期：{data["day"]}   ·   待確認操作：{data["pending"]}')
            run = data['last_run']
            status.configure(text=LABELS.get(run['status'], run['status']) if run else '請先在日常 Chrome 載入擴充功能並登入 Civitai。')
            last_run_label.configure(text=last_run_line(run))
            if run:
                detail.configure(text=run['message'])
            child = state['child']
            busy = child is not None and child.poll() is None
            for button in controls:
                button.configure(state='disabled' if busy else 'normal')
            if child is not None and not busy:
                if child.returncode == 5:
                    detail.configure(text='另一個工作或登入正在執行，請稍後再試。')
                elif child.returncode not in (0, 2):
                    detail.configure(text='啟動失敗，請檢查 runtime/launcher.log。')
                state['child'] = None
                if state['log']:
                    state['log'].close()
                    state['log'] = None
        except Exception:
            status.configure(text='暫時無法讀取紀錄，稍後會自動更新。')
        root.after(2000, refresh)

    refresh()
    root.mainloop()
