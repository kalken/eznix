"""Server half of the flakelock plugin: a copy of flake.lock from before every change to it.

  GET  backups          the backups, newest first, each with the inputs it differs in from
                        the lock that came after it
  POST restore?name=N   write a backup over flake.lock
  POST delete?name=N    remove one

A thread started with eznix looks at flake.lock every `interval` seconds, whether a page is
open or not. It keeps the last lock it saw in its state folder (`current.lock`); when the file
on disk differs from it, that copy becomes a backup and the new lock the copy. So a backup is
made for any change, whoever made it (`nix flake update` in the terminal, a rebuild that
rewrote the lock, an editor), and an update made while eznix was not running is caught at its
next start, since the copy is on disk. A restore is such a change too, so it is undone the
same way.

Settings ([plugin.flakelock] in eznix.toml):
  backups   how many to keep (default 20)
  interval  seconds between looks at flake.lock (default 5)
"""
import datetime
import json
import os
import re
import threading
import time

PREFIX = 'flake-'
SUFFIX = '.lock'
# A backup's name: the time it was made, and a number after a second one in the same second.
NAME = re.compile(r'^flake-(\d{8}-\d{6})(?:-(\d+))?\.lock$')


def setup(api):
    lock_file = os.path.join(api.flake, 'flake.lock')
    folder = os.path.join(api.state_dir, 'flakelock')
    current = os.path.join(folder, 'current.lock')
    keep = max(1, int(api.config.get('backups', 20)))
    interval = max(1, float(api.config.get('interval', 5)))
    guard = threading.Lock()
    seen = {'stat': None}     # (mtime_ns, size) of flake.lock when last compared

    def read(path):
        try:
            with open(path, 'rb') as f:
                return f.read()
        except OSError:
            return None

    def write_closed(path, data):
        """Written by eznix alone, whatever the umask (the NixOS service runs with 0002), so no
        one else in its group can put a lock there for someone to restore."""
        tmp = path + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(data)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)

    def listing():
        items = []
        try:
            names = os.listdir(folder)
        except OSError:
            names = []
        for name in names:
            if NAME.match(name):
                try:
                    st = os.stat(os.path.join(folder, name))
                except OSError:
                    continue
                items.append({'name': name, 'mtime': st.st_mtime, 'size': st.st_size})
        # By the time and number in the name: an mtime can be the same for two made in one
        # second, and as text "-1.lock" sorts before ".lock".
        def order(b):
            m = NAME.match(b['name'])
            return m.group(1), int(m.group(2) or 0)
        return sorted(items, key=order, reverse=True)

    def check():
        """Back up the kept copy if flake.lock differs from it. With no flake.lock nothing is
        done: a lock that is gone is not a change worth a backup, and the copy stays for when
        one comes back."""
        with guard:
            try:
                st = os.stat(lock_file)
            except OSError:
                return
            stat = (st.st_mtime_ns, st.st_size)
            if stat == seen['stat']:
                return
            data = read(lock_file)
            if data is None:
                return
            os.makedirs(folder, mode=0o755, exist_ok=True)
            try:
                os.chmod(folder, 0o755)
            except OSError:
                pass
            old = read(current)
            if old != data:
                if old is not None:
                    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
                    dest, i = os.path.join(folder, f'{PREFIX}{stamp}{SUFFIX}'), 1
                    while os.path.exists(dest):
                        dest, i = os.path.join(folder, f'{PREFIX}{stamp}-{i}{SUFFIX}'), i + 1
                    write_closed(dest, old)
                    api.debug(f'flake.lock changed, the one before is {os.path.basename(dest)}')
                    for b in listing()[keep:]:
                        try:
                            os.remove(os.path.join(folder, b['name']))
                        except OSError:
                            pass
                write_closed(current, data)
            seen['stat'] = stat

    def watch():
        while True:
            try:
                check()
            except Exception as e:      # the thread must outlive a bad moment on disk
                api.debug(f'check failed: {e}')
            time.sleep(interval)

    def nodes(data):
        try:
            return json.loads(data).get('nodes', {})
        except (ValueError, AttributeError, TypeError):
            return {}

    def changes(before, after):
        """The inputs whose locked revision differs, with the date of each side."""
        a, b = nodes(before), nodes(after)
        out = []
        for name in sorted(set(a) | set(b)):
            la, lb = a.get(name, {}).get('locked'), b.get(name, {}).get('locked')
            if la == lb or name == 'root':
                continue
            out.append({'name': name,
                        'before': (la or {}).get('lastModified'),
                        'after': (lb or {}).get('lastModified')})
        return out

    def backups(req):
        check()
        items = listing()
        newer = read(lock_file) or read(current)
        for b in items:
            data = read(os.path.join(folder, b['name']))
            b['changes'] = changes(data, newer) if data is not None and newer is not None else []
            newer = data
        return {'backups': items}

    def named(req):
        """The backup a request names, which has to be one of the list's own."""
        name = req.query.get('name', '')
        path = os.path.join(folder, name)
        if not NAME.match(name) or not os.path.isfile(path):
            raise api.Error(400, 'no such backup')
        return path

    def restore(req):
        data = read(named(req))
        if data is None:
            raise api.Error(500, 'the backup could not be read')
        check()     # a change not yet seen is backed up before it is overwritten
        try:
            # In place, so flake.lock keeps its owner and mode.
            with open(lock_file, 'wb') as f:
                f.write(data)
        except OSError as e:
            raise api.Error(500, f'could not write flake.lock: {e.strerror}')
        check()     # and the lock just replaced becomes a backup, so this can be undone
        return {'ok': True}

    def delete(req):
        try:
            os.remove(named(req))
        except OSError as e:
            raise api.Error(500, f'could not remove it: {e.strerror}')
        return {'ok': True}

    api.get('backups', backups)
    api.post('restore', restore)
    api.post('delete', delete)
    if api.state_dir:
        threading.Thread(target=watch, name='flakelock', daemon=True).start()
