# flakelock

A copy of every `flake.lock` there has been, and a way to put one back. Made for the
day a `nix flake update` brings something that does not build.

## ✨ What it does

- Looks at `flake.lock` every few seconds for as long as eznix runs, with or without a page open
- The lock that is there when eznix starts is saved at once, and every new one the moment it is seen, whatever wrote it: `nix flake update`, a rebuild that rewrote it, an editor. So the lock from before an update is always already saved
- One **Lock** button in the header, beside System: the saved locks, newest first, each with the inputs it changed (the tooltip has their dates). The newest is the one in use. Press another to write it over `flake.lock`; the ✕ deletes it
- A lock is kept once: after a restore, or an update that brings back an earlier lock, that backup moves to the top instead of being saved again. So the list is in the order the locks were last in use, and the oldest that go are the ones unused the longest
- The backups are in eznix's state folder, under `flakelock/`, never in the flake

## 🚀 Usage

It is on by default. To keep more backups:

```nix
services.eznix.plugins.flakelock.backups = 50;
```

In `eznix.toml`, for an eznix run by hand:

```toml
[plugin.flakelock]
backups = 50
```

eznix has to be able to write `flake.lock` to restore one; on NixOS `flakeWritable` sees to that.

## 📋 Options

| Option | Default | |
|---|---|---|
| `backups` | `5` | how many backups to keep; the oldest go first |
| `interval` | `5` | seconds between looks at `flake.lock` |
| `enabled` | `true` | `false` leaves the plugin out |

*A lock file is cheap to keep.*
