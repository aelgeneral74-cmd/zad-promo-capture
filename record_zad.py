"""Drive the real Zad al-Rouh app on an Android 14 emulator and screen-record it.

Writes out/promo.mp4 and out/promo-log.txt with MARKJSON lines giving each beat's
offset from the start of the recording, so the edit can cut on exact frames.
"""
import json
import os
import re
import subprocess as sp
import time
import traceback
import xml.etree.ElementTree as ET

PKG = 'com.quran.trial'
ACT = PKG + '/.MainActivity'
APK = os.environ.get('APK', 'zad.apk')
OUT = os.path.abspath('out')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'promo-log.txt'), 'w', encoding='utf-8')
T0 = time.monotonic()
REC0 = None
W, H = 1080, 1920


def log(msg):
    line = 'T+%7.2f  %s' % (time.monotonic() - T0, msg)
    print(line, flush=True)
    LOG.write(line + '\n')
    LOG.flush()


def mark(name):
    t = time.monotonic() - REC0 if REC0 else 0.0
    log('beat ' + name)
    line = 'MARKJSON ' + json.dumps({'name': name, 't': round(t, 2)})
    print(line, flush=True)
    LOG.write(line + '\n')
    LOG.flush()


def adb(*a, timeout=300, check=False):
    p = sp.run(['adb'] + [str(x) for x in a], stdout=sp.PIPE, stderr=sp.STDOUT,
               text=True, timeout=timeout)
    if check and p.returncode:
        raise RuntimeError('adb ' + ' '.join(map(str, a)) + ': ' + p.stdout[-900:])
    return p.stdout


def sh(c, **kw):
    return adb('shell', c, **kw)


def dump():
    sh('uiautomator dump /sdcard/ui.xml', check=False)
    s = sh('cat /sdcard/ui.xml', check=False)
    try:
        return ET.fromstring(s[s.index('<?xml'):])
    except Exception:
        return ET.Element('hierarchy')


def _on_screen(n):
    try:
        x1, y1, x2, y2 = map(int, re.findall(r'-?\d+', n.get('bounds', '')))
    except Exception:
        return False
    return (x2 - x1) > 1 and (y2 - y1) > 1 and y1 < H and y2 > 0 and x1 < W and x2 > 0


def find(root, needle, contains=False):
    for n in root.iter('node'):
        for attr in ('text', 'content-desc'):
            v = n.get(attr) or ''
            hit = (needle in v) if contains else (v.strip() == needle)
            if hit and _on_screen(n):
                return n
    return None


def center(n):
    x1, y1, x2, y2 = map(int, re.findall(r'-?\d+', n.get('bounds', '[0,0][0,0]')))
    return (x1 + x2) // 2, (y1 + y2) // 2


def tapn(n):
    x, y = center(n)
    sh('input tap %d %d' % (x, y))
    log('tap %r at %d,%d' % (n.get('text') or n.get('content-desc'), x, y))


def wait(needle, timeout=45, contains=False):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        n = find(dump(), needle, contains)
        if n is not None:
            return n
        time.sleep(0.4)
    raise RuntimeError('UI never showed: ' + needle)


def wait_soft(needle, timeout=8, contains=False):
    try:
        return wait(needle, timeout, contains)
    except RuntimeError:
        return None


