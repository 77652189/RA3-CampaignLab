"""The CampShell desktop shortcut and its icon (ADR 0014: the shell is started by its own way, the retail game and its
shortcuts are never touched).

  python -I -X utf8 lab/core/gameside/launcher.py            -> Mods\\CampShell\\CampShell.ico
  python -I -X utf8 lab/core/gameside/launcher.py --desktop  ... and the shortcut on the desktop (its own file, created or replaced)
  python -I -X utf8 lab/core/gameside/launcher.py --icon-only <png>   the icon's master picture, to look at

The shortcut opens the launcher's window, `pythonw play.py gui --game steam` of this checkout (launcher.md R5 E1: the
freshness check, the injector, the edition in its 设置 page); the old HTA (two buttons, no injection) is retired (D251).
It needs this machine's Python and this checkout, so it is for the developer's own machine only (launcher.md item 20).

The icon follows retail's and Uprising's: a red star with the cream points between, a disc in the middle; ours has the
ice-blue disc and a snowflake (the A4 festival), and no lettering.
"""
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'lab', 'campaign'))
import labpaths                                         # noqa: E402

MOD = 'CampShell'
SHORTCUT = '红警3 · 战役实验室'
OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Red Alert 3', 'Mods', MOD)
ICON_SIZES = [256, 128, 64, 48, 32, 24, 16]


# ---- the icon ------------------------------------------------------------------------------------------------------

def draw_icon(size=1024):
    """The icon's master picture (RGBA, `size` square): drawn at twice the size and scaled down for smooth edges."""
    from PIL import Image, ImageDraw, ImageFilter
    S = 2048
    k = S / 1024
    cx, cy = 512 * k, 545 * k
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    up = -math.pi / 2

    def xy(r, a):
        return (cx + r * k * math.cos(a), cy + r * k * math.sin(a))

    # the cream points between the red ones (shorter), lit from the upper left
    for i in range(5):
        a = up + math.pi / 5 + i * 2 * math.pi / 5
        tip, l, r = xy(380, a), xy(190, a - math.pi / 5), xy(190, a + math.pi / 5)
        d.polygon([tip, l, (cx, cy)], fill=(214, 190, 128, 255), outline=(40, 25, 10, 255))
        d.polygon([tip, r, (cx, cy)], fill=(244, 228, 176, 255), outline=(40, 25, 10, 255))
    # the red star: five long points, each half in its own shade
    for i in range(5):
        a = up + i * 2 * math.pi / 5
        tip, l, r = xy(505, a), xy(215, a - math.pi / 5), xy(215, a + math.pi / 5)
        d.polygon([tip, l, (cx, cy)], fill=(150, 18, 20, 255), outline=(30, 8, 8, 255))
        d.polygon([tip, r, (cx, cy)], fill=(214, 40, 34, 255), outline=(30, 8, 8, 255))
    for i in range(5):                                  # a thin cream ridge along each red point
        a = up + i * 2 * math.pi / 5
        d.line([xy(495, a), xy(250, a)], fill=(255, 196, 150, 255), width=int(5 * k))
    # the disc: a cream ring, the ice-blue face, a gloss on its upper half
    R = 300
    d.ellipse([cx - R * k, cy - R * k, cx + R * k, cy + R * k], fill=(246, 232, 190, 255), outline=(40, 25, 10, 255), width=int(5 * k))
    r = 268
    face = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    fd = ImageDraw.Draw(face)
    for step in range(int(r * k), 0, -2):               # a radial gradient, lighter toward the upper centre
        t = step / (r * k)
        fd.ellipse([cx - step, cy - step * 0.98 + (1 - t) * 40 * k, cx + step, cy + step * 1.02 + (1 - t) * 40 * k],
                   fill=(int(40 + 70 * (1 - t)), int(95 + 100 * (1 - t)), int(170 + 70 * (1 - t)), 255))
    mask = Image.new('L', (S, S), 0)
    ImageDraw.Draw(mask).ellipse([cx - r * k, cy - r * k, cx + r * k, cy + r * k], fill=255)
    img.paste(face, (0, 0), mask)
    gloss = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(gloss).ellipse([cx - 235 * k, cy - 262 * k, cx + 235 * k, cy - 20 * k], fill=(255, 255, 255, 70))
    gloss.putalpha(Image.composite(gloss.getchannel('A'), Image.new('L', (S, S), 0), mask))
    img.alpha_composite(gloss)
    d = ImageDraw.Draw(img)
    # the snowflake: six arms, each with two pairs of side branches
    white = (255, 255, 255, 255)
    for i in range(6):
        a = up + i * math.pi / 3
        d.line([(cx, cy), xy(190, a)], fill=white, width=int(26 * k))
        for dist, ln in ((95, 78), (150, 48)):
            for side in (-1, 1):
                base = xy(dist, a)
                end = (base[0] + ln * k * math.cos(a + side * math.pi / 3), base[1] + ln * k * math.sin(a + side * math.pi / 3))
                d.line([base, end], fill=white, width=int(18 * k))
        tipx = xy(190, a)
        d.ellipse([tipx[0] - 13 * k, tipx[1] - 13 * k, tipx[0] + 13 * k, tipx[1] + 13 * k], fill=white)
    d.ellipse([cx - 22 * k, cy - 22 * k, cx + 22 * k, cy + 22 * k], fill=white)
    shadow = img.filter(ImageFilter.GaussianBlur(10))   # a soft drop shadow so the star stands off any desktop
    back = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    back.paste((0, 0, 0, 110), (int(6 * k), int(12 * k)), shadow.getchannel('A'))
    back.alpha_composite(img)
    return back.resize((size, size), Image.LANCZOS)


