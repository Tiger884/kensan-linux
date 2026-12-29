var plasma = getApiVersion(1);

// Apply KensanBinsui wallpaper across all desktops
var allDesktops = desktops();
for (var i = 0; i < allDesktops.length; i++) {
    var d = allDesktops[i];
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    d.writeConfig("Image", "KensanBinsui");
}

// Single clean bottom panel with Kensan layout
var panel = new Panel;
var panelScreen = panel.screen;
panel.location = "bottom";
panel.height = 2 * Math.floor(gridUnit * 2.3 / 2);
panel.floating = false;
panel.maximumLength = screenGeometry(panelScreen).width;
panel.minimumLength = screenGeometry(panelScreen).width;

// 1. Kickoff Application Launcher with Kensan emblem
var kickoff = panel.addWidget("org.kde.plasma.kickoff");
kickoff.currentConfigGroup = ["General"];
kickoff.writeConfig("icon", "kensan-logo");
kickoff.currentConfigGroup = ["Shortcuts"];
kickoff.writeConfig("global", "Alt+F1");

// 2. Icons-Only Task Manager with canonical pinned apps
var tasks = panel.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", [
    "preferred://filemanager",
    "applications:org.kde.falkon.desktop",
    "applications:org.kde.konsole.desktop",
    "applications:systemsettings.desktop"
]);

// 3. Margins Separator
panel.addWidget("org.kde.plasma.marginsseparator");

// 4. System Tray (NetworkManager, PipeWire audio, Bluetooth, KDE Connect, layout, clipboard, battery, printers)
panel.addWidget("org.kde.plasma.systemtray");

// 5. Digital Clock (24h format + built-in KHolidays calendar without Akonadi)
var clock = panel.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("use24hFormat", 2);
clock.writeConfig("showWeekNumbers", true);
clock.writeConfig("enabledCalendarPlugins", ["holidaysevents"]);

// 6. Peek at Desktop / Show Desktop
panel.addWidget("org.kde.plasma.showdesktop");
