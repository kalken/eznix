"""Server half of the flakelock plugin: a copy of every flake.lock there has been.

  GET  backups          the backups, newest first, each with the inputs it changed from the
                        one before it, and `current` on the one flake.lock is now
  POST restore?name=N   write a backup over flake.lock
  POST delete?name=N    remove one

A thread started with eznix looks at flake.lock every `interval` seconds, whether a page is
open or not, and saves it as a backup as soon as it differs from every one kept: the lock that
is there when eznix starts is saved at once, and every new lock after it the moment it is seen,
whoever wrote it (`nix flake update` in the terminal, a rebuild that rewrote it, an editor).
So the lock from before an update is always already saved; it is not copied from flake.lock
after the change, when it would be too late. A lock that is already kept (a restored one, or an
update that brought back what was there before) is not saved again: its backup is renamed to
now and so moves to the top. The list is thus in the order the locks were last in use, the one
in use is always the newest, and what is pruned is what has not been in use the longest. Left
where it stood, a restored lock could be pruned at the next update, though it is then exactly
the lock from before that update.

Settings ([plugin.flakelock] in eznix.toml):
  backups   how many to keep (default 5)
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
    # Where an earlier version kept the last lock it saw, before it was one of the backups.
    legacy = os.path.join(folder, 'current.lock')
    keep = max(1, int(api.config.get('backups', 5)))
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

    def fresh_name():
        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        dest, i = os.path.join(folder, f'{PREFIX}{stamp}{SUFFIX}'), 1
        while os.path.exists(dest):
            dest, i = os.path.join(folder, f'{PREFIX}{stamp}-{i}{SUFFIX}'), i + 1
        return dest

    def save(data):
        dest = fresh_name()
        write_closed(dest, data)
        api.debug(f'flake.lock saved as {os.path.basename(dest)}')

    def check():
        """Save flake.lock if it differs from every backup, or move the backup that holds it to
        the top. With no flake.lock nothing is done: a lock that is gone is not one to keep."""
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
            items = listing()
            old = read(legacy)
            if old is not None:
                if not items and old != data:
                    save(old)
                os.remove(legacy)
                items = listing()
            same = next((b for b in items if read(os.path.join(folder, b['name'])) == data), None)
            if same is None:
                save(data)
            elif same is not items[0]:
                dest = fresh_name()
                os.replace(os.path.join(folder, same['name']), dest)
                api.debug(f'flake.lock is {same["name"]} again, now {os.path.basename(dest)}')
            # The oldest go; never the one in use, which is the newest.
            for b in listing()[keep:]:
                try:
                    os.remove(os.path.join(folder, b['name']))
                except OSError:
                    pass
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
        now = read(lock_file)
        datas = [read(os.path.join(folder, b['name'])) for b in items]
        for i, b in enumerate(items):
            older = datas[i + 1] if i + 1 < len(datas) else None
            b['changes'] = changes(older, datas[i]) if older is not None and datas[i] is not None else []
            b['current'] = datas[i] == now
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
        check()     # a lock not yet seen is saved before it is overwritten
        try:
            # In place, so flake.lock keeps its owner and mode.
            with open(lock_file, 'wb') as f:
                f.write(data)
        except OSError as e:
            raise api.Error(500, f'could not write flake.lock: {e.strerror}')
        check()     # and the one written is the newest, so the one before can be put back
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
