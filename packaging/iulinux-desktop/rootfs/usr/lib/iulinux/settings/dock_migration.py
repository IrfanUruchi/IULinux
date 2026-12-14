#!/usr/bin/python3
"""Opt-in, reversible repair of a single wide native bottom panel.

Change live Plasma geometry and selected widget settings through its session API. Never delete widgets,
replace live config files, reset a theme, start Plasma, or use privilege.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import sys
import time
import uuid

from appearance_backup import BackupStore, digest, read_file, write_new

FILES = ('plasma-org.kde.plasma.desktop-appletsrc', 'plasmashellrc')
LIMIT = 4 * 1024 * 1024
MAX_RECORD = 12 * 1024 * 1024
NAME = re.compile(r'dock-[0-9]{20}-[0-9a-f]{32}\.json')
GEOMETRY = ('lengthMode', 'alignment', 'floating')
TARGET = {'lengthMode': 'fit', 'alignment': 'center', 'floating': True}
PREFIX = 'org.kde.plasma.'
APPS = ('org.kde.dolphin.desktop', 'brave-browser.desktop',
        'onlyoffice-desktopeditors.desktop', 'com.iulinux.AppStore.desktop',
        'com.iulinux.Settings.desktop')
BRANDING = ('icon', 'launchers')
MUTABLE = (*GEOMETRY, *BRANDING)

# Use the public Plasma 6 scripting API; return one JSON value through D-Bus.
# The compare and mutation run in one shell invocation to reject stale previews.
SCRIPT = r'''
(function () {
    const expected = __EXPECTED__, target = __TARGET__;
    function widgetsFor(p) {
        const all = Array.from(p.widgetIds).map(id => p.widgetById(id));
        const menus = all.filter(w => w.type === "org.kde.plasma.kickoff" || w.type === "org.kde.plasma.kicker");
        const tasks = all.filter(w => w.type === "org.kde.plasma.icontasks");
        if (menus.length !== 1 || tasks.length !== 1 || menus[0].locked || tasks[0].locked) return null;
        return {icon: menus[0], launchers: tasks[0]};
    }
    function readKey(w, key) {
        w.currentConfigGroup = ["General"];
        const marker = "__IULINUX_DOCK_UNSET_96bde7__";
        const value = w.readConfig(key, key === "launchers" ? [marker] : marker);
        if (key === "icon") {
            if (typeof value !== "string") throw new Error("Invalid icon configuration");
            return value === marker ? null : value;
        }
        const list = Array.from(value);
        if (typeof value === "string" || list.some(v => typeof v !== "string")) throw new Error("Invalid launcher list");
        return list.length === 1 && list[0] === marker ? null : list;
    }
    function read() {
        const ps = panels();
        if (screenCount !== 1 || ps.length !== 1) return null;
        const p = ps[0];
        if (p.screen !== 0 || p.location !== "bottom" || p.formFactor !== "horizontal" || p.locked) return null;
        const g = screenGeometry(p.screen);
        if (!g || !Number.isInteger(g.width) || g.width < 900 || !Number.isInteger(g.height) || g.height < 1) return null;
        const widgets = Array.from(p.widgetIds).map(id => [id, p.widgetById(id).type]);
        const selected = widgetsFor(p);
        if (!selected) return null;
        return {id: p.id, screen: p.screen, width: g.width, height: g.height,
                widgets: widgets, offset: p.offset, lengthMode: p.lengthMode,
                alignment: p.alignment, floating: p.floating,
                icon: readKey(selected.icon, "icon"), launchers: readKey(selected.launchers, "launchers")};
    }
    function canonical(value) {
        if (Array.isArray(value)) return value.map(canonical);
        if (value !== null && typeof value === "object") {
            const result = {};
            Object.keys(value).sort().forEach(k => result[k] = canonical(value[k]));
            return result;
        }
        return value;
    }
    function same(a, b) { return JSON.stringify(canonical(a)) === JSON.stringify(canonical(b)); }
    const before = read();
    if (expected === null) { print(JSON.stringify({current: before})); return; }
    if (before === null || !same(before, expected)) {
        print(JSON.stringify({ok: false, message: "Panel changed since preview; nothing was changed."})); return;
    }
    const p = panels()[0];
    function configGroup(w) {
        let group = ConfigFile("plasma-org.kde.plasma.desktop-appletsrc", "Containments");
        for (const part of [String(p.id), "Applets", String(w.id)]) group = ConfigFile(group, part);
        if (group.readEntry("plugin") !== w.type) throw new Error("Widget configuration identity differs");
        for (const part of ["Configuration", "General"]) group = ConfigFile(group, part);
        return group;
    }
    function setKey(w, key, value) {
        if (same(readKey(w, key), value)) return;
        if (value === null) {
            // ConfigFile for the shell's own config shares the Corona KConfig.
            // Remove only this exact key, never a whole applet/group/file.
            configGroup(w).deleteEntry(key);
        } else {
            w.writeConfig(key, value);
        }
        w.reloadConfig();
        if (!same(readKey(w, key), value)) throw new Error("Widget configuration readback differs: " + key);
    }
    function setState(g) {
        const selected = widgetsFor(p);
        if (!selected) throw new Error("Widget identity changed");
        // Confirm the exact shared configuration path before any writes.
        for (const key of ["icon", "launchers"]) {
            const w = selected[key];
            if (!same(readKey(w, key), g[key])) {
                const group = configGroup(w);
                if (Array.from(group.keyList).includes(key) !== (readKey(w, key) !== null))
                    throw new Error("Widget configuration presence differs");
            }
        }
        if (p.lengthMode !== g.lengthMode) p.lengthMode = g.lengthMode;
        if (p.alignment !== g.alignment) p.alignment = g.alignment;
        if (p.floating !== g.floating) p.floating = g.floating;
        setKey(selected.icon, "icon", g.icon);
        setKey(selected.launchers, "launchers", g.launchers);
    }
    try {
        setState(target);
        if (!same(read(), target)) throw new Error("Panel state readback differs");
        print(JSON.stringify({ok: true}));
    } catch (e) {
        let restored = false;
        try { setState(before); restored = same(read(), before); } catch (_) {}
        print(JSON.stringify({ok: false, message: restored ?
            "Change not confirmed; previous geometry and widget settings restored." :
            "Change not confirmed; inspect your dock and recovery backup."}));
    }
})();
'''


def script(expected=None, target=None):
    return SCRIPT.replace('__EXPECTED__, target = __TARGET__',
        json.dumps(expected, ensure_ascii=True) + ', target = ' + json.dumps(target, ensure_ascii=True))


class Plasma:
    def __init__(self):
        if os.geteuid() == 0 or 'KDE' not in os.environ.get('XDG_CURRENT_DESKTOP', '').split(':'):
            raise ValueError('Dock migration requires your normal KDE desktop session.')
        if not os.environ.get('DBUS_SESSION_BUS_ADDRESS'):
            raise ValueError('Desktop session bus unavailable.')
        from gi.repository import Gio, GLib
        self.Gio, self.GLib = Gio, GLib
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        owner = self.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
            'org.freedesktop.DBus', 'GetNameOwner', GLib.Variant('(s)', ('org.kde.plasmashell',)),
            GLib.VariantType.new('(s)'), Gio.DBusCallFlags.NO_AUTO_START, 3000, None)
        self.owner = owner.unpack()[0]

    def evaluate(self, source):
        G, V = self.Gio, self.GLib
        # Refuse while Plasma's panel editor is active, including on restore.
        edit = self.bus.call_sync(self.owner, '/PlasmaShell', 'org.freedesktop.DBus.Properties',
            'Get', V.Variant('(ss)', ('org.kde.PlasmaShell', 'editMode')), V.VariantType.new('(v)'),
            G.DBusCallFlags.NO_AUTO_START, 3000, None).unpack()[0]
        if edit is not False:
            raise ValueError('Close Plasma Edit Mode before changing the dock.')
        result = self.bus.call_sync(self.owner, '/PlasmaShell', 'org.kde.PlasmaShell', 'evaluateScript',
            V.Variant('(s)', (source,)), V.VariantType.new('(s)'), G.DBusCallFlags.NO_AUTO_START, 5000, None)
        raw = result.unpack()[0]
        if len(raw) > 65536:
            raise ValueError('Unexpected Plasma response size.')
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError('Invalid Plasma response.')
        return result

    def current(self):
        result = self.evaluate(script())
        if set(result) != {'current'}:
            raise ValueError('Plasma panel inventory unavailable.')
        value = result['current']
        return validate_panel(value) if value is not None else None

    def available(self):
        source = 'print(JSON.stringify({apps: ' + json.dumps(APPS) + '.filter(id => applicationExists(id))}));'
        result = self.evaluate(source)
        apps = result.get('apps')
        if set(result) != {'apps'} or not isinstance(apps, list) or apps != [a for a in APPS if a in apps]:
            raise ValueError('Application inventory unavailable.')
        return apps

    def change(self, before, target):
        result = self.evaluate(script(before, target))
        if result.get('ok') is not True:
            raise ValueError(result.get('message', 'Plasma did not confirm the change.'))
        if self.current() != target:
            raise ValueError('Independent panel readback differed; inspect the recovery backup.')


def validate_panel(p, *, legacy=False):
    if not isinstance(p, dict) or set(p) != {'id', 'screen', 'width', 'height', 'widgets', 'offset', *GEOMETRY, *(() if legacy else BRANDING)}:
        raise ValueError('Unsupported panel response.')
    if (any(type(p[k]) is not int for k in ('id', 'screen', 'width', 'height', 'offset'))
            or not 0 < p['id'] < 2**31 or p['screen'] != 0 or not 900 <= p['width'] <= 32768
            or not 1 <= p['height'] <= 32768 or not -32768 <= p['offset'] <= 32768
            or p['lengthMode'] not in ('fill', 'fit', 'custom')
            or p['alignment'] not in ('left', 'center', 'right') or type(p['floating']) is not bool
            or not isinstance(p['widgets'], list) or not 1 <= len(p['widgets']) <= 128):
        raise ValueError('Unsupported panel geometry.')
    ids = set()
    for w in p['widgets']:
        if (not isinstance(w, list) or len(w) != 2 or type(w[0]) is not int or not 0 < w[0] < 2**31
                or w[0] in ids or not isinstance(w[1], str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,200}', w[1])):
            raise ValueError('Unsupported panel widget inventory.')
        ids.add(w[0])
    if not legacy:
        icon, launchers = p['icon'], p['launchers']
        if (icon is not None and (not isinstance(icon, str) or len(icon) > 4096)
                or launchers is not None and (not isinstance(launchers, list) or len(launchers) > 256
                or any(not isinstance(x, str) or len(x) > 4096 for x in launchers)
                or sum(len(x) for x in launchers) > 12000)):
            raise ValueError('Unsupported widget configuration.')
    return p


def eligible(p, *, legacy=False):
    if p is None or p['offset'] != 0 or (p['lengthMode'] != 'fill' and
            (legacy or not all(p[k] == v for k, v in TARGET.items()))):
        return False
    types = [w[1] for w in p['widgets']]
    # Recognizable native layout; preserve extra applets. Flexible spacers,
    # custom sizes and multi-panel setups are excluded from guided repair.
    required = {PREFIX + x for x in ('icontasks', 'systemtray', 'digitalclock')}
    return (required.issubset(types) and
            (len(set(types) & {PREFIX + 'kickoff', PREFIX + 'kicker'}) == 1 if legacy else
             sum(t in (PREFIX + 'kickoff', PREFIX + 'kicker') for t in types) == 1 and
             types.count(PREFIX + 'icontasks') == 1) and
            PREFIX + 'panelspacer' not in types)


def desired(p, apps):
    # Keep the exact order and values of explicitly configured pins. An absent
    # list means Plasma defaults, not an explicit user list; use IULinux defaults.
    pins = list(p['launchers'] or [])
    for app in APPS:
        if app not in apps:
            continue
        aliases = (f'applications:{app}', f'file:///usr/share/applications/{app}')
        if not any(pin in aliases for pin in pins):
            pins.append(aliases[0])
    return validate_panel({**p, **TARGET, 'icon': 'iulinux', 'launchers': pins})


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode('ascii')


def same_identity(a, b):
    return a is not None and all(a[k] == b[k] for k in b if k not in MUTABLE)


def legacy_projection(p):
    return {k: v for k, v in p.items() if k not in BRANDING} if p is not None else None


def reversible(current, record):
    if record is None or current is None:
        return False
    before, target = record['before'], record['target']
    if record['version'] == 1:
        current = legacy_projection(current)
    keys = GEOMETRY if record['version'] == 1 else MUTABLE
    # Allow recovery from an interrupted partial change, but not from a later
    # unrelated geometry or different panel/widget/screen identity.
    return (same_identity(current, before) and current != before and
            all(current[k] in (before[k], target[k]) for k in keys))


class Migration:
    def __init__(self, store, plasma):
        self.store, self.plasma = store, plasma

    def latest(self, directory):
        if directory is None:
            return None, None
        names = sorted((n for n in os.listdir(directory) if NAME.fullmatch(n)), reverse=True)
        if not names:
            return None, None
        name = names[0]
        record = json.loads(read_file(directory, name, MAX_RECORD, private=True))
        if (not isinstance(record, dict) or set(record) != {'version', 'scope', 'before', 'target', 'files'}
                or type(record['version']) is not int or record['version'] not in (1, 2) or record['scope'] != self.store.scope
                or not isinstance(record['files'], dict) or set(record['files']) != set(FILES)):
            raise ValueError('Invalid or foreign dock recovery record.')
        legacy = record['version'] == 1
        before, target = (validate_panel(record[k], legacy=legacy) for k in ('before', 'target'))
        if legacy:
            valid = eligible(before, legacy=True) and target == {**before, **TARGET}
        else:
            # Only a recognized transition is restorable; preserve exact prior
            # pins and reject arbitrary additions to a recovery record.
            original = before['launchers'] or []
            pins = target['launchers']
            valid = (eligible(before) and same_identity(target, before)
                     and all(target[k] == v for k, v in TARGET.items())
                     and target['icon'] == 'iulinux' and pins is not None
                     and pins[:len(original)] == original
                     and target == desired(before, [a for a in APPS if f'applications:{a}' in pins]))
        if not valid:
            raise ValueError('Invalid dock recovery transition.')
        for key, item in record['files'].items():
            if item is None and key == FILES[1]:
                continue
            if not isinstance(item, dict) or set(item) != {'sha256', 'base64'}:
                raise ValueError('Invalid dock backup entry.')
            raw = base64.b64decode(item['base64'], validate=True)
            if len(raw) > LIMIT or digest(raw) != item['sha256']:
                raise ValueError('Dock backup integrity check failed.')
        return name, record

    def state(self, directory):
        current = self.plasma.current()
        name, record = self.latest(directory)
        can_restore = reversible(current, record)
        # A v1 geometry-only record may be extended with a v2 transaction.
        # Its original geometry remains the restore target; the v1 file stays.
        active_v1 = can_restore and record['version'] == 1
        proposed = None
        if eligible(current) and (not can_restore or active_v1):
            apps = self.plasma.available()
            if all(a in apps for a in APPS[-2:]):
                proposed = desired(current, apps)
        can_apply = proposed is not None and proposed != current
        if can_apply:
            message = 'IULinux branding and missing installed shortcuts can be applied; previous dock settings will be saved.'
        elif can_restore:
            message = 'Previous dock settings are available for restoration.'
        elif eligible(current):
            message = ('Your dock already uses the supported IULinux settings.' if proposed == current else
                       'IULinux Settings or App Store is unavailable; no dock changes offered.')
        else:
            message = ('No supported legacy dock detected. Custom, multi-panel and small-screen layouts stay unchanged. '
                       'Use Plasma Edit Mode to add the IULinux Dock manually.')
        if name and not can_restore:
            recorded_current = legacy_projection(current) if record['version'] == 1 else current
            if recorded_current != record['before']:
                message += ' Earlier recovery record retained; unrelated changes are not automatically overwritten.'
        preview = ''
        if can_apply:
            additions = [pin for pin in proposed['launchers'] if pin not in (current['launchers'] or [])]
            preview = ('Set launcher icon to IULinux. ' if current['icon'] != proposed['icon'] else '')
            if additions:
                preview += 'Add shortcuts: ' + ', '.join(additions) + '. '
            if current['launchers'] is None:
                preview += 'Replace implicit KDE default pins with installed IULinux defaults. '
            if any(current[k] != proposed[k] for k in GEOMETRY):
                preview += 'Use compact, centered, floating geometry.'
        token = digest(encoded([current, name, record, proposed]))
        return {'ok': True, 'message': message, 'can_apply': can_apply, 'can_restore': can_restore,
                'token': token, 'backup': name or '', 'preview': preview}, current, record, proposed

    def status(self):
        with self.store.opened() as (_, directory):
            return self.state(directory)[0]

    def save(self, cfg, directory, before, target):
        entries = {}
        for name in FILES:
            raw = read_file(cfg, name, LIMIT, missing=name != FILES[0])
            if raw != read_file(cfg, name, LIMIT, missing=name != FILES[0]):
                raise ValueError('Saved Plasma configuration changed during backup; retry.')
            entries[name] = None if raw is None else {'sha256': digest(raw), 'base64': base64.b64encode(raw).decode('ascii')}
        record = {'version': 2, 'scope': self.store.scope, 'before': before, 'target': target, 'files': entries}
        data = encoded(record)
        if len(data) > MAX_RECORD:
            raise ValueError('Dock recovery record too large.')
        previous = [int(n.split('-')[1]) for n in os.listdir(directory) if NAME.fullmatch(n)]
        stamp = max(time.time_ns(), max(previous, default=0) + 1)
        name = f'dock-{stamp:020d}-{uuid.uuid4().hex}.json'
        tmp = '.dock-' + uuid.uuid4().hex
        write_new(directory, tmp, data)
        try:
            os.link(tmp, name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=directory)
        os.fsync(directory)
        if read_file(directory, name, MAX_RECORD, private=True) != data:
            raise ValueError('Dock backup readback failed.')
        return name

    def run(self, action, token):
        # Lock and compare the preview before any mutation. Status never creates a backup.
        with self.store.opened(create=action == 'apply') as (cfg, directory):
            state, current, record, proposed = self.state(directory)
            if not token or token != state['token']:
                raise ValueError('Dock or recovery state changed; refresh the preview.')
            if action == 'apply' and state['can_apply']:
                target = proposed
                original = current
                if state['can_restore'] and record['version'] == 1:
                    original = {**current, **{k: record['before'][k] for k in GEOMETRY}}
                name = self.save(cfg, directory, original, target)
                # Backup exists before sending the first write to Plasma.
                self.plasma.change(current, target)
                message = 'Compact dock and branding applied and read back. Previous settings saved.'
            elif action == 'restore' and state['can_restore']:
                name = state['backup']
                previous = record['before']
                if record['version'] == 1:
                    previous = {**current, **{k: previous[k] for k in GEOMETRY}}
                self.plasma.change(current, previous)
                message = 'Previous dock settings restored and read back. Backup retained.'
            else:
                raise ValueError('Requested dock operation is not available for this layout.')
            result = self.state(directory)[0]
            result.update(message=message, backup=name)
            return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('status', 'apply', 'restore'))
    parser.add_argument('token', nargs='?', default='')
    args = parser.parse_args()
    migration = None
    try:
        migration = Migration(BackupStore(), Plasma())
        result = migration.status() if args.action == 'status' else migration.run(args.action, args.token)
    except Exception as exc:
        # A D-Bus timeout may occur after a write. Never report success from an
        # exception, and try to expose the durable recovery record if available.
        result = {}
        if migration is not None:
            try:
                result = migration.status()
            except Exception:
                pass
        result.update(ok=False, message=str(exc))
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
