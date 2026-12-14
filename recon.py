"""Recon run: install Zad al-Rouh on the emulator, open it, walk the main tabs and
save a screenshot plus the visible text at each stop, so the performance script can
be written against the real screens."""
import os
import re
import subprocess as sp
import time

PKG = 'com.quran.trial'
ACT = PKG + '/.MainActivity'
APK = os.environ.get('APK', 'zad.apk')
OUT = os.path.abspath('out')
SHOTS = os.path.join(OUT, 'shots')
os.makedirs(SHOTS, exist_ok=True)
LOG = open(os.path.join(OUT, 'recon-log.txt'), 'w', encoding='utf-8')
W, H = 1080, 1920


def log(msg):
    line = 'T+%7.2f  %s' % (time.monotonic() - T0, msg)
    print(line, flush=True)
    LOG.write(line + '\n')
    LOG.flush()


T0 = time.monotonic()


def sh(c, t=180):
    p = sp.run(['adb', 'shell', c], capture_output=True, text=True, timeout=t)
    return (p.stdout or '') + (p.stderr or '')


def dump():
    sh('uiautomator dump /sdcard/ui.xml')
    return sh('cat /sdcard/ui.xml')


def nodes(xml):
    out = []
    for m in re.finditer(r'<node[^>]*>', xml):
        tag = m.group(0)
        t = re.search(r'text="([^"]*)"', tag)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', tag)
        if t and t.group(1).strip() and b:
            x1, y1, x2, y2 = map(int, b.groups())
            out.append((t.group(1), (x1 + x2) // 2, (y1 + y2) // 2))
    return out


def texts(xml):
    return [n[0] for n in nodes(xml)]


def shot(name):
    sh('screencap -p /sdcard/%s.png' % name)
    sp.run(['adb', 'pull', '/sdcard/%s.png' % name, os.path.join(SHOTS, name + '.png')],
           capture_output=True)
    log('shot %s' % name)


def tap_text(label, timeout=25):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        for t, x, y in nodes(dump()):
            if t.strip() == label:
                sh('input tap %d %d' % (x, y))
                log('tap %r at %d,%d' % (label, x, y))
                return True
        time.sleep(1.0)
    log('NOT FOUND: %r' % label)
    return False


def main():
    log(sh('getprop ro.build.version.release').strip())
    log(sp.run(['adb', 'install', '-r', APK], capture_output=True, text=True).stdout.strip())
    sh('settings put global window_animation_scale 0')
    sh('settings put global transition_animation_scale 0')
    sh('settings put global animator_duration_scale 0')
    sh('pm grant %s android.permission.ACCESS_FINE_LOCATION' % PKG)
    sh('pm grant %s android.permission.POST_NOTIFICATIONS' % PKG)
    sh('am start -n ' + ACT)
    for i in range(40):
        time.sleep(2)
        t = texts(dump())
        if t:
            log('after %ds: %s' % (2 * (i + 1), ' | '.join(t)[:300]))
        if any('القرآن' in x for x in t):
            break
    time.sleep(3)
    shot('01-main')
    log('main texts: ' + ' | '.join(texts(dump()))[:600])

    for i, label in enumerate(['الأذكار', 'السبحة', 'المواقيت', 'القبلة', 'الإعدادات', 'القرآن']):
        if tap_text(label):
            time.sleep(2.5)
            shot('%02d-%s' % (i + 2, label))
            log('%s texts: %s' % (label, ' | '.join(texts(dump()))[:600]))

    log('DONE')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        import traceback
        log('FAILED\n' + traceback.format_exc())
