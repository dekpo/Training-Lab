import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from codeforge.cli import use_project_runtime

use_project_runtime()
