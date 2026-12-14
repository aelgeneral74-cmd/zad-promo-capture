"""Recon: find the control that sets the prayer calculation method.

Nothing is recorded. Every screen is dumped into the log so the next capture
knows exactly which row to tap.
"""
import record_zad as R

def dump(label):
    R.time.sleep(1.5)
    R.log(label + ': ' + ' | '.join(R.texts())[:700])

R.adb('install', '-r', R.APK, check=True)
for perm in ('android.permission.ACCESS_FINE_LOCATION',
             'android.permission.ACCESS_COARSE_LOCATION',
             'android.permission.POST_NOTIFICATIONS'):
    R.sh('pm grant %s %s' % (R.PKG, perm), check=False)
R.sh('settings put global hide_error_dialogs 1')
R.adb('emu', 'geo', 'fix', '31.2001', '29.9187', check=False)
R.time.sleep(2)
R.sh('am start -n ' + R.ACT, check=False)
R.wait('تلاوة تُطمئن وذِكر يؤنس', 150, contains=True)
R.unblock()
dump('start')

# path 1: settings -> the method row
R.nav('الإعدادات')
dump('settings')
if R.tap_text('الموقع وطريقة الحساب', 8, contains=True):
    dump('after settings tap')
    for label in ('طريقة الحساب', 'اختيار الطريقة', 'الهيئة المصرية'):
        if R.tap_text(label, 4, contains=True):
            dump('after inner tap %s' % label)
            break
R.sh('input keyevent 4', check=False)
R.time.sleep(1.0)
R.sh('input keyevent 4', check=False)

# path 2: prayer screen -> manual city
R.nav('المواقيت')
dump('prayer screen')
if R.tap_text('إدخال المدينة يدويًا', 6, contains=True):
    dump('city screen')
    R.sh('input text Cairo', check=False)
    R.time.sleep(2.0)
    dump('city typed')
    R.sh('input keyevent 66', check=False)
    R.time.sleep(2.0)
    dump('after enter')
R.sh('input keyevent 4', check=False)
R.time.sleep(1.0)
R.nav('المواقيت')
dump('prayer final')
R.log('DONE')