def swipe_up(ms=320):
    sh('input swipe %d %d %d %d %d' % (W // 2, int(H * 0.74), W // 2, int(H * 0.30), ms))
    time.sleep(0.7)


def swipe_down(ms=320):
    sh('input swipe %d %d %d %d %d' % (W // 2, int(H * 0.30), W // 2, int(H * 0.74), ms))
    time.sleep(0.7)


def scroll_top(n=6):
    for _ in range(n):
        swipe_down()


def on_screen(n):
    x, y = center(n)
    return int(H * 0.10) < y < int(H * 0.90) and 0 < x < W


def scroll_down_to(needle, tries=8, contains=False):
    for _ in range(tries):
        n = find(dump(), needle, contains)
        if n is not None and on_screen(n):
            return n
        swipe_up()
    raise RuntimeError('UI never showed after scrolling: ' + needle)


def rec_start():
    global REC0
    sh('rm -f /sdcard/promo.mp4', check=False)
    sp.Popen(['adb', 'shell', 'screenrecord', '--bit-rate', '12000000',
              '--time-limit', '300', '/sdcard/promo.mp4'])
    time.sleep(2.0)
    REC0 = time.monotonic()
    log('screen recording started')


def rec_stop():
    sh('pkill -INT screenrecord', check=False)
    time.sleep(4.0)
    adb('pull', '/sdcard/promo.mp4', os.path.join(OUT, 'promo.mp4'), check=True)
    log('pulled the recording')


def back_to_app():
    sh('am force-stop ' + PKG, check=False)
    time.sleep(1.0)
    sh('am start -n ' + ACT, check=False)
    time.sleep(3.0)
    scroll_top()


def run():
    # ---- device setup -------------------------------------------------------
    log(adb('install', '-r', APK, check=True).strip())
    for perm in ('android.permission.ACCESS_FINE_LOCATION',
                 'android.permission.ACCESS_COARSE_LOCATION',
                 'android.permission.POST_NOTIFICATIONS'):
        sh('pm grant %s %s' % (PKG, perm), check=False)
    sh('settings put global window_animation_scale 0')
    sh('settings put global transition_animation_scale 0')
    sh('settings put global animator_duration_scale 0')
    # a real place, so the prayer times and the qibla have something to show
    log(adb('emu', 'geo', 'fix', '31.2001', '29.9187', check=False).strip())
    time.sleep(2)

    sh('am start -n ' + ACT, check=False)
    wait('تلاوة تُطمئن وذِكر يؤنس', 120, contains=True)
    time.sleep(3.0)

    # ---- recording starts on the main screen --------------------------------
    rec_start()
    time.sleep(2.6)
    mark('main')

    # ---- choosing a reciter -------------------------------------------------
    tapn(wait('مشاري العفاسي'))
    time.sleep(2.4)
    mark('reciter')

    # ---- the surah, word by word -------------------------------------------
    tapn(scroll_down_to('الفاتحة'))
    time.sleep(3.0)
    mark('surah')
    time.sleep(2.5)

    # ---- full player, then let it run to the next surah ---------------------
    full = wait_soft('فتح شاشة التشغيل', 6) or wait_soft('فتح شاشة التشغيل الكاملة', 6)
    if full is not None:
        tapn(full)
        time.sleep(2.2)
    mark('player_full')
    # nudge the scrubber to the end of the surah so the auto-advance comes quickly
    sh('input swipe %d %d %d %d 400' % (int(W * 0.50), int(H * 0.86), int(W * 0.92), int(H * 0.86)),
       check=False)
    time.sleep(6.0)
    mark('auto_next')
    time.sleep(2.5)

    # ---- prayer times -------------------------------------------------------
    back_to_app()
    tapn(wait('المواقيت'))
    time.sleep(2.5)
    loc = wait_soft('استخدام موقع الهاتف', 5)
    if loc is not None:
        tapn(loc)
        time.sleep(3.5)
    mark('prayer')
    time.sleep(2.5)
    adhan = wait_soft('تنبيهات الأذان', 4, contains=True)
    if adhan is not None:
        tapn(adhan)
        time.sleep(2.5)
        mark('adhan')

    # ---- qibla --------------------------------------------------------------
    tapn(wait('القبلة'))
    time.sleep(3.0)
    q = wait_soft('تحديد الموقع', 5)
    if q is not None:
        tapn(q)
        time.sleep(3.0)
    mark('qibla')
    time.sleep(2.5)

    # ---- adhkar -------------------------------------------------------------
    tapn(wait('الأذكار'))
    time.sleep(2.5)
    tapn(scroll_down_to('أذكار الصباح والمساء'))
    time.sleep(3.5)
    mark('adhkar')
    time.sleep(2.5)

    # ---- in-app update ------------------------------------------------------
    tapn(wait('الإعدادات'))
    time.sleep(2.0)
    tapn(scroll_down_to('تحديث التطبيق', tries=6))
    time.sleep(4.0)
    mark('update')
    time.sleep(2.5)

    rec_stop()


if __name__ == '__main__':
    try:
        run()
        log('DONE')
    except Exception:
        log('FAILED\n' + traceback.format_exc())
        try:
            rec_stop()
        except Exception:
            log('could not stop the recorder:\n' + traceback.format_exc())
        raise
