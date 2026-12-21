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
        self.scale = min(round(root.winfo_fpixels('1i')) / 96, (root.winfo_screenwidth()-36)/1080,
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
        self.cursor = (0, 0)
        self.drift = (0, 0)
        self.timer = None
        self.jet = None
        self.cover = tk.Canvas(self.home, bg=BG, highlightthickness=0, height=p(590))
        self.cover.pack(side='top', fill='x')
        self.paint_home()
        for edge in ('#0a0f16', '#728399', '#344455', '#1b2938'):
            tk.Frame(self.home, height=1, bg=edge).pack(fill='x')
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
        self.wall = c.create_image(p(540), p(295))
        self.aircraft = c.create_image(0, 0, anchor='nw')
        c.bind('<Motion>', self.lean)
        c.bind('<Leave>', self.lean)
        for pts, fill in [((0, 0, 358, 0, 332, 74, 0, 74), '#435264'),
                          ((0, 0, 356, 0, 331, 72, 0, 72), '#131f2e'),
                          ((0, 69, 331, 69, 330, 72, 0, 72), '#0a121c'),
                          ((0, 71, 110, 71, 108, 74, 0, 74), GOLD)]:
            c.create_polygon(*(p(x) for x in pts), fill=fill)
        c.create_line(p(352), p(1), p(329), p(67), p(1), p(67), fill='#32455b')
        self.tiles = []
        self.title_art = self.start_art = None
        try:
            from PIL import Image, ImageTk
            with Image.open(COVERS / 'apollo.webp') as plane:
                self.jet = plane.resize((p(618), p(412)), Image.Resampling.LANCZOS)
                self.jet_image = ImageTk.PhotoImage(self.jet)
            with Image.open(COVERS / 'title.webp') as title:
                self.title_art = ImageTk.PhotoImage(title.resize((p(378), p(161)), Image.Resampling.LANCZOS))
            with Image.open(COVERS / 'button.webp') as button:
                self.start_art = button.crop((6, 99, 2166, 608)).resize((p(282), p(68)), Image.Resampling.LANCZOS)
        except (ImportError, OSError, tk.TclError):
            pass
        try:
            from PIL import Image, ImageTk
            from gameside import launcher
            self.mark = ImageTk.PhotoImage(launcher.draw_icon(256).resize((p(44), p(44)), Image.Resampling.LANCZOS))
            c.create_image(p(48), p(39), image=self.mark, anchor='w')
        except (ImportError, OSError, tk.TclError):
            pass
        try:
            from PIL import Image, ImageTk
            for file, _, _ in SCENES:
                with Image.open(COVERS / (file + '.jpg')) as src:
                    small = src.resize((p(96), p(54)), Image.Resampling.LANCZOS)
                    if file == 'bay' and self.jet:
                        miniature = self.jet.resize((p(55), p(37)))
                        small.paste(miniature, (p(40), p(6)), miniature)
                    thumb = ImageTk.PhotoImage(small)
                item = self.button(c, '', lambda i=len(self.tiles): self.select(i))
                item.config(image=thumb, bg=BG, activebackground=GOLD, padx=0, pady=0)
                item.thumb = thumb
                x = 52 + 116 * len(self.tiles)
                c.create_rectangle(p(x-2), p(496), p(x+104), p(561), width=p(2), outline='#0b1621', fill='#526273')
                c.create_line(p(x), p(497), p(x+102), p(497), fill='#9bafc4')
                item.place(x=p(x+1), y=p(499), width=p(100), height=p(58))
                self.tiles.append(item)
        except (ImportError, OSError, tk.TclError):
            pass  # A missing optional illustration must not prevent launching the game.

        def text(x, y, caption, font, color):
            return c.create_text(p(x), p(y), anchor='w', text=caption, font=font, fill=color)

        text(102 if hasattr(self, 'mark') else 50, 40, '战役实验室', self.font(19, True), WHITE)
        c.create_line(p(221), p(31), p(221), p(49), fill='#7c8993')
        text(239, 41, 'RED ALERT 3', self.font(15, True, 'Bahnschrift'), SOFT)
        c.create_line(p(54), p(145), p(100), p(145), fill=GOLD, width=p(2))
        text(114, 146, 'A L L I E D   C A M P A I G N', self.font(15, True, 'Bahnschrift'), GOLD)
        if self.title_art:
            c.create_image(p(46), p(210), anchor='w', image=self.title_art)
        else:
            text(48, 210, '盟军战役', self.font(72, True), WHITE)
        self.edition = text(54, 291, '', self.font(17), SOFT)
        self.go = self.button(c, '▶   启动游戏', self.start, primary=True)
        self.go.configure(font=self.font(23, True))
        if self.start_art:
            self.go.configure(compound='center', bg=BG, activebackground='#492c1c',
                              activeforeground=INK, disabledforeground=INK, padx=0, pady=0)
            for event, offset in [('<Enter>', -2), ('<Leave>', 0), ('<ButtonPress-1>', 2),
                                  ('<ButtonRelease-1>', 0), ('<FocusIn>', 0), ('<FocusOut>', 0)]:
                self.go.bind(event, lambda e, dy=offset: self.lift_button(dy))
            self.glint = c.create_line(p(86), p(411), p(296), p(411), fill='#ffcd85', state='hidden')
        self.place_start()
        self.caption = text(52, 471, '', self.font(14), WHITE)
        self.focus = c.create_rectangle(0, 0, 0, 0, outline=GOLD, width=p(2), state='hidden')
        self.tab = c.create_polygon(0, 0, 0, 0, 0, 0, fill=GOLD, state='hidden')
        for k, step in (('<Left>', -1), ('<Right>', 1)):
            self.root.bind(k, lambda e, n=step: self.cycle(n))
        try:
            name = self.preference.read_text(encoding='ascii').strip()
            initial = next((i for i in range(len(self.tiles)) if SCENES[i][0] == name), 0)
        except (OSError, UnicodeError):
            initial = 0
        self.select(initial)

    def place_start(self):
        p = self.px
        self.go.place(x=p(52), y=p(342), width=p(282), height=p(68))

    def lift_button(self, offset):
        if not self.busy:
            self.cover.itemconfigure(self.glint, state='normal' if offset < 0 else 'hidden')
            self.go.place_configure(y=self.px(342 + offset))

    def lean(self, event):
        if self.scene < 0 or self.busy:
            return
        self.cursor = (0, 0) if event.type == tk.EventType.Leave else (
            event.x / self.px(540) - 1, event.y / self.px(295) - 1)
        if not self.timer:
            self.timer = self.cover.after(12, self.drift_to_cursor)

    def drift_to_cursor(self):
        self.timer = None
        c, p = self.cover, self.px
        self.drift = tuple(a + .32 * (b-a) for a, b in zip(self.drift, self.cursor))
        x, y = self.drift
        c.coords(self.wall, p(540 - x*4), p(295 - y*3))
        c.coords(self.aircraft, p(458 + x*11), p(68 + y*7))
        if not self.back and not self.busy and max(abs(a-b) for a, b in zip(self.drift, self.cursor)) > .025:
            self.timer = c.after(32, self.drift_to_cursor)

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
                layer = ImageOps.fit(src, (p(1092), p(600)), method=Image.Resampling.LANCZOS)
                if name == 'bay' and self.jet:
                    for x, y, width in ((551, 54, 89), (752, 68, 73)):
                        wingman = self.jet.resize((p(width), p(width * 2/3)), Image.Resampling.LANCZOS)
                        layer.paste(wingman, (p(x), p(y)), wingman)
                self.poster = ImageTk.PhotoImage(layer)
                if self.start_art:
                    x, y = p(58), p(347)
                    face = layer.crop((x, y, x+p(282), y+p(68)))
                    face.paste(self.start_art, mask=self.start_art)
                    self.button_face = ImageTk.PhotoImage(face)
                    self.go.configure(image=self.button_face)
                if name == 'bay' and self.jet:
                    layer.paste(self.jet, (p(464), p(73)), self.jet)
                self.side = ImageTk.PhotoImage(ImageOps.fit(layer, (p(420), p(660)), centering=(.86, .5)))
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
        c.itemconfig(self.aircraft, image=self.jet_image if name == 'bay' and self.jet else '')
        self.cursor = self.drift = (0, 0)
        if self.timer:
            c.after_cancel(self.timer)
        self.drift_to_cursor()
        c.itemconfig(self.caption, text=f'封面   /   {city} · {site}')
        x = 52 + 116*i
        c.coords(self.focus, p(x-3), p(495), p(x+105), p(562))
        c.coords(self.tab, p(x+44), p(566), p(x+58), p(566), p(x+51), p(571))
        c.itemconfig(self.tab, state='normal')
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
            self.label(pane, title, 31, bold=True).pack(anchor='w', pady=(p(20), p(7)))
            tk.Frame(pane, bg=GOLD, height=p(3), width=p(43)).pack(anchor='w', pady=(0, p(15)))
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
        # Tk stipples disabled bitmap buttons. Leave the control disabled and show a clean progress label.
        if hasattr(self, 'button_face'):
            self.cover.itemconfigure(self.glint, state='hidden')
            self.go.place_forget()
            self.cover.create_image(self.px(193), self.px(376), image=self.button_face, tags='working')
            self.cover.create_text(self.px(193), self.px(375), text=message, fill=INK,
                                   font=self.font(20, True), tags='working')
        else:
            self.go.config(text=message, bg=SURFACE, disabledforeground=WHITE)
        self.note.set('')
        for b in (self.go, self.setting, self.check, self.log_btn):
            b.config(state='disabled')

        def wait():
            if box.empty():
                self.root.after(60, wait)
                return
            self.busy = False
            if hasattr(self, 'button_face'):
                self.cover.delete('working')
                self.place_start()
            else:
                self.go.config(text='▶   启动游戏', bg=GOLD)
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