def write_icon(path):
    master = draw_icon(512)
    master.save(path, format='ICO', sizes=[(s, s) for s in ICON_SIZES])
    return path


# ---- the shortcut --------------------------------------------------------------------------------------------------

def shortcut_target(python=sys.executable):
    """(program, arguments, working folder) of the shortcut: the windowless Python beside `python` runs play.py gui."""
    pyw = os.path.join(os.path.dirname(python), 'pythonw.exe')
    return pyw, f'"{os.path.join(HERE, "gameside/play.py")}" gui --game steam', HERE


def desktop_shortcut(ico):
    """Create (or replace) the shortcut file on the desktop, named SHORTCUT: our icon, the launcher's window.
    Only this file is written: retail's shortcuts are not read or changed."""
    pyw, args, wd = shortcut_target()
    if not os.path.isfile(pyw):
        raise SystemExit(f'launcher: no pythonw.exe beside {sys.executable}')
    script = os.path.join(os.environ.get('TEMP', '.'), 'campshell_lnk.ps1')
    with open(script, 'w', encoding='utf-8-sig') as f:
        f.write('$desk = [Environment]::GetFolderPath("Desktop")\n'
                f'$lnk = Join-Path $desk "{SHORTCUT}.lnk"\n'
                '$sh = New-Object -ComObject WScript.Shell\n'
                '$s = $sh.CreateShortcut($lnk)\n'
                f'$s.TargetPath = "{pyw}"\n'
                f"$s.Arguments = '{args}'\n"
                f'$s.WorkingDirectory = "{wd}"\n'
                f'$s.IconLocation = "{ico},0"\n'
                '$s.Description = "红警3 战役实验室：CampShell mod 的专用启动方式，不影响原版"\n'
                '$s.Save()\n'
                'Write-Output $lnk\n')
    r = subprocess.run(['pwsh', '-NoProfile', '-File', script], capture_output=True)       # (console code page output: bytes)
    if r.returncode:
        raise SystemExit('launcher: shortcut not created: ' + (r.stderr or r.stdout).decode('gbk', 'replace').strip()[-300:])
    old = os.path.join(OUT, f'Play_{MOD}.hta')          # the retired HTA (and its edition memory): the shortcut no longer opens it
    for f in (old, os.path.join(OUT, 'last_edition.txt')):
        if os.path.exists(f):
            os.remove(f)
    return r.stdout.decode('gbk', 'replace').strip()


def main():
    if len(sys.argv) > 2 and sys.argv[1] == '--icon-only':
        draw_icon(512).save(sys.argv[2])
        print(sys.argv[2])
        return
    os.makedirs(OUT, exist_ok=True)
    ico = write_icon(os.path.join(OUT, f'{MOD}.ico'))
    print('icon    ', ico)
    if '--desktop' in sys.argv:
        print('shortcut', desktop_shortcut(ico))


if __name__ == '__main__':
    main()
