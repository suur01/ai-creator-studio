"""Cross-platform non-blocking exclusive file lock helper."""
import os

if os.name == 'nt':
    import msvcrt
else:
    import fcntl


def try_lock_nonblocking(file_obj):
    """Acquire an exclusive non-blocking lock on an open file, raising BlockingIOError if busy."""
    if os.name == 'nt':
        fd = file_obj.fileno()
        try:
            file_obj.seek(0)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise BlockingIOError('Lock is held by another process') from exc
    else:
        fcntl.flock(file_obj, fcntl.LOCK_EX | fcntl.LOCK_NB)
