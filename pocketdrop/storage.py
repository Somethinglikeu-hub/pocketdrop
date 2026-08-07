"""Storage layer: uploaded files + shared clipboard text, backed by a folder."""

import os
import shutil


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
        for name in os.listdir(self.upload_dir):
            path = os.path.join(self.upload_dir, name)
            if os.path.isfile(path):
                out.append({
                    "name": name,
                    "size": os.path.getsize(path),
                    "mtime": int(os.path.getmtime(path)),
                })
        return sorted(out, key=lambda f: f["name"].lower())

    def save_upload(self, filename, stream):
        """Save an uploaded file stream under a sanitized name."""
        filename = os.path.basename(filename)
        if not filename:
            raise ValueError("empty filename")
        path = os.path.join(self.upload_dir, filename)
        with open(path, "wb") as fh:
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
        with open(self.clipboard_path, "w", encoding="utf-8") as fh:
            fh.write(text)
