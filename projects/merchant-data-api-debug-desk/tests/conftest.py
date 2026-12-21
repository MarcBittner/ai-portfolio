import os
import tempfile

os.environ["DJANGO_SETTINGS_MODULE"] = "desk.settings"
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.sqlite3")

import django  # noqa: E402

django.setup()
