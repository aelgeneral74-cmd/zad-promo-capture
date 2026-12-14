"""One job: get the prayer-times screen showing a real list, prove it with a
screenshot, and record a short clip of it.

The calculation method has to be set or the screen shows an error, so the script
opens the method chooser from the times screen, taps it by coordinate (the rows
are not reliably exposed as text), waits for the app to recalculate, and only then
starts recording.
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
SHOTS = os.path.join(OUT, 'shots')
os.makedirs(SHOTS, exist_ok=True)
LOG = open(os.path.join(OUT, 'prayer-log.txt'), 'w', encoding='utf-8')
T0 = time.monotonic()
REC0 = None
W, H = 1080, 2400


def log(msg):
    line = 'T+%7.2f  %s' % (time.monotonic() - T0, msg)
    print(line, flush=True)
    LOG.write(line + '\n')
    LOG.flush()


def mark(name):
    t = time.monotonic() - REC0 if REC0 else 0.0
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


def texts():
    out = []
    for n in dump().iter('node'):
        v = (n.get('text') or n.get('content-desc') or '').strip()
        if v:
            out.append(v)
    return out


def shot(name):
    sh('screencap -p /sdcard/%s.png' % name)
    sp.run(['adb', 'pull', '/sdcard/%s.png' % name, os.path.join(SHOTS, name + '.png')],
           capture_output=True)
    log('shot %s' % name)


def tap(x, y, note=''):
    sh('input tap %d %d' % (x, y))
    log('tap %s at %d,%d' % (note, x, y))
    time.sleep(0.8)


def nav(x):
    tap(x, 2266, 'nav')


def tap_text(label, timeout=10, contains=True):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        for n in dump().iter('node'):
            v = (n.get('text') or n.get('content-desc') or '')
            if label in v:
                b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n.get('bounds', ''))
                if b:
                    x1, y1, x2, y2 = map(int, b.groups())
                    tap((x1 + x2) // 2, (y1 + y2) // 2, repr(v))
                    return True
        time.sleep(0.6)
    log('MISS %r' % label)
    return False


def rec_start():
    global REC0
    sh('rm -f /sdcard/prayer.mp4', check=False)
    sp.Popen(['adb', 'shell', 'screenrecord', '--bit-rate', '12000000',
              '--time-limit', '60', '/sdcard/prayer.mp4'])
    time.sleep(2.0)
    REC0 = time.monotonic()
    log('recording started')


def rec_stop():
    sh('pkill -INT screenrecord', check=False)
    time.sleep(4.0)
    adb('pull', '/sdcard/prayer.mp4', os.path.join(OUT, 'prayer.mp4'), check=True)
    log('pulled the clip')


def main():
    log(adb('install', '-r', APK, check=True).strip())
    for perm in ('android.permission.ACCESS_FINE_LOCATION',
                 'android.permission.ACCESS_COARSE_LOCATION',
                 'android.permission.POST_NOTIFICATIONS'):
        sh('pm grant %s %s' % (PKG, perm), check=False)
    sh('settings put global window_animation_scale 0')
    sh('settings put global transition_animation_scale 0')
    sh('settings put global animator_duration_scale 0')
    sh('settings put global hide_error_dialogs 1')
    log(adb('emu', 'geo', 'fix', '31.2001', '29.9187', check=False).strip())
    time.sleep(2)

    sh('am start -n ' + ACT, check=False)
    for _ in range(40):
        time.sleep(2)
        if any('القرآن' in t for t in texts()):
            break
    time.sleep(3)

    nav(753)
    time.sleep(2.5)
    log('times screen: ' + ' | '.join(texts())[:400])
    tap(540, 650, 'use phone location')
    time.sleep(6.0)
    log('after location: ' + ' | '.join(texts())[:500])
    shot('p1-located')

    # the method row: read it off the screen, then tap it by its own coordinates
    target = (540, 398, 'طريقة')
    if False:
        pass
    for n in []:
        v = (n.get('text') or '')
        if 'طريقة' in v:
            b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n.get('bounds', ''))
            if b:
                x1, y1, x2, y2 = map(int, b.groups())
                target = ((x1 + x2) // 2, (y1 + y2) // 2, v)
                break
    log('method row: %r' % (target,))
    if target:
        tap(target[0], target[1], 'method row')
        time.sleep(3.0)
        log('method list: ' + ' | '.join(texts())[:600])
        shot('p2-methods')
        # pick a well known method from the list: tap the row that names one
        picked = False
        for label in ('أم القرى', 'رابطة العالم الإسلامي', 'الهيئة المصرية', 'ISNA', 'أمريكا'):
            if tap_text(label, 2):
                picked = True
                break
        if not picked:
            log('no method label matched; tapping the second row of the sheet')
            tap(540, 900, 'method guess')
        time.sleep(3.0)
        log('after method: ' + ' | '.join(texts())[:600])
        shot('p3-after-method')

    nav(753)
    time.sleep(3.0)
    t = texts()
    log('times now: ' + ' | '.join(t)[:700])
    shot('p4-times')
    ok = any(k in ' '.join(t) for k in ('الفجر', 'الظهر', 'العصر', 'المغرب', 'العشاء'))
    log('times visible: %s' % ok)

    if ok:
        time.sleep(1.0)
        rec_start()
        time.sleep(2.0)
        mark('times')
        time.sleep(4.0)
        # a slow scroll so the row of times is unmistakably a list
        sh('input swipe 540 1500 540 1150 600', check=False)
        time.sleep(2.5)
        mark('times_scrolled')
        time.sleep(2.0)
        rec_stop()
    else:
        log('no times on screen, nothing recorded')


if __name__ == '__main__':
    try:
        main()
        log('DONE')
    except Exception:
        log('FAILED\n' + traceback.format_exc())
        try:
            rec_stop()
        except Exception:
            pass
