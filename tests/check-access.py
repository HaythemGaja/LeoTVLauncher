#!/usr/bin/env python3
"""Source-level access regressions. These are not Android device tests."""
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parent.parent
ns = '{http://schemas.android.com/apk/res/android}'
checks = 0
def check(value):
    global checks
    assert value
    checks += 1

manifest = ET.parse(root / 'app/AndroidManifest.xml').getroot()
permissions = {p.get(ns + 'name') for p in manifest.findall('uses-permission')}
expected = {'android.permission.REQUEST_DELETE_PACKAGES', 'android.permission.RECEIVE_BOOT_COMPLETED'}
check(permissions == expected)
categories = {c.get(ns + 'name') for c in manifest.findall('queries/intent/category')}
check(categories == {'android.intent.category.HOME', 'android.intent.category.LAUNCHER', 'android.intent.category.LEANBACK_LAUNCHER'})
service = manifest.find('application/service')
check(service.get(ns + 'permission') == 'android.permission.BIND_NOTIFICATION_LISTENER_SERVICE')
check(service.get(ns + 'exported') == 'false')
java = root / 'app/java/com/leo/tvlauncher'
settings = (java / 'SettingsActivity.java').read_text()
check('requestPermissions(' not in settings)
check('Intent.ACTION_OPEN_DOCUMENT' in settings)
check('rm.createRequestRoleIntent(RoleManager.ROLE_HOME)' in settings)
check('Default launcher unchanged' in settings)
check('AccessSettings.notificationAccess(this)' in settings)
notifications = (java / 'NotificationsActivity.java').read_text()
check('AccessSettings.notificationAccess(this)' in notifications)
listener = (java / 'NotifListener.java').read_text()
check('isNotificationListenerAccessGranted(component)' in listener)
check('onListenerConnected()' in listener)
check('getActiveNotifications()' in listener)
check('flat.contains(' not in listener)
for name in ['Apps.java', 'BootReceiver.java', 'PinActivity.java']:
    check('getLeanbackLaunchIntentForPackage(' in (java / name).read_text())
# Notifications must route through the PIN-checked common helper, never launch directly.
check('Apps.openApp(NotificationsActivity.this, entry)' in notifications)
check('getLeanbackLaunchIntentForPackage(' not in notifications)
check('getLaunchIntentForPackage(' not in notifications)
backup = (java / 'BackupUtil.java').read_text()
check('optInt("v", 1)' in backup)
check('instanceof JSONObject' in backup)
check('instanceof Double' in backup)
check('1048576' in settings)
pinstore = (java / 'PinStore.java').read_text()
check('recordPinFailure' in pinstore)
check('lockRemainingMs' in pinstore)
pinactivity = (java / 'PinActivity.java').read_text()
check('lockRemainingMs' in pinactivity)
check('wrongPin()' in pinactivity)
quick = (java / 'QuickSettingsActivity.java').read_text()
check('Shut down TV' in quick)
check('Sleep TV' not in quick)
hide_strip = 'findViewById(R.id.settings_category_scroll).setVisibility(View.GONE)'
check(hide_strip in (java / 'ManageAppsActivity.java').read_text())
check(hide_strip in (java / 'SidebarCustomActivity.java').read_text())
folderstore = (java / 'FolderStore.java').read_text()
check('UUID.randomUUID' in folderstore)
check('continue;' in folderstore)
kids = (java / 'KidsSetupActivity.java').read_text()
check('protected void onResume' in kids)
check('LinkedHashSet' in kids)
base = (java / 'BaseSidebarActivity.java').read_text()
check('HomePrefs.kidsMode(this)' in base)
check('"notifications".equals(sidebarSelectedId())' in base)
check('"quicksettings".equals(sidebarSelectedId())' in base)
check('HomePrefs.kidsMode(this)' in (java / 'LockActivity.java').read_text())
folder = (java / 'FolderActivity.java').read_text()
seg = folder[folder.index('protected void onNewIntent'):]
check('folderId = getIntent().getStringExtra("folder_id")' in seg)
# --- Second fresh-eyes pass ---
# SettingsActivity self-gates on the PIN lock (the kids-mode shortcut used to
# open it directly); PinActivity marks the verified entry that opens it.
check('getBooleanExtra("verified", false)' in settings)
check('MODE_VERIFY_SETTINGS' in settings)
check(pinactivity.count('putExtra("verified", true)') >= 3)
check('sidebarBox == null' in base)
# Subclasses must not keep building rows after the base class finished them
# (kids mode, folder PIN gate, settings PIN gate).
for name in ['SettingsActivity.java', 'ManageAppsActivity.java',
             'SidebarCustomActivity.java', 'KidsSetupActivity.java',
             'NotificationsActivity.java', 'QuickSettingsActivity.java']:
    check('if (isFinishing()) return;' in (java / name).read_text())
