from .db import district_tx
from .models import Pupil, Run
from .names import NUMBERS


def forget(run):
    for number in NUMBERS:
        with district_tx(number):
            # Applications and confirmations go with their pupil.
            Pupil.objects.filter(run_id=run).delete()
    Run.objects.filter(id=run).delete()
