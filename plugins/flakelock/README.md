# flakelock

A copy of `flake.lock` from before every change to it, and a way to put one back. Made for the
day a `nix flake update` brings something that does not build.

## ✨ What it does

- Looks at `flake.lock` every few seconds for as long as eznix runs, with or without a page open
- When it has changed, the lock from before is kept as a backup, whatever changed it: `nix flake update`, a rebuild that rewrote it, an editor
- An update made while eznix was not running is caught when it starts again
- One **Lock** button in the header, beside System: the backups, newest first, each with the inputs that changed after it (the tooltip has their dates). Press one to write it over `flake.lock`; the ✕ deletes it
- A restore is a change too, so the lock it replaced is kept and can be put back the same way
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
| `backups` | `20` | how many backups to keep; the oldest go first |
| `interval` | `5` | seconds between looks at `flake.lock` |
| `enabled` | `true` | `false` leaves the plugin out |

*A lock file is cheap to keep.*
