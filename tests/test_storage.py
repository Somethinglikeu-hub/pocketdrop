from io import BytesIO
from pathlib import Path

import pytest

from pocketdrop.storage import Storage


def test_interrupted_replacement_keeps_previous_file(tmp_path):
    store = Storage(tmp_path)
    store.save_upload("report.txt", BytesIO(b"original"))

    class Interrupted:
        started = False

        def read(self, size):
            if self.started:
                assert Path(store.path_for("report.txt")).read_bytes() == b"original"
                assert [item["name"] for item in store.list_files()] == ["report.txt"]
                raise OSError("client disconnected")
            self.started = True
            return b"partial"

    with pytest.raises(OSError):
        store.save_upload("report.txt", Interrupted())
    assert Path(store.path_for("report.txt")).read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [tmp_path / "uploads"]
    store.save_upload("report.txt", BytesIO(b"complete"))
    assert Path(store.path_for("report.txt")).read_bytes() == b"complete"


def test_failed_clipboard_encoding_keeps_previous_text(tmp_path):
    store = Storage(tmp_path)
    store.set_clipboard("first")
    with pytest.raises(UnicodeEncodeError):
        store.set_clipboard("\ud800")
    assert store.get_clipboard() == "first"
