"""PythonAnywhere WSGI configuration for the migration notice.

Copy this file's contents into the web app's PythonAnywhere WSGI configuration,
adjusting PROJECT_HOME if the repository is elsewhere.
"""

import sys
from pathlib import Path

PROJECT_HOME = Path('/home/KG6G/ham-exam-results')
sys.path.insert(0, str(PROJECT_HOME))

from migration.app import app as application
