// Mock Plasma's scripting API; never touches a real session or configuration.
const assert = require('node:assert/strict');
const { test } = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const rel = 'usr/share/plasma/look-and-feel/com.iulinux.desktop/contents/layouts/org.kde.plasma.desktop-layout.js';
const root = path.join(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'overlay', rel), 'utf8');
const manual = fs.readFileSync(path.join(root, 'packaging/iulinux-desktop/rootfs/usr/share/plasma/layout-templates/com.iulinux.dock/contents/layout.js'), 'utf8');
const ids = ['kickoff', 'kicker', 'icontasks', 'systemtray', 'digitalclock', 'systemmonitor.cpu', 'systemmonitor.memory']
    .map(x => 'org.kde.plasma.' + x);
function run(options = {}) {
    const created = [], wallpaper = [], messages = [], geometryCalls = [];
    const existing = options.existing || [];
    const widgets = options.widgets || ids;
    const apps = options.apps || ['org.kde.dolphin.desktop', 'com.iulinux.Settings.desktop'];
    const widths = options.widths || [1920];
    function Panel() {
        this.id = 12 + created.length;
        this.remove = () => created.splice(created.indexOf(this), 1);
        this.screen = options.screen === undefined ? 0 : options.screen;
        this.widgets = [];
        this.addWidget = id => {
            if (options.failWidget === id) return null;
            assert.ok(widgets.includes(id), 'unavailable widget: ' + id);
            const w = { id, config: {}, writeConfig(k, v) { this.config[k] = v; } };
            this.widgets.push(w);
            return w;
        };
        created.push(this);
    }
    const sandbox = {
        panels: () => existing.concat(created),
        desktops: () => [{ writeConfig(k, v) { wallpaper.push([k, v]); } }],
        knownWidgetTypes: widgets,
        screenCount: widths.length,
        screenGeometry(i) { geometryCalls.push(i); return { width: widths[i] }; },
        applicationExists: id => apps.includes(id),
        Panel,
        ConfigFile: function () { this.writeEntry = () => {}; },
        print: s => messages.push(s)
    };
    vm.createContext(sandbox);
    const selected = options.manual ? manual : source;
    vm.runInContext(selected, sandbox);
    return { created, wallpaper, messages, geometryCalls,
        rerun() { vm.runInContext(selected, sandbox); } };
}
function widget(panel, name) {
    return panel.widgets.find(w => w.id === 'org.kde.plasma.' + name);
}
test('existing panels and wallpaper are untouched', () => {
    const result = run({ existing: [{ remove() { assert.fail('existing panel removed'); } }] });
    assert.equal(result.created.length, 0);
    assert.equal(result.wallpaper.length, 0);
    assert.equal(result.geometryCalls.length, 0);
});
test('wide default creates one native floating dock with no sensor widgets and is idempotent', () => {
    const result = run();
    result.rerun();
    assert.equal(result.created.length, 1);
    assert.deepEqual(result.wallpaper, [
        ['Image', 'file:///usr/share/wallpapers/IULinux/'],
        ['FillMode', 2], ['Color', '17,24,32']
    ]);
    const [dock] = result.created;
    assert.equal(dock.floating, true);
    assert.equal(dock.opacity, 'opaque');
    assert.equal(dock.location, 'bottom');
    assert.equal(dock.alignment, 'center');
    assert.equal(dock.hiding, 'dodgewindows');
    assert.equal(dock.height, 42);
    assert.equal(dock.lengthMode, 'fit');
    assert.equal(dock.length, undefined);
    assert.equal(dock.widgets.length, 4);
    assert.ok(!widget(dock, 'systemmonitor.cpu'));
    assert.ok(!widget(dock, 'systemmonitor.memory'));
    assert.equal(widget(dock, 'digitalclock').config.autoFontAndSize, true);
    assert.equal(widget(dock, 'kickoff').config.icon, 'iulinux');
    assert.ok(widget(dock, 'icontasks'));
    assert.ok(widget(dock, 'systemtray'));
});
test('assigned narrow screen falls back to one floating panel', () => {
    const result = run({ widths: [1920, 800], screen: 1 });
    assert.deepEqual(result.geometryCalls, [1]);
    assert.equal(result.created.length, 1);
    const p = result.created[0];
    assert.equal(p.lengthMode, 'fill');
    assert.equal(p.height, 42);
    assert.equal(p.hiding, 'dodgewindows');
    assert.ok(widget(p, 'systemtray'));
});
test('invalid or unassigned geometry uses fit without unsafe dimensions', () => {
    for (const options of [{ screen: -1 }, { widths: [0] }, { widths: [NaN] }, { widths: [] }]) {
        const result = run(options);
        assert.equal(result.created.length, 1);
        assert.equal(result.created[0].lengthMode, 'fit');
        assert.equal(result.created[0].length, undefined);
    }
});
test('only available applications are pinned once', () => {
    const p = run().created[0];
    assert.deepEqual(Array.from(widget(p, 'icontasks').config.launchers), [
        'applications:org.kde.dolphin.desktop', 'applications:com.iulinux.Settings.desktop'
    ]);
});
test('missing monitor widgets and kickoff have native fallback', () => {
    const result = run({ widgets: ids.filter(x => !/kickoff|systemmonitor/.test(x)) });
    assert.equal(result.created.length, 1);
    assert.ok(widget(result.created[0], 'kicker'));
    assert.ok(widget(result.created[0], 'digitalclock'));
});
test('missing required widget prevents partial initialization', () => {
    const result = run({ widgets: ids.filter(x => !x.endsWith('.systemtray')) });
    assert.equal(result.created.length, 0);
    assert.equal(result.wallpaper.length, 0);
    assert.match(result.messages[0], /missing widget/);
});
test('widget failure rolls back newly allocated panels only', () => {
    const result = run({ failWidget: 'org.kde.plasma.systemtray' });
    assert.equal(result.created.length, 0);
    assert.equal(result.wallpaper.length, 0);
    assert.match(result.messages[0], /failed/);
});
test('overlay and Debian payload layouts match', () => {
    assert.equal(fs.readFileSync(path.join(root, 'packaging/iulinux-desktop/rootfs', rel), 'utf8'), source);
});

test('manual dock uses same fit default on unknown geometry and does not change other panels', () => {
    const result = run({manual: true, screen: -1, existing: [{remove() {assert.fail('existing panel removed');}}]});
    assert.equal(result.created.length, 1);
    assert.equal(result.created[0].lengthMode, 'fit');
    assert.equal(result.created[0].hiding, 'dodgewindows');
    assert.equal(result.wallpaper.length, 0);
});
