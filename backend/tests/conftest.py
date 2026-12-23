import os
import tempfile
from pathlib import Path

case=tempfile.TemporaryDirectory()
os.environ['SS_HOME']=str(Path(case.name)/'test')
