package com.leo.tvlauncher;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/**
 * Opens the user's chosen app when the TV boots — but only when Leo is the default launcher, so it
 * never hijacks boot for another launcher.
 */
public class BootReceiver extends BroadcastReceiver {

    @Override
    public void onReceive(Context c, Intent intent) {
        if (!Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
        String pkg = HomePrefs.bootApp(c);
        if (pkg == null || pkg.isEmpty()) return;
        if (!Apps.isDefaultHome(c)) return;
        // A PIN-locked boot app must not open at power-on without the PIN. Honor the
        // same re-lock window as Apps.openApp; outside it, boot to Leo home instead.
        if (PinStore.hasPin(c) && PinStore.lockedApps(c).contains(pkg)) {
            int mins = HomePrefs.relockMinutes(c);
            long idle = System.currentTimeMillis() - HomePrefs.lastUnlock(c);
            if (mins <= 0 || idle < 0 || idle > mins * 60000L) return;
        }
        try {
            Intent launch = c.getPackageManager().getLaunchIntentForPackage(pkg);
            if (launch == null)
                launch = c.getPackageManager().getLeanbackLaunchIntentForPackage(pkg);
            if (launch == null) return;
            launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            c.startActivity(launch);
            HomePrefs.pushRecent(c, pkg);
        } catch (Exception ignored) {
        }
    }
}
