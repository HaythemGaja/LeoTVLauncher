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
print(f'Access audit: {checks} source-level checks passed')
