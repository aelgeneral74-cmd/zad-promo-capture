"""Film one surah playing to its end and the next one starting by itself.

Records the player from the moment الكوثر is opened until the app has moved on
to the next surah, and marks both moments so the edit can cut on them.
"""
import record_zad as R

R.adb('install', '-r', R.APK, check=True)
for perm in ('android.permission.ACCESS_FINE_LOCATION',
             'android.permission.ACCESS_COARSE_LOCATION',
             'android.permission.POST_NOTIFICATIONS'):
    R.sh('pm grant %s %s' % (R.PKG, perm), check=False)
R.sh('settings put global hide_error_dialogs 1')
R.sh('am start -n ' + R.ACT, check=False)
R.wait('تلاوة تُطمئن وذِكر يؤنس', 150, contains=True)
R.unblock()
R.log('start: ' + ' | '.join(R.texts())[:300])

for _ in range(16):
    if R.find(R.dump(), 'الكوثر', contains=True) is not None:
        break
    R.swipe_up()
if not R.tap_text('الكوثر', 8, contains=True):
    R.log('MISS الكوثر')
R.time.sleep(4.0)
R.log('after tap: ' + ' | '.join(R.texts())[:400])

# if the surah opens on a list, open the player
for label in ('تشغيل', 'استمع', 'بدء التلاوة'):
    if R.tap_text(label, 3, contains=True):
        R.log('tapped %s' % label)
        break
R.time.sleep(2.0)

R.rec_start()
R.time.sleep(1.0)
R.mark('surah_play')
R.log('playing: ' + ' | '.join(R.texts())[:400])

moved = False
end_t = R.time.monotonic() + 150
while R.time.monotonic() < end_t:
    now = ' | '.join(R.texts())
    if ('الكافرون' in now or 'النصر' in now or 'المسد' in now) and 'الكوثر' not in now:
        R.mark('auto_next')
        R.log('auto advanced: ' + now[:400])
        moved = True
        break
    R.time.sleep(2.0)
if not moved:
    R.log('NO AUTO ADVANCE within 150s: ' + ' | '.join(R.texts())[:400])
R.time.sleep(2.5)
R.rec_stop()
R.log('DONE')
