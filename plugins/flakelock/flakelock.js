// The flakelock plugin: one button in the header, "Lock", beside System. Its menu lists every
// flake.lock the server saved (flakelock.py), newest first, by date, the inputs it changed
// from the one before in the tooltip. The one in use (the newest) is marked and not pressable;
// pressing another writes it over flake.lock after a question; the ✕ deletes it. The list is
// read each time it opens.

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
  const items = [{ label: list.length ? 'Restore' : 'Restore: no backups yet', disabled: true }];
  list.forEach(b => {
    // Only the date: the inputs it changed are in the tooltip (in the line they made it as long
    // as a full update's list of inputs, inputs of inputs included).
    const label = new Date(b.mtime * 1000).toLocaleString();
    if (b.current) {
      items.push({ label: label + '  (in use)', title: _flakeLockChanges(b.changes, 'The flake.lock in use'), disabled: true });
      return;
    }
    items.push({
      label,
      title: _flakeLockChanges(b.changes, 'Restore this flake.lock'),
      danger: true,
      onclick: () => restoreFlakeLock(b),
      aside: { label: '✕', title: 'Delete this backup', stay: true,
               onclick: async () => { await deleteFlakeLock(b); await again(); } },
    });
  });
  showContextMenu(anchor, items, { triggerEl: btn, reopen });
}

// The tooltip: each input this lock changed, with its date in the one before and in this one.
function _flakeLockChanges(changes, first) {
  if (!changes || !changes.length) return first;
  const day = t => t ? new Date(t * 1000).toLocaleDateString() : 'none';
  return first + '\n' + changes.map(c => c.name + ': ' + day(c.before) + ' → ' + day(c.after)).join('\n');
}

async function restoreFlakeLock(b) {
  const when = new Date(b.mtime * 1000).toLocaleString();
  if (!confirm('Write the flake.lock of ' + when + ' over the one in use?\n\n' +
               'The one in use stays in the list, so this can be undone the same way.')) return;
  try {
    const res = await apiFetch('/plugin/flakelock/restore?name=' + encodeURIComponent(b.name), { method: 'POST' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) { setStatus('Not restored: ' + (data.error || res.status), 6000, 'err'); return; }
    setStatus('Restored the flake.lock of ' + when, 4000, 'ok');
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
