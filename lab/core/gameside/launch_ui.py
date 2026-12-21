"""Native, offline campaign launcher. The existing play module owns settings, checks and the game session."""
import json
import os
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import messagebox

BG, SURFACE, HOVER = '#0d1620', '#1d2b39', '#314556'
WHITE, SOFT, MUTED = '#faf8f2', '#d6dfe8', '#a6b6c5'
GOLD, INK, GREEN = '#f3cc8a', '#241e16', '#86dfb5'
SCENES = (('time', '布鲁塞尔', '原子球塔'), ('bay', '旧金山', '金门大桥'),
          ('rail', '西伯利亚', '雪原列车'), ('tide', '宫岛', '严岛神社'),
          ('greenwich', '伦敦', '格林尼治天文台'), ('festival', '札幌', '雪祭游行'))
COVERS = Path(__file__).with_name('covers')
# The story outline describes the entire campaign. Only installed missions can be started in game.
CAMPAIGNS = (
    ('A', '盟军', 'bay', '#95c9fc', (
        ('金门不锁', '旧金山'), ('坝上风云', '内华达'), ('格林尼治时差', '伦敦'),
        ('冰雕里的兵', '札幌'), ('巴拿马之锁', '巴拿马运河'), ('古代的服务器', '英格兰'),
        ('鹰派', '尼亚加拉瀑布'), ('海上发布会', '北大西洋'), ('布鲁塞尔，1927', '布鲁塞尔'))),
    ('S', '苏联', 'rail', '#ff9886', (
        ('破冰', '贝加尔湖'), ('西伯利亚快车', '西伯利亚大铁路'), ('通古斯之谜', '通古斯'),
        ('科学城', '新西伯利亚'), ('关门', '巴拿马运河'), ('时间卫星', '拜科努尔'),
        ('红场上的金主', '莫斯科'), ('火山下的工厂', '堪察加'), ('红色的 1927', '布鲁塞尔'))),
    ('J', '旭日帝国', 'tide', '#f3cc8a', (
        ('鹿与机甲', '奈良'), ('涨潮的鸟居', '宫岛'), ('白鹭城下', '姬路城'),
        ('金奖展品', '札幌'), ('敌人的敌人', '阿苏火山'), ('守陵人', '日光'),
        ('发射窗口', '拜科努尔'), ('金阁守卫', '京都'), ('一刀两断', '布鲁塞尔'))),
)