check('titleView == null' in folder)
# Wrong-typed prefs values (restored backup) must fall back, not crash-loop.
homeprefs = (java / 'HomePrefs.java').read_text()
check('catch (ClassCastException' in homeprefs)
check('prefBool(c, "kids_mode", false)' in homeprefs)
theme = (java / 'Theme.java').read_text()
check('catch (ClassCastException' in theme)
check('prefInt(c, "icon_size", 72)' in theme)
check('catch (ClassCastException' in pinstore)
check('prefStringSet(c, KEY_LOCKED)' in pinstore)
# Stale tiles whose app vanished must toast, not crash; the query skips
# resolve results without activity info.
apps_src = (java / 'Apps.java').read_text()
check('ri.activityInfo == null' in apps_src)
check('catch (Exception ex)' in apps_src)
check('catch (Exception ex)' in pinactivity)
# A backwards clock jump re-asks for the PIN instead of extending the window.
check('idle < 0' in apps_src)
# One bad package entry must not drop the whole folder.
fseg = folderstore[folderstore.index('JSONArray apps'):folderstore.index('out.add(f)')]
check('try {' in fseg)
# In-place row rebuilds keep the focused row position.
for name in ['ManageAppsActivity.java', 'SidebarCustomActivity.java',
             'NotificationsActivity.java']:
    check('indexOfChild(getCurrentFocus())' in (java / name).read_text())
