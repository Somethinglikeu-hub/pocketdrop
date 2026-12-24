"""Storage layer: uploaded files + shared clipboard text, backed by a folder."""

import os
import shutil
import tempfile
from contextlib import contextmanager


class Storage:
    """Manages an upload directory and a single clipboard text file."""

    def __init__(self, root):
        self.root = root
        self.upload_dir = os.path.join(root, "uploads")
        self.clipboard_path = os.path.join(root, "clipboard.txt")
        os.makedirs(self.upload_dir, exist_ok=True)

    # -- files ------------------------------------------------------------
    def list_files(self):
        out = []
        with os.scandir(self.upload_dir) as entries:
            for entry in entries:
                try:
                    if not entry.is_file():
                        continue
                    info = entry.stat()
                except FileNotFoundError:
                    # A concurrent removal should not break the whole listing.
                    continue
                out.append({
                    "name": entry.name,
                    "size": info.st_size,
                    "mtime": int(info.st_mtime),
                })
        return sorted(out, key=lambda f: f["name"].lower())

    @contextmanager
    def _staged_write(self, target, mode, **options):
        # Stage outside the public listing, on the same filesystem as uploads.
        with tempfile.NamedTemporaryFile(
            mode=mode, dir=self.root, delete=False, **options
        ) as temp:
            try:
                yield temp
                temp.close()
                os.replace(temp.name, target)
            except BaseException:
                temp.close()
                try:
                    os.unlink(temp.name)
                except FileNotFoundError:
                    pass
                raise

    def save_upload(self, filename, stream):
        """Save an uploaded file stream under a sanitized name."""
        filename = os.path.basename(filename)
        if not filename:
            raise ValueError("empty filename")
        path = os.path.join(self.upload_dir, filename)
        with self._staged_write(path, "wb") as fh:
            shutil.copyfileobj(stream, fh)
        return filename

    def path_for(self, filename):
        """Absolute path for a (basename-sanitized) file, or None."""
        name = os.path.basename(filename)
        path = os.path.join(self.upload_dir, name)
        if os.path.isfile(path):
            return path
        return None

    def delete(self, filename):
        name = os.path.basename(filename)
        path = os.path.join(self.upload_dir, name)
        if os.path.isfile(path):
            os.remove(path)
            return True
        return False

    # -- clipboard --------------------------------------------------------
    def get_clipboard(self):
        try:
            with open(self.clipboard_path, "r", encoding="utf-8") as fh:
                return fh.read()
        except FileNotFoundError:
            return ""

    def set_clipboard(self, text):
        with self._staged_write(self.clipboard_path, "w", encoding="utf-8") as fh:
            fh.write(text)
