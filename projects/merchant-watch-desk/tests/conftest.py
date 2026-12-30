import os
import tempfile

os.environ["WATCH_DB"] = os.path.join(tempfile.mkdtemp(), "watch.db")
