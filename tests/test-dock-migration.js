// Exercise the actual embedded Plasma script using a mock session; no real D-Bus.
const assert = require('node:assert/strict');
const { test } = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '..', 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/settings/dock_migration.py'), 'utf8');
const script = source.match(/SCRIPT = r'''([\s\S]*?)'''/)[1];
function fixture() {
    const writes = [];
    const widgets = ['kickoff','icontasks','systemtray','digitalclock'].map((name,i) => ({
        id: i+10, type: 'org.kde.plasma.'+name, locked: false, config: {},
        readConfig(key, fallback) { return Object.hasOwn(this.config,key) ? this.config[key] : fallback; },
        writeConfig(key, value) { this.config[key]=value; }, reloadConfig() {}
    }));
    const p = {id: 4, screen: 0, location: 'bottom', formFactor: 'horizontal', locked: false,
        offset: 0, widgetIds: [10,11,12,13], widgetById(id) { return widgets[id-10]; }};
    const state = {lengthMode:'fill', alignment:'left', floating:false};
    for (const k of Object.keys(state)) Object.defineProperty(p, k, {get:()=>state[k],set(v){writes.push([k,v]);state[k]=v;},configurable:true});
    function run(expected=null,target=null,options={}) {
        const output=[];
        vm.runInNewContext(script.replace('__EXPECTED__, target = __TARGET__', JSON.stringify(expected) + ', target = ' + JSON.stringify(target)), {
            panels:()=> options.panels || [p], screenCount: options.screenCount ?? 1,
            screenGeometry:()=>({width:1920,height:1080}), print:s=>output.push(s),
            ConfigFile(parent, group) {
                const parts = typeof parent === 'string' ? [group] : [...parent.parts,group];
                const w = widgets[Number(parts[3])-10];
                return {parts, readEntry(key) { return key === 'plugin' ? (options.wrongGroup ? 'org.kde.other' : w?.type) : undefined; },
                    get keyList() { return Object.keys(w?.config || {}); },
                    deleteEntry(key) { delete w.config[key]; }};
            }
        });
        assert.equal(output.length,1);
        return JSON.parse(output[0]);
    }
    return {p,writes,state,run,widgets};
}
test('read-only inventory and exact reversible geometry',()=>{
    const f=fixture(), before=f.run().current, target={...before,lengthMode:'fit',alignment:'center',floating:true};
    assert.deepEqual(f.writes,[]);
    assert.equal(f.run(before,target).ok,true);
    assert.deepEqual(f.run().current,target);
    assert.equal(f.run(target,before).ok,true);
    assert.deepEqual(f.run().current,before);
    assert.deepEqual(f.writes.map(x=>x[0]),['lengthMode','alignment','floating','lengthMode','alignment','floating']);
});
test('stale panel identity refuses mutation',()=>{
    const f=fixture(), before=f.run().current;
    f.p.id=5;
    assert.equal(f.run(before,{...before,lengthMode:'fit'}).ok,false);
    assert.deepEqual(f.writes,[]);
});
test('unsupported multiple screens and panels, locked or non-bottom panel',()=>{
    const f=fixture();
    assert.equal(f.run(null,null,{screenCount:2}).current,null);
    assert.equal(f.run(null,null,{panels:[f.p,f.p]}).current,null);
    f.p.locked=true; assert.equal(f.run().current,null);
    f.p.locked=false; f.p.location='top'; assert.equal(f.run().current,null);
});
test('setter failure rolls back the first successful property',()=>{
    const f=fixture(), before=f.run().current, target={...before,lengthMode:'fit',alignment:'center',floating:true};
    Object.defineProperty(f.p,'alignment',{get:()=> 'left',set:()=>{throw Error('mock failure');}});
    const result=f.run(before,target);
    assert.equal(result.ok,false);
    assert.match(result.message,/previous geometry and widget settings restored/);
    assert.deepEqual(f.run().current,before);
});

test('widget configuration writes and exact absence restore',()=>{
    const f=fixture(), before=f.run().current;
    const target={...before,icon:'iulinux',launchers:['applications:com.iulinux.Settings.desktop']};
    assert.equal(f.run(before,target).ok,true);
    assert.deepEqual(f.run().current,target);
    assert.equal(f.run(target,before).ok,true);
    assert.deepEqual(f.widgets[0].config,{});
    assert.deepEqual(f.widgets[1].config,{});
    assert.deepEqual(f.run().current,before);
});
test('unrelated live pin change rejects stale preview',()=>{
    const f=fixture(), before=f.run().current;
    f.widgets[1].config.launchers=['applications:other.desktop'];
    assert.equal(f.run(before,{...before,icon:'iulinux'}).ok,false);
    assert.deepEqual(f.writes,[]);
    assert.deepEqual(f.widgets[0].config,{});
});
test('branding failure rolls back geometry and first key',()=>{
    const f=fixture(), before=f.run().current;
    f.widgets[1].writeConfig=()=>{throw Error('mock failure');};
    const target={...before,lengthMode:'fit',icon:'iulinux',launchers:['applications:test.desktop']};
    assert.equal(f.run(before,target).ok,false);
    assert.deepEqual(f.run().current,before);
});

test('incorrect config path fails before any geometry or widget write',()=>{
    const f=fixture(), before=f.run().current;
    assert.equal(f.run(before,{...before,lengthMode:'fit',icon:'iulinux'},{wrongGroup:true}).ok,false);
    assert.deepEqual(f.writes,[]);
    assert.deepEqual(f.run().current,before);
});
