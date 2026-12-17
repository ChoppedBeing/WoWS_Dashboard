"""テスト共通設定。実データ・実APIには一切触れない。

server/core/db を import する前に、データ保存先を一時フォルダへ向ける。
これにより設定・DBはテスト専用の一時領域だけを使う。
"""

import os
import sys
import tempfile
from pathlib import Path

_TEST_DATA_DIR = tempfile.mkdtemp(prefix="wows-dashboard-test-")
os.environ["WOWS_DASHBOARD_DATA_DIR"] = _TEST_DATA_DIR
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
