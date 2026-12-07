// The flakelock plugin: one button in the header, "Lock", beside System. Its menu lists the
// copies of flake.lock the server kept from before each change to it (flakelock.py), newest
// first, each with the inputs that changed after it and their dates. Pressing one writes it
// over flake.lock after a question; the ✕ deletes it. The list is read each time it opens.

eznix.addButton('header', {
  id: 'flakelock-btn', tooltip: 'Restore flake.lock from before an update',
  // Lucide's "lock", with the name beside it as on System.
  html: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>Lock',
  onclick: e => showFlakeLockMenu(e),
  group: 'system',
});

async function showFlakeLockMenu(event) {
  const btn = event.currentTarget;
  const rect = btn.getBoundingClientRect();
  const anchor = {
    clientX: rect.left, clientY: rect.bottom + 2, anchorRight: rect.right,
    preventDefault: () => event.preventDefault(), stopPropagation: () => event.stopPropagation(),
  };
  return renderFlakeLockMenu(anchor, btn, false);
}

// `reopen`: drawn again in place after a backup was deleted, which the menu stays open for.
async function renderFlakeLockMenu(anchor, btn, reopen) {
  const again = async () => { if (_openMenuTriggerEl === btn) await renderFlakeLockMenu(anchor, btn, true); };
  let list = [];
  try {
    const res = await apiFetch('/plugin/flakelock/backups');
    if (res.ok) list = (await res.json()).backups || [];
  } catch (e) { /* the empty line below, then */ }
  const items = [{ label: list.length ? 'Restore flake.lock' : 'flake.lock: no backups yet', disabled: true }];
  list.forEach(b => {
    const names = (b.changes || []).map(c => c.name);
    items.push({
      label: new Date(b.mtime * 1000).toLocaleString() + (names.length ? '  ·  ' + names.join(', ') : ''),
      title: _flakeLockChanges(b.changes),
      danger: true,
      onclick: () => restoreFlakeLock(b),
      aside: { label: '✕', title: 'Delete this backup', stay: true,
               onclick: async () => { await deleteFlakeLock(b); await again(); } },
    });
  });
  showContextMenu(anchor, items, { triggerEl: btn, reopen });
}

// The tooltip: each input with the date it was locked at here and after.
function _flakeLockChanges(changes) {
  if (!changes || !changes.length) return 'Restore this flake.lock';
  const day = t => t ? new Date(t * 1000).toLocaleDateString() : 'none';
  return 'Restore this flake.lock\n' + changes.map(c => c.name + ': ' + day(c.before) + ' → ' + day(c.after)).join('\n');
}

async function restoreFlakeLock(b) {
  const when = new Date(b.mtime * 1000).toLocaleString();
  if (!confirm('Write the flake.lock from before ' + when + ' over the current one?\n\n' +
               'The current one is kept as a backup, so this can be undone the same way.')) return;
  try {
    const res = await apiFetch('/plugin/flakelock/restore?name=' + encodeURIComponent(b.name), { method: 'POST' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) { setStatus('Not restored: ' + (data.error || res.status), 6000, 'err'); return; }
    setStatus('Restored flake.lock from before ' + when, 4000, 'ok');
  } catch (e) {
    setStatus('Not restored: ' + e.message, 6000, 'err');
  }
}

async function deleteFlakeLock(b) {
  const when = new Date(b.mtime * 1000).toLocaleString();
  if (!confirm('Delete the flake.lock backup of ' + when + '?\n\nIt cannot be brought back.')) return;
  try {
    const res = await apiFetch('/plugin/flakelock/delete?name=' + encodeURIComponent(b.name), { method: 'POST' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) { setStatus('Not deleted: ' + (data.error || res.status), 5000, 'err'); return; }
    setStatus('Deleted the flake.lock backup of ' + when, 3000, 'ok');
  } catch (e) {
    setStatus('Not deleted: ' + e.message, 5000, 'err');
  }
}
