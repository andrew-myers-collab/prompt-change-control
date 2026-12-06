"""Content hashes for prompt files and skill folders."""
import hashlib
import os


def normalize(data):
    """Change CRLF to LF so Windows and Linux checkouts give the same hash."""
    return data.replace(b"\r\n", b"\n")


def file_hash(path):
    with open(path, "rb") as f:
        return hashlib.sha256(normalize(f.read())).hexdigest()


def folder_files(folder):
    """Return sorted (relative POSIX path, full path) for all files in a folder.

    Skip any path part that starts with a dot and any __pycache__ folder.
    """
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "__pycache__"]
        for name in filenames:
            if name.startswith("."):
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, folder).replace(os.sep, "/")
            found.append((rel, full))
    found.sort()
    return found


def folder_hash(folder):
    lines = "".join(f"{rel}\0{file_hash(full)}\n" for rel, full in folder_files(folder))
    return hashlib.sha256(lines.encode("utf-8")).hexdigest()


def content_hash(path):
    """Hash a file or a folder. Return the hex digest."""
    return folder_hash(path) if os.path.isdir(path) else file_hash(path)
