import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import inspect
import pytest


def pytest_collection_modifyitems(items):
    for item in items:
        if item.module.__name__ != 'test_empowr_kb':
            continue
        if item.module.MANUAL.is_dir():
            continue
        source = inspect.getsource(item.obj)
        uses_manual = any(name in source for name in ('DOOR_LOCK', 'ENGINE_CTRL', 'WIRING', 'ALIGNMENT', 'LDW', 'MANUAL', 'door_md', 'engine_md'))
        params = getattr(getattr(item, 'callspec', None), 'params', {})
        uses_manual = uses_manual or any(isinstance(v, Path) and v.suffix == '.pdf' for v in params.values())
        if uses_manual:
            item.add_marker(pytest.mark.skip(reason='download technical PDFs for document regression tests'))
