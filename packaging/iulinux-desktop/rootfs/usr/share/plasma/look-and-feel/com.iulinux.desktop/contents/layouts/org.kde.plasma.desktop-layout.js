// IULinux default desktop: one native floating application dock.
// This initializes new profiles only; never replaces existing user panels.
(function () {
    if (panels().length > 0) {
        print("IULinux: existing panel layout preserved");
        return;
    }

    const prefix = "org.kde.plasma.";
    function hasWidget(id) { return knownWidgetTypes.indexOf(id) !== -1; }
    const launcherId = hasWidget(prefix + "kickoff") ? prefix + "kickoff" : prefix + "kicker";
    const required = [launcherId, prefix + "icontasks", prefix + "systemtray", prefix + "digitalclock"];
    for (const id of required) {
        if (!hasWidget(id)) {
            print("IULinux: cannot initialize dock; missing widget " + id);
            return;
        }
    }
    const created = [];
    function widget(panel, id) {
        const w = panel.addWidget(id);
        if (!w) throw new Error("Cannot create widget " + id);
        return w;
    }
    function screenWidth(index) {
        if (!Number.isInteger(index) || index < 0 || index >= screenCount) return 0;
        const geometry = screenGeometry(index);
        const width = geometry ? Number(geometry.width) : 0;
        return Number.isFinite(width) && width > 0 ? Math.floor(width) : 0;
    }
    function panel() {
        const p = new Panel;
        created.push(p);
        p.location = "bottom";
        p.alignment = "center";
        p.hiding = "dodgewindows";
        p.floating = true;
        p.opacity = "opaque";
        return p;
    }
    function addApps(dock) {
        const launcher = widget(dock, launcherId);
        launcher.writeConfig("icon", "iulinux");
        launcher.globalShortcut = "Alt+F1";
        const tasks = widget(dock, prefix + "icontasks");
        tasks.currentConfigGroup = ["General"];
        const launchers = [
            "org.kde.dolphin.desktop",
            "brave-browser.desktop",
            "onlyoffice-desktopeditors.desktop",
            "com.iulinux.AppStore.desktop",
            "com.iulinux.Settings.desktop"
        ].filter(function (id) { return applicationExists(id); });
        tasks.writeConfig("launchers", launchers.map(function (id) {
            return "applications:" + id;
        }));
    }
    function addStatus(p) {
        widget(p, prefix + "systemtray");
        const clock = widget(p, prefix + "digitalclock");
        clock.currentConfigGroup = ["Appearance"];
        clock.writeConfig("showDate", false);
        clock.writeConfig("showSeconds", 0);
        clock.writeConfig("autoFontAndSize", true);
    }

    try {
        const dock = panel();
        const width = screenWidth(dock.screen);
        // Unknown geometry is not a compact display. Prefer the native dock
        // during startup; fill only when a small width is actually known.
        dock.lengthMode = width > 0 && width < 900 ? "fill" : "fit";
        dock.height = 42;
        addApps(dock);
        addStatus(dock);
    } catch (e) {
        // Roll back only panels allocated by this script, never existing ones.
        for (const p of created.slice()) p.remove();
        print("IULinux: dock initialization failed: " + e);
        return;
    }

    for (const desktop of desktops()) {
        desktop.wallpaperPlugin = "org.kde.image";
        desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
        desktop.writeConfig("Image", "file:///usr/share/wallpapers/IULinux/");
        // Native wallpaper package selects the closest aspect ratio and resolution.
        desktop.writeConfig("FillMode", 2);
        desktop.writeConfig("Color", "17,24,32");
    }
})();
