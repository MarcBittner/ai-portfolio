import os
import tempfile

os.environ["DESK_DB"] = os.path.join(tempfile.mkdtemp(), "desk.sqlite")
