"""Entry point the workflow runs.

The full capture (reciter, surah auto-advance, prayer times, adhkar) lives in
record_zad.py; this just drives it so the workflow keeps one entry point.
"""
import traceback

import record_zad

try:
    record_zad.run()
    record_zad.log('DONE')
except Exception:
    record_zad.log('FAILED\n' + traceback.format_exc())
    try:
        record_zad.rec_stop()
    except Exception:
        record_zad.log('could not stop the recorder:\n' + traceback.format_exc())