def installed_levels(path):
    # CampShell currently numbers Allied slots 1..9. Don't infer slots for other factions.
    try:
        levels = json.loads(path.read_text(encoding='utf-8-sig'))['levels']
        if isinstance(levels, dict):
            slots = {n.upper() for n in levels}
            slots.update('A' + n for n in '123456789' if n in levels)
            known = {f'{code}{n}' for code, *_, rows in CAMPAIGNS for n in range(1, len(rows)+1)}
            return slots & known if slots <= known | set('123456789') else None
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def wordmark(px):
    from PIL import Image, ImageDraw, ImageFont, ImageTk
    try:
        face = ImageFont.truetype('NotoSerifSC-VF.ttf', px(84)*2)
        face.set_variation_by_axes([660])
    except (OSError, ValueError, AttributeError):
        face = ImageFont.truetype('simsun.ttc', px(84)*2)
    w, h = px(376), px(108)
    mask = Image.new('L', (2*w, 2*h))
    draw = ImageDraw.Draw(mask)
    for i, char in enumerate('明日契约'):
        draw.text((px(49+92*i)*2, h), char, font=face, anchor='mm', fill=255)
    mask = mask.resize((w, h), Image.Resampling.LANCZOS)
    ink = Image.new('RGBA', (w, h))
    ink.paste('#050e19', (0, px(3), w, h+px(3)), mask)
    ink.paste('#866440', (0, px(1), w, h+px(1)), mask)
    ivory = Image.new('RGB', (w, h), '#fffaf0')
    shade = ImageDraw.Draw(ivory)
    for y in range(h//2, h):
        t = 2*y/h-1
        shade.line((0, y, w, y), (255, int(250-21*t), int(240-54*t)))
    ink.paste(ivory, (0, 0), mask)
    return ImageTk.PhotoImage(ink)


def gold_button(px):
    from PIL import Image, ImageDraw, ImageTk
    w, h = px(206), px(56)
    face = Image.new('RGB', (w, h))
    draw = ImageDraw.Draw(face)
    for y in range(h):
        t = y / h
        draw.line((0, y, w, y), (int(255-34*t), int(228-57*t), int(169-79*t)))
    draw.rectangle((0, 0, w-1, h-1), outline='#ffecbd')
    draw.rectangle((px(3), px(3), w-1-px(3), h-1-px(3)), outline='#ad7637')
    draw.line((0, h-2, w, h-2), fill='#885c33', width=px(2))
    return ImageTk.PhotoImage(face)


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
        self.preference = Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'RA3-CampaignLab' / 'pact-cover.txt'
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
        tk.Frame(self.home, height=1, bg='#726043').pack(fill='x')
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
        self.tiles = []
        self.title_art = None
        try:
            self.button_face = gold_button(p)
            self.title_art = wordmark(p)
        except (ImportError, OSError, tk.TclError):
            pass
        try:
            from PIL import Image, ImageTk
            with Image.open(COVERS / 'apollo.webp') as plane:
                self.jet = plane.resize((p(618), p(412)), Image.Resampling.LANCZOS)
                self.jet_image = ImageTk.PhotoImage(self.jet)
        except (ImportError, OSError, tk.TclError):
            pass
        try:
            from PIL import Image, ImageTk
            from gameside import launcher
            self.mark = ImageTk.PhotoImage(launcher.draw_icon(256).resize((p(34), p(34)), Image.Resampling.LANCZOS))
            c.create_image(p(53), p(43), image=self.mark, anchor='w')
        except (ImportError, OSError, tk.TclError):
            pass
        try:
            from PIL import Image, ImageTk
            for file, _, _ in SCENES:
                with Image.open(COVERS / (file + '.jpg')) as src:
                    thumb = ImageTk.PhotoImage(self.illustration(src, file, 72, 40))
                item = self.button(c, '', lambda i=len(self.tiles): self.select(i))
                item.config(image=thumb, bg=BG, activebackground=GOLD, padx=0, pady=0)
                item.thumb = thumb
                x = 54 + 83 * len(self.tiles)
                c.create_rectangle(p(x-1), p(508), p(x+75), p(552), outline='#607082', fill=BG)
                item.place(x=p(x), y=p(509), width=p(74), height=p(42))
                self.tiles.append(item)
        except (ImportError, OSError, tk.TclError):
            pass  # A missing optional illustration must not prevent launching the game.

        def text(x, y, caption, font, color):
            return c.create_text(p(x), p(y), anchor='w', text=caption, font=font, fill=color)

        text(98 if hasattr(self, 'mark') else 54, 43, '战役实验室', self.font(16, True), WHITE)
        c.create_line(p(197), p(36), p(197), p(51), fill='#8c9299')
        text(215, 44, 'RED ALERT 3', self.font(14, True, 'Bahnschrift'), SOFT)
        for x in (55, 359):
            c.create_line(p(x), p(145), p(x+53), p(145), fill=GOLD)
        c.create_text(p(234), p(145), text='T H E   T O M O R R O W   P A C T',
                      font=self.font(14, False, 'Georgia'), fill=GOLD)
        if self.title_art:
            c.create_image(p(46), p(213), anchor='w', image=self.title_art)
        else:
            text(49, 211, '明日契约', self.font(82, False, 'SimSun'), WHITE)
        for y, color in ((292, BG), (291, WHITE)):
            c.create_text(p(234), p(y), text='盟 军      ·      苏 联      ·      旭 日 帝 国',
                          font=self.font(17), fill=color)
        self.go = self.button(c, '▶   启动游戏', self.start, primary=True)
        self.go.configure(font=self.font(20, True))
        if hasattr(self, 'button_face'):
            self.go.configure(image=self.button_face, compound='center', bg=BG, activebackground=INK,
                              activeforeground=INK, disabledforeground=INK, padx=0, pady=0)
            for event, offset in [('<Enter>', -2), ('<Leave>', 0), ('<ButtonPress-1>', 2),
                                  ('<ButtonRelease-1>', 0), ('<FocusIn>', -2), ('<FocusOut>', 0)]:
                self.go.bind(event, lambda e, dy=offset: self.lift_button(dy))
            self.glint = c.create_line(p(60), p(399), p(252), p(399), fill=GOLD, state='hidden')
        self.place_start()
        c.create_rectangle(p(275), p(342), p(414), p(398), fill=BG, outline='#a59679')
        self.guide = self.button(c, '27 关总览   ›', self.overview)
        self.guide.configure(padx=0, pady=0, fg=WHITE)
        self.guide.place(x=p(276), y=p(343), width=p(137), height=p(54))
        self.caption = (text(53, 485, '', self.font(14), BG), text(53, 484, '', self.font(14), WHITE))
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
        self.go.place(x=p(54), y=p(342), width=p(206), height=p(56))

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
        if self.busy or i == self.scene or i >= len(self.tiles):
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
        for item in self.caption:
            c.itemconfig(item, text=f'{i+1:02}   /   {len(self.tiles):02}      {city}  ·  {site}')
        x = 54 + 83*i
        c.coords(self.focus, p(x-2), p(507), p(x+76), p(553))
        c.coords(self.tab, p(x+31), p(558), p(x+43), p(558), p(x+37), p(563))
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
        spec = Path(self.play.skudef(mod))
        data = spec.with_name(mod + '.big')
        ok = spec.is_file() and data.is_file()
        self.levels = installed_levels(spec.with_name('cnv_build.json')) if ok else set()
        state = '已安装' if ok else '未找到战役包'
        if ok and self.levels is not None:
            state += f' {len(self.levels)} 关'
        self.dot.config(fg=GREEN if ok else GOLD)
        self.status.config(text=f'{skin}    /    {mode}    /    {state}', fg=SOFT if ok else GOLD)
        if self.log:
            self.log_btn.pack(side='right', padx=self.px(12))
        self.go.focus_set()

    def open_log(self):
        try:
            os.startfile(self.log)
        except OSError:
            self.note.set('找不到本局日志目录')

    def panel(self, title, close=None, wide=False):
        p = self.px
        if self.back:
            self.sheet.destroy()
        self.home.pack_forget()
        self.back = close or self.show_home
        self.sheet = tk.Frame(self.root, bg=BG)
        self.sheet.pack(fill='both', expand=True)
        if not wide and hasattr(self, 'poster'):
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

    def illustration(self, src, name, width, height):
        from PIL import Image, ImageOps
        p = self.px
        small = ImageOps.fit(src, (p(width), p(height)), method=Image.Resampling.LANCZOS, centering=(.7, .45))
        if name == 'bay' and self.jet:
            w = min(width * .57, height * 1.4)
            plane = self.jet.resize((p(w), p(w * 2/3)), Image.Resampling.LANCZOS)
            small.paste(plane, (p(width*.96-w), p(height/2-w/3)), plane)
        return small

    def overview(self):
        p = self.px
        page = self.panel('', wide=True)
        self.label(page, '战役总览', 25, bold=True).place(x=p(117), y=0)
        self.label(page, '明日契约     /     3 个阵营     ·     27 关', 15, GOLD).place(relx=1, y=p(8), anchor='ne')
        for col, (code, side, scene, tone, chapters) in enumerate(CAMPAIGNS):
            c = tk.Canvas(page, bg='#15212e', highlightthickness=0)
            c.place(x=p(336*col), y=p(61), width=p(316), height=p(518))
            try:
                from PIL import Image, ImageTk
                with Image.open(COVERS / (scene + '.jpg')) as src:
                    c.banner = ImageTk.PhotoImage(self.illustration(src, scene, 316, 105))
                c.create_image(0, 0, image=c.banner, anchor='nw')
            except (ImportError, OSError, tk.TclError):
                pass
            c.create_line(0, p(105), p(316), p(105), fill=tone, width=p(2))
            c.create_text(p(17), p(136), text=side, font=self.font(21, True), fill=WHITE, anchor='w')
            count = sum(f'{code}{i}' in (self.levels or ()) for i in range(1, len(chapters)+1))
            state = f'已安装 {count} 关' if count else ('尚未安装' if code == 'A' else '规划中')
            c.create_text(p(298), p(136), text=state if self.levels is not None else '安装状态未知',
                          font=self.font(14), fill=tone, anchor='e')
            for i, (name, place) in enumerate(chapters, 1):
                y = 143 + i*39
                c.create_line(p(17), p(y-20), p(298), p(y-20), fill='#293746')
                c.create_text(p(18), p(y), text=f'{code}{i}', anchor='w',
                              fill=tone, font=self.font(14, True, 'Bahnschrift'))
                c.create_text(p(55), p(y), text=name, anchor='w', fill=WHITE, font=self.font(15))
                c.create_text(p(298), p(y), text=place, anchor='e', fill=MUTED, font=self.font(13))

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
            self.cover.create_image(self.px(157), self.px(370), image=self.button_face, tags='working')
            self.cover.create_text(self.px(157), self.px(369), text=message, fill=INK,
                                   font=self.font(20, True), tags='working')
        else:
            self.go.config(text=message, bg=SURFACE, disabledforeground=WHITE)
        self.note.set('')
        controls = self.go, self.guide, self.setting, self.check, self.log_btn
        for b in controls:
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
            for b in controls:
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