# A queued PIN submit must not fire after the PIN screen is destroyed.
check('removeCallbacksAndMessages' in pinactivity)
# Wallpaper picker streams close even when decoding throws.
wseg = settings[settings.index('private boolean saveWallpaper'):]
check(wseg.count('finally') >= 3)
readme = (root / 'README.md').read_text()
check('Sleep TV' not in readme)
check('Shut down TV' in readme)
# --- Third targeted pass (buildability, README, PIN/security) ---
# Changing app locks from the home long-press menu is PIN admin: it must route
# through PIN verification, never toggle the lock directly.
home = (java / 'HomeActivity.java').read_text()
lseg = home[home.index('item.startsWith("🔒")'):home.index('item.equals("Create folder with this app")')]
check('PinActivity.MODE_VERIFY' in lseg)
check('PinStore.setLocked' not in lseg)
# The folder long-press menu (rename/delete) sits behind the folder PIN gate.
fseg2 = home[home.index('private void showFolderMenu'):home.index('private void promptRenameFolder')]
check('FolderStore.hasPin(this, e.folderId)' in fseg2)
check('MODE_UNLOCK_FOLDER' in fseg2)
# A PIN-locked boot app must not open at power-on without the PIN.
boot = (java / 'BootReceiver.java').read_text()
check('PinStore.lockedApps(c).contains(pkg)' in boot)
check('HomePrefs.relockMinutes(c)' in boot)
# PIN salts come from SecureRandom; hash tokens compare in constant time.
check('SecureRandom' in pinstore)
check('Math.random' not in pinstore)
check('MessageDigest.isEqual' in pinstore)
# Backup files never carry PIN credentials, and restore keeps the device PIN.
check('"pin_hash".equals(e.getKey())' in backup)
check('scrubFolderPins' in backup)
check('remove("pin")' in backup)
check('keepHash' in backup)
# Android's own backup transport must not carry the PIN hash out of the app.
check(manifest.find('application').get(ns + 'allowBackup') == 'false')
# Clean-checkout build: SDK/JDK fallbacks, keystore creation, actionable errors.
buildsh = (root / 'build-apk.sh').read_text()
check('ANDROID_HOME' in buildsh)
check('keytool -genkeypair' in buildsh)
check('error: Android SDK build-tools 34.0.0 not found' in buildsh)
# README matches the app: notification-access path, build fallbacks.
check('System → Notification access' in readme)
check('General → Notification access' not in readme)
check('ANDROID_HOME' in readme)
# --- Fourth pass (32-bit performance, D-pad accessibility) ---
# folders_json is parsed once and served from a raw-keyed cache (deep copies),
# instead of a full JSONArray parse inside every folderOf()/get() call.
check('cachedRaw' in folderstore)
check('copyFolders' in folderstore)
check('synchronized List<Folder> getFolders' in folderstore)
# custom_labels is parsed once, not once per tile via displayLabel().
check('cachedLabelsRaw' in homeprefs)
check('cachedLabels' in homeprefs)
# Home grid build: fav_order parsed once per build (no per-entry isFav parse),
# and set-based membership in the order-repair loop.
check('favSet.contains(e.pkg)' in home)
check('orderSet.contains(e.pkg)' in home)
check('HomePrefs.isFav(this, e.pkg)' not in home[home.index('private void buildGrid'):home.index('private String tileTag')])
# Manage apps / App Lock rows: hidden/locked sets read once, not copied per row.
manage = (java / 'ManageAppsActivity.java').read_text()
check('hiddenSet.contains(e.pkg)' in manage)
check('lockedSet.contains(e.pkg)' in manage)
locksrc = (java / 'LockActivity.java').read_text()
check('lockedSet.contains(e.pkg)' in locksrc)
# App Lock toggle updates its row in place; it must not rebuild (which
# re-queried PackageManager) or restore focus by index on every tap.
lseg3 = locksrc[locksrc.index('v.setOnClickListener'):locksrc.index('rows.addView(v);')]
check('view.findViewById(R.id.lock_state)' in lseg3)
check('buildRows();' not in lseg3)
check('rows.getChildAt(idx)' not in locksrc)
# shapedIcon allocates one bitmap per icon (draws clipped, no intermediate).
tseg = theme[theme.index('public static Bitmap shapedIcon'):]
check(tseg.count('Bitmap.createBitmap') == 1)
check('Bitmap src' not in tseg)
check('drawBitmap(src' not in tseg)
check('d.draw(c2)' in tseg)
# focusMotion queries the system animator setting once per focus change.
fmseg = theme[theme.index('public static void focusMotion'):theme.index('/** Palette')]
check(fmseg.count('reducedMotion(v.getContext())') == 1)
check('boolean reduced = reducedMotion' in fmseg)
# Glass wallpaper gradients are cached by bounds/theme, not rebuilt per draw.
glass = (java / 'Glass.java').read_text()
check('shaderW' in glass)
check('rebuildShaders' in glass)
check('(int) w != shaderW' in glass)
# Folder screen queries PackageManager once per resume, not once per build.
check('catalog == null' in folder)
check('catalog = null' in folder[folder.index('protected void onResume'):])
check('Map<String, AppEntry> byPkg = catalog;' in folder)
# An unchanged wallpaper file is not re-decoded on every resume.
wseg2 = home[home.index('private void applyWallpaper'):home.index('static Bitmap decodeSampled')]
check('lastModified()' in wseg2)
check('wallpaperStamp' in wseg2)
check('wallpaperView.getVisibility() == View.VISIBLE' in wseg2)
# D-pad: a vanished focused tile lands on the first tile (or the sidebar item
# when the grid is empty) instead of stranding focus entirely.
ftseg = home[home.index('private void focusTile'):]
check('grid.getChildAt(0).requestFocus()' in ftseg)
check('sidebar.focusItem(Sidebar.idForView(currentView))' in ftseg)
check('sidebar.focusItem(Sidebar.idForView(currentView))' in home[home.index('protected void onResume'):home.index('private void reload')])
# Folder screen: same fallback, to the Rename button when the folder is empty.
check('R.id.btn_rename' in folder[folder.index('private void buildGrid'):])
# Utility rows are focusable even without a click listener, so the
# informational "No notifications" row can hold initial focus.
util = (java / 'UtilityRows.java').read_text()
check('row.setFocusable(true)' in util)
check('setFocusable(click != null)' not in util)
check('row.setClickable(click != null)' in util)
print(f'Access audit: {checks} source-level checks passed')
