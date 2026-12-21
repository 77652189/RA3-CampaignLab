"""Native, offline campaign launcher. The existing play module owns settings, checks and the game session."""
import os
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import messagebox
import time

BG, SURFACE, HOVER = '#101923', '#203040', '#314556'
WHITE, SOFT, MUTED = '#f8f8f5', '#d1dbe4', '#a6b6c5'
GOLD, INK, GREEN = '#ffbc6a', '#1a2026', '#86dfb5'
SCENES = (('bay', '旧金山', '金门大桥'), ('greenwich', '伦敦', '格林尼治天文台'), ('festival', '札幌', '雪祭游行'))
COVERS = Path(__file__).with_name('covers')


def differences(status, words):
    """Group the launcher's per-mission check by category without losing any affected chapters."""
    groups = {}
    for slot, kinds in status['changes'].items():
        for kind in kinds:
            key = '扩展组件' if slot == 'dll' else words.get(kind, kind)
            groups.setdefault(key, []).append('A' + slot if slot.isdigit() else slot.upper())
    return '\n'.join(f'{key}    {"  ·  ".join(slots)}' for key, slots in groups.items())


class Launcher:
    def __init__(self, root, play, game):
        self.root, self.play, self.game = root, play, game
        self.options = play.load_settings()
        self.busy = False
        self.scene = -1
        self.preference = Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'RA3-CampaignLab' / 'cover.txt'
        self.back = None
        self.log = None
        self.note = tk.StringVar(root)
        self.scale = min(root.winfo_fpixels('1i') / 96, (root.winfo_screenwidth()-36)/1080,
                         (root.winfo_screenheight()-100)/660)
        p = self.px
        root.title('红警3 · 战役实验室')
        root.configure(bg=BG)
        root.resizable(False, False)
        root.geometry(f'{p(1080)}x{p(660)}+{(root.winfo_screenwidth()-p(1080))//2}+'
                      f'{max(0, (root.winfo_screenheight()-p(660)-58)//2)}')
        icon = Path(play.MODS) / 'CampShell' / 'CampShell.ico'
        if icon.is_file():
            try:
                root.iconbitmap(str(icon))
            except tk.TclError:
                pass
        root.bind('<Escape>', lambda e: self.back() if self.back and not self.busy else None)
        self.home = tk.Frame(root, bg=BG)
        self.cover = tk.Canvas(self.home, bg=BG, highlightthickness=0, height=p(590))
        self.cover.pack(side='top', fill='x')
        self.paint_home()
        bar = tk.Frame(self.home, bg=BG, padx=p(48))
        bar.pack(fill='both', expand=True)
        self.dot = self.label(bar, '●', 13, GREEN)
        self.dot.pack(side='left', padx=(0, p(9)))
        self.status = self.label(bar, '', 14, SOFT)
        self.status.pack(side='left')
        self.check = self.button(bar, '检查版本', self.inspect, small=True)
        self.check.pack(side='left', padx=p(18))
        self.log_btn = self.button(bar, '打开本局日志', self.open_log, small=True)
        self.setting = self.button(bar, '\ue713   设置', self.settings, small=True)
        self.setting.pack(side='right')
        self.message = self.label(bar, '', 14, GOLD)
        self.message.configure(textvariable=self.note)
        self.message.pack(side='left', padx=p(6))
        self.show_home()

    def px(self, n):
        return round(n * self.scale)

    def font(self, size, bold=False, face='Microsoft YaHei UI'):
        return (face, -self.px(size), 'bold' if bold else 'normal')

    def label(self, parent, text, size=15, fg=WHITE, bold=False, **kw):
        return tk.Label(parent, text=text, fg=fg, bg=parent['bg'], font=self.font(size, bold),
                        anchor='w', justify='left', bd=0, padx=0, pady=0, **kw)

    def button(self, parent, text, command, primary=False, small=False):
        base, lit = (GOLD, '#ffcf93') if primary else (SURFACE, HOVER)
        fg = INK if primary else WHITE
        b = tk.Button(parent, command=command, text=text, font=self.font(14 if small else 16, primary),
                      fg=fg, bg=base, activeforeground=fg, activebackground='#f4a748' if primary else HOVER,
                      disabledforeground='#8998a8', relief='flat', bd=0, cursor='hand2', takefocus=True,
                      padx=self.px(16 if small else 23), pady=self.px(6 if small else 9))
        def tint(color):
            if b['state'] == 'normal':
                b.configure(bg=color)
        b.bind('<Enter>', lambda e: tint(lit))
        b.bind('<Leave>', lambda e: tint(base))
        b.bind('<Return>', lambda e: b.invoke())
        b.bind('<FocusIn>', lambda e: tint(lit))
        b.bind('<FocusOut>', lambda e: tint(base))
        return b

    def paint_home(self):
        p, c = self.px, self.cover
        self.wall = c.create_image(0, 0, anchor='nw')
        self.tiles = []
        try:
            from PIL import Image, ImageTk
            from gameside import launcher
            self.mark = ImageTk.PhotoImage(launcher.draw_icon(256).resize((p(44), p(44)), Image.Resampling.LANCZOS))
            c.create_image(p(48), p(49), image=self.mark, anchor='w')
        except (ImportError, OSError, tk.TclError):
            pass
        try:
            from PIL import Image, ImageTk
            for file, _, _ in SCENES:
                with Image.open(COVERS / (file + '.jpg')) as src:
                    thumb = ImageTk.PhotoImage(src.resize((p(92), p(52)), Image.Resampling.LANCZOS))
                item = self.button(c, '', lambda i=len(self.tiles): self.select(i))
                item.config(image=thumb, bg=BG, activebackground=GOLD, padx=0, pady=0)
                item.thumb = thumb
                item.place(x=p(52 + 108 * len(self.tiles)), y=p(500), width=p(96), height=p(56))
                self.tiles.append(item)
        except (ImportError, OSError, tk.TclError):
            pass  # A missing optional illustration must not prevent launching the game.

        def text(x, y, caption, font, color):
            return c.create_text(p(x), p(y), anchor='w', text=caption, font=font, fill=color)

        text(102 if hasattr(self, 'mark') else 50, 49, '战役实验室', self.font(19, True), WHITE)
        c.create_line(p(221), p(40), p(221), p(58), fill='#7c8993')
        text(239, 50, 'RED ALERT 3', self.font(15, True, 'Bahnschrift'), SOFT)
        c.create_line(p(53), p(187), p(93), p(187), fill=GOLD, width=p(2))
        text(108, 188, 'A L L I E D   C A M P A I G N', self.font(14, True, 'Bahnschrift'), GOLD)
        text(48, 242, '盟军战役', self.font(72, True), WHITE)
        self.edition = text(54, 312, '', self.font(17), SOFT)
        self.go = self.button(c, '▶    启动游戏', self.start, primary=True)
        self.go.configure(font=self.font(21, True))
        self.go.place(x=p(53), y=p(365), width=p(234), height=p(60))
        self.caption = text(52, 475, '', self.font(14), WHITE)
        self.focus = c.create_rectangle(0, 0, 0, 0, outline=GOLD, width=p(2), state='hidden')
        for k, step in (('<Left>', -1), ('<Right>', 1)):
            self.root.bind(k, lambda e, n=step: self.cycle(n))
        try:
            name = self.preference.read_text(encoding='ascii').strip()
            initial = next((i for i in range(len(self.tiles)) if SCENES[i][0] == name), 0)
        except (OSError, UnicodeError):
            initial = 0
        self.select(initial)

    def cycle(self, step):
        if self.tiles and self.back is None and not self.busy:
            self.select((self.scene + step) % len(self.tiles))

    def select(self, i):
        if i == self.scene or i >= len(self.tiles):
            return
        from PIL import Image, ImageTk, ImageOps
        p, c = self.px, self.cover
        name, city, site = SCENES[i]
        try:
            with Image.open(COVERS / (name + '.jpg')) as src:
                self.poster = ImageTk.PhotoImage(src.resize((p(1080), p(590)), Image.Resampling.LANCZOS))
                self.side = ImageTk.PhotoImage(ImageOps.fit(src, (p(420), p(660)), centering=(.86, .5)))
        except (OSError, tk.TclError):
            return
        if self.scene >= 0:
            try:
                self.preference.parent.mkdir(parents=True, exist_ok=True)
                self.preference.write_text(name, encoding='ascii')
            except OSError:
                self.note.set('未能保存封面选择')
        self.scene = i
        c.itemconfig(self.wall, image=self.poster)
        c.itemconfig(self.caption, text=f'封面   /   {city} · {site}')
        x = 52 + 108*i
        c.coords(self.focus, p(x-3), p(497), p(x+99), p(559))
        c.itemconfig(self.focus, state='normal')

    def show_home(self, note=''):
        if self.back:
            self.sheet.destroy()
        self.back = None
        self.home.pack(fill='both', expand=True)
        self.log_btn.pack_forget()
        self.note.set(note)
        lang = self.options['lang']
        mod = self.play.shell_mod(lang)
        skin = '中文版' if lang == 'zh' else '国际版'
        mode = 'Steam' if self.game == 'steam' else '测试台'
        self.cover.itemconfig(self.edition, text=f'{skin}     /     全 9 章     /     {mode}')
        data = Path(self.play.skudef(mod)).with_name(mod+'.big')
        try:
            date = time.strftime('%Y.%m.%d', time.localtime(data.stat().st_mtime))
            ok = Path(self.play.skudef(mod)).is_file()
        except OSError:
            ok = False
        self.dot.config(fg=GREEN if ok else GOLD)
        self.status.config(text=f'已安装    {mod}    /    {date}' if ok else f'未找到 {mod} 战役包',
                           fg=SOFT if ok else GOLD)
        if self.log:
            self.log_btn.pack(side='right', padx=self.px(12))
        self.go.focus_set()

    def open_log(self):
        try:
            os.startfile(self.log)
        except OSError:
            self.note.set('找不到本局日志目录')


    def panel(self, title, close=None):
        p = self.px
        if self.back:
            self.sheet.destroy()
        self.home.pack_forget()
        self.back = close or self.show_home
        self.sheet = tk.Frame(self.root, bg=BG)
        self.sheet.pack(fill='both', expand=True)
        if hasattr(self, 'poster'):
            crop = tk.Canvas(self.sheet, highlightthickness=0, bg=BG, width=p(420))
            crop.create_image(0, 0, image=self.side, anchor='nw')
            crop.pack(side='right', fill='y')
        pane = tk.Frame(self.sheet, bg=BG, padx=p(46), pady=p(35))
        pane.pack(fill='both', expand=True)
        self.back_btn = self.button(pane, '\ue72b   返回', self.back, small=True)
        self.back_btn.pack(anchor='w')
        self.back_btn.focus_set()
        if title:
            self.label(pane, title, 31, bold=True).pack(anchor='w', pady=(p(20), p(17)))
        return pane

    def settings(self):
        p = self.px
        pane = self.panel('游戏设置')
        line = tk.Frame(pane, bg=BG)
        line.pack(fill='x')
        self.label(line, '战役语言', 17, bold=True).pack(side='left')
        if 'hotkeys' in self.options and hasattr(self.play, 'hotkeys'):
            self.button(line, '编队快捷键   ›', self.keys, small=True).pack(side='right')
        self.label(pane, '界面、配音和字幕随版本切换。音量可在游戏选项中调整。', 14, MUTED).pack(anchor='w', pady=p(6))
        self.languages = tk.Frame(pane, bg=BG)
        self.languages.pack(anchor='w', pady=(p(7), p(14)))
        for code, title in [('zh', '中文版'), ('intl', '国际版')]:
            b = self.button(self.languages, title, lambda choice=code: self.change_language(choice),
                            primary=code == self.options['lang'])
            b.pack(side='left', padx=(0, p(8)))
        tk.Frame(pane, bg=SURFACE, height=p(1)).pack(fill='x', pady=(p(12), p(20)))
        self.label(pane, '第三方补丁', 17, bold=True).pack(anchor='w')
        self.label(pane, '补丁会写入游戏目录，也会影响从 Steam 直接启动的游戏。', 14, MUTED).pack(anchor='w', pady=p(6))
        patches, location = self.play.patches, self.play.GAMES[self.game]
        for key, patch in patches.PATCHES.items():
            status = patches.status(location, key)
            row = tk.Frame(pane, bg=SURFACE, padx=p(17), pady=p(12))
            row.pack(fill='x', pady=(p(10), 0))
            if status['state'] == 'foreign':
                self.label(row, '外部安装', 14, GREEN).pack(side='right')
            else:
                install = status['state'] == 'none'
                self.button(row, '安装' if install else '卸载',
                            lambda k=key, i=install: self.patch(k, i), small=True).pack(side='right')
            self.label(row, patch.label, 16, WHITE, True).pack(anchor='w')
            detail = '保留已有文件' if status['state'] == 'foreign' else status['note']
            self.label(row, detail, 13, MUTED, wraplength=p(397)).pack(anchor='w', pady=(p(3), 0))

    def patch(self, key, install):
        service = self.play.patches
        patch = service.PATCHES[key]
        action = '安装' if install else '卸载'
        source = f"下载自 {patch.page}\n{patch.url.rsplit('/', 1)[-1]}（{patch.licence}）\n\n" if install else ''
        if not self.ask(action + patch.label, source + '涉及游戏 Data 目录中的 ' + '、'.join(patch.members)
                        + ('\n' + patch.warn if install and patch.warn else '') + '\n\n继续' + action + '？'):
            return
        run = service.install if install else service.uninstall

        def done(out):
            detail = [out.get('why', '')] if not out['ok'] else []
            detail.extend(f'{f}  {w}' for f, w in out.get('kept', {}).items())
            if out.get('left'):
                detail.append('保留的运行文件  ' + '、'.join(out['left']))
            self.settings()
            if detail:
                messagebox.showinfo(patch.label, '\n'.join(detail), parent=self.root)

        self.show_home()
        self.work(lambda: run(self.play.GAMES[self.game], key), done, '正在' + action + '补丁…')

    def ask(self, title, body):
        return messagebox.askyesno(title, body, parent=self.root)

    def persist(self, **changes):
        try:
            self.play.save_settings({**self.options, **changes})
        except OSError as error:
            messagebox.showerror('设置未保存', str(error), parent=self.root)
            return False
        self.options.update(changes)
        return True

    def change_language(self, code):
        if code != self.options['lang'] and self.persist(lang=code):
            self.settings()

    def keys(self):
        def apply(bindings):
            if self.persist(hotkeys=bindings):
                self.settings()
        self.play.hotkeys.editor(self.panel('', self.settings), self.options['hotkeys'], apply,
                                 self.settings, (BG, SURFACE, WHITE, MUTED, '#9c4a24', '#b55524'))

    def work(self, action, finish, message):
        """Tk stays on its main thread even when the player closes the window mid-check."""
        if self.busy:
            return
        self.busy = True
        box = queue.SimpleQueue()
        self.go.config(text=message, bg=SURFACE, disabledforeground=WHITE)
        self.note.set('')
        for b in (self.go, self.setting, self.check, self.log_btn):
            b.config(state='disabled')

        def wait():
            if box.empty():
                self.root.after(60, wait)
                return
            self.busy = False
            self.go.config(text='▶    启动游戏', bg=GOLD)
            for b in (self.go, self.setting, self.check, self.log_btn):
                b.config(state='normal')
            result = box.get()
            if isinstance(result, Exception):
                self.root.deiconify()
                self.show_home('操作未完成，请重试')
                messagebox.showerror('操作未完成', str(result), parent=self.root)
            else:
                finish(result)

        def execute():
            try:
                box.put(action())
            except Exception as error:
                box.put(error)
        threading.Thread(target=execute, daemon=True).start()
        self.root.after(60, wait)

    def inspect(self, launch=False):
        self.note.set('')
        lang = self.options['lang']
        self.work(lambda: self.play.status(lang), lambda result: self.review(result, launch), '正在核对版本…')

    def start(self):
        self.inspect(True)

    def review(self, status, launch):
        state, mod = status['state'], status['mod']
        if state == 'fresh':
            if launch:
                self.prepare(mod)
            else:
                self.note.set('已与当前工程一致')
            return
        missing = not Path(self.play.skudef(mod)).is_file()
        title = '未安装战役包' if missing else '战役包与当前工程有差异' if state == 'stale' else '无法确认战役版本'
        pane = self.panel(title)
        p = self.px
        hint = ('请先安装所选语言的战役包。' if missing else
                '以下内容有变化。继续将使用已安装的战役包。' if state == 'stale' else
                '缺少可比对的构建记录，仍可使用已安装的战役包。')
        self.label(pane, f'{mod}    /    {hint}', 15, SOFT, wraplength=p(550)).pack(anchor='w')
        if state == 'stale':
            self.label(pane, differences(status, self.play.buildstamp.WORDS), 15, GOLD,
                       wraplength=p(550)).pack(anchor='w', pady=p(17))
        self.label(pane, '工程更新命令', 14, MUTED).pack(anchor='w', pady=(p(18), p(4)))
        self.label(pane, status['update'], 13, SOFT, wraplength=p(550)).pack(anchor='w')
        row = tk.Frame(pane, bg=BG)
        row.pack(anchor='w', pady=p(23))
        if launch and not missing:
            self.button(row, '继续启动', lambda: self.prepare(mod), primary=True).pack(side='left', padx=(0, p(12)))

        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(status['update'])
            btn.config(text='已复制')
        btn = self.button(row, '复制命令', copy)
        btn.pack(side='left')

    def prepare(self, mod):
        self.show_home()
        self.work(lambda: self.play.preflight(mod, self.game), lambda checks: self.begin(mod, checks), '正在检查环境…')

    def begin(self, mod, checks):
        stop = [why for kind, why in checks if kind == 'stop']
        if stop:
            messagebox.showwarning('无法启动', stop[0], parent=self.root)
            return
        if checks and not self.ask('部分扩展不可用', '\n'.join(why for _, why in checks)
                                   + '\n\n本次游戏将不加载扩展功能，是否继续？'):
            return
        bench = self.game == 'bench'
        self.root.withdraw()
        self.work(lambda: self.play.run(mod, self.game, self.play.BENCH_LIMIT if bench else None, inject=not checks,
                                        win=self.play.WIN if bench else None, walk=False), self.finished, '正在启动…')

    def finished(self, result):
        self.root.deiconify()
        self.log = result.get('run_dir')
        self.show_home('本局已结束' if self.log else '')
        if result.get('reason') and result.get('exit') != 0 and not result.get('killed'):
            messagebox.showwarning('启动提示', result['reason'], parent=self.root)


def open_window(play, game='steam'):
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    root.withdraw()
    Launcher(root, play, game)
    root.update_idletasks()
    try:
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
    except (AttributeError, OSError):
        pass
    root.deiconify()
    root.mainloop()
