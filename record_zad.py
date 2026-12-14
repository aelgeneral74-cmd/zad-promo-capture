"""Drive the real Zad al-Rouh app on an Android 14 emulator and screen-record it.

Writes out/promo.mp4 and out/promo-log.txt with MARKJSON lines giving each beat's
offset from the start of the recording, so the edit can cut on exact frames.
Every beat is best-effort: a beat that cannot be reached is logged and skipped so
one stubborn screen never costs the whole recording.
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


def texts(root=None):
    root = root if root is not None else dump()
    out = []
    for n in root.iter('node'):
        v = (n.get('text') or n.get('content-desc') or '').strip()
        if v:
            out.append(v)
    return out


def center(n):
    x1, y1, x2, y2 = map(int, re.findall(r'-?\d+', n.get('bounds', '[0,0][0,0]')))
    return (x1 + x2) // 2, (y1 + y2) // 2


def tapn(n):
    x, y = center(n)
    sh('input tap %d %d' % (x, y))
    log('tap %r at %d,%d' % (n.get('text') or n.get('content-desc'), x, y))


def wait(needle, timeout=20, contains=False):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        n = find(dump(), needle, contains)
        if n is not None:
            return n
        time.sleep(0.4)
    return None


def swipe_up(ms=300):
    sh('input swipe %d %d %d %d %d' % (W // 2, int(H * 0.70), W // 2, int(H * 0.34), ms))
    time.sleep(0.6)


def swipe_down(ms=300):
    sh('input swipe %d %d %d %d %d' % (W // 2, int(H * 0.34), W // 2, int(H * 0.70), ms))
    time.sleep(0.6)


def scroll_top(n=4):
    for _ in range(n):
        swipe_down()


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


NAV = {'الإعدادات': 108, 'الأذكار': 327, 'القبلة': 540, 'المواقيت': 753, 'القرآن': 966}


def nav(label):
    x = NAV[label]
    sh('input tap %d %d' % (x, 2266))
    log('nav %r at %d,2266' % (label, x))
    time.sleep(0.6)


def unblock():
    """Dismiss a system ANR/crash dialog if one is covering the app."""
    t = ' | '.join(texts())
    if 'isn\'t responding' in t or 'Responding' in t or 'Wait' in t:
        for label in ('Wait', 'Close app'):
            n = wait(label, 2)
            if n is not None:
                tapn(n)
                log('dismissed a system dialog with %r' % label)
                time.sleep(1.5)
                return


def tap_text(label, timeout=12, contains=False):
    n = wait(label, timeout, contains)
    if n is None:
        log('MISS %r — on screen: %s' % (label, ' | '.join(texts())[:400]))
        return False
    tapn(n)
    return True


def back_to_app():
    sh('am force-stop ' + PKG, check=False)
    time.sleep(1.0)
    sh('am start -n ' + ACT, check=False)
    time.sleep(3.5)
    scroll_top()


def run():
    log(adb('install', '-r', APK, check=True).strip())
    for perm in ('android.permission.ACCESS_FINE_LOCATION',
                 'android.permission.ACCESS_COARSE_LOCATION',
                 'android.permission.POST_NOTIFICATIONS'):
        sh('pm grant %s %s' % (PKG, perm), check=False)
    sh('settings put global window_animation_scale 0')
    sh('settings put global transition_animation_scale 0')
    sh('settings put global animator_duration_scale 0')
    sh('settings put global hide_error_dialogs 1')
    sh('settings put secure anr_show_background 0')
    log(adb('emu', 'geo', 'fix', '31.2001', '29.9187', check=False).strip())
    time.sleep(2)

    sh('am start -n ' + ACT, check=False)
    wait('تلاوة تُطمئن وذِكر يؤنس', 200, contains=True)
    unblock()

    # the times list only fills once a calculation method is set, and the
    # control for it is the row «طريقة غير محددة» on the prayer screen itself
    nav('المواقيت')
    time.sleep(2.5)
    log('prayer setup: ' + ' | '.join(texts())[:300])
    if tap_text('استخدام موقع الهاتف', 8, contains=True):
        time.sleep(5.0)
    log('after location: ' + ' | '.join(texts())[:300])
    opened = tap_text('طريقة غير محددة', 8, contains=True)
    if not opened:
        opened = tap_text('طريقة الحساب', 5, contains=True)
    if opened:
        time.sleep(2.5)
        log('method sheet: ' + ' | '.join(texts())[:600])
        picked = False
        for label in ('الهيئة المصرية العامة للمساحة', 'أم القرى',
                      'رابطة العالم الإسلامي', 'أمريكا الشمالية', 'دبي', 'كراتشي'):
            if tap_text(label, 3, contains=True):
                picked = True
                time.sleep(3.0)
                break
        log('method picked: %s | %s' % (picked, ' | '.join(texts())[:500]))
    else:
        log('MISS the method row — on screen: ' + ' | '.join(texts())[:400])
    ready = False
    for _ in range(6):
        now = ' | '.join(texts())
        if 'الفجر' in now and 'المغرب' in now:
            ready = True
            break
        time.sleep(1.5)
    log('prayer list ready before recording: %s' % ready)
    sh('input keyevent 4', check=False)
    time.sleep(1.2)
    nav('القرآن')
    time.sleep(2.0)
    log('back on main: ' + ' | '.join(texts())[:200])
    time.sleep(3.0)

    rec_start()
    time.sleep(2.6)
    mark('main')

    # ---- choosing a reciter, then a short surah ----------------------------
    unblock()
    if tap_text('مشاري العفاسي', 10, contains=True):
        time.sleep(2.2)
        mark('reciter')
        log('reciter sheet: ' + ' | '.join(texts())[:300])

        for _ in range(14):
            if find(dump(), 'الكوثر', contains=True) is not None:
                break
            swipe_up()
        if tap_text('الكوثر', 6, contains=True):
            time.sleep(5.0)
            mark('surah')
            t = texts()
            log('surah screen: ' + ' | '.join(t)[:400])
            title = ''
            for i, v in enumerate(t):
                if 'القرآن الكريم' == v and i + 1 < len(t):
                    title = t[i + 1]
                    break
            log('player title: %r' % title)
            end_t = time.monotonic() + 70
            while time.monotonic() < end_t:
                now = ' | '.join(texts())
                if 'الكافرون' in now and 'الكوثر' not in now:
                    mark('auto_next')
                    log('auto advanced: ' + now[:300])
                    break
                time.sleep(1.5)
            time.sleep(2.5)
            sh('input keyevent 4', check=False)
            time.sleep(1.5)
            sh('input keyevent 4', check=False)
            time.sleep(1.5)

    # ---- prayer times -------------------------------------------------------
    unblock()
    nav('المواقيت')
    time.sleep(2.5)
    log('prayer screen: ' + ' | '.join(texts())[:400])
    if tap_text('استخدام موقع الهاتف', 6, contains=True):
        time.sleep(4.5)
    now = ' | '.join(texts())
    if 'الفجر' in now and 'المغرب' in now:
        mark('prayer')
        log('prayer times ok: ' + now[:600])
    else:
        mark('prayer_empty')
        log('PRAYER EMPTY: ' + now[:600])
    time.sleep(2.5)

    # ---- qibla --------------------------------------------------------------
    unblock()
    nav('القبلة')
    time.sleep(3.0)
    if tap_text('تحديد الموقع', 6, contains=True):
        time.sleep(3.5)
    mark('qibla')
    log('qibla: ' + ' | '.join(texts())[:400])
    time.sleep(2.5)

    # ---- adhkar -------------------------------------------------------------
    unblock()
    nav('الأذكار')
    time.sleep(2.5)
    if tap_text('أذكار الصباح والمساء', 8, contains=True):
        time.sleep(3.5)
    mark('adhkar')
    log('adhkar: ' + ' | '.join(texts())[:400])
    time.sleep(2.5)

    # ---- adhan notifications and the in-app update --------------------------
    unblock()
    nav('الإعدادات')
    time.sleep(2.0)
    if tap_text('تنبيهات الأذان', 5, contains=True):
        time.sleep(2.5)
        mark('adhan')
        log('adhan: ' + ' | '.join(texts())[:300])
    for _ in range(4):
        if find(dump(), 'تحديث التطبيق', contains=True) is not None:
            break
        swipe_up()
    if tap_text('تحديث التطبيق', 5, contains=True):
        time.sleep(5.0)
        mark('update')
        log('update: ' + ' | '.join(texts())[:400])
    else:
        log('MISS update — settings shows: ' + ' | '.join(texts())[:400])
        mark('update_miss')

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
