package com.leo.tvlauncher;

import android.content.Context;
import android.content.SharedPreferences;

import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.HashSet;
import java.util.Set;

/** Stores the PIN as a salted SHA-256 hash plus the set of locked packages. */
public class PinStore {
    private static final String PREFS = "leo_tv_launcher";
    private static final String KEY_HASH = "pin_hash";
    private static final String KEY_SALT = "pin_salt";
    private static final String KEY_LOCKED = "locked_apps";

    public static boolean hasPin(Context c) {
        return prefs(c).contains(KEY_HASH);
    }

    /** Create a portable "salt:hash" PIN token (used for the main PIN and folder PINs). */
    public static String makeHash(String pin) {
        byte[] saltBytes = new byte[16];
        new SecureRandom().nextBytes(saltBytes);
        StringBuilder salt = new StringBuilder(saltBytes.length * 2);
        for (byte b : saltBytes) salt.append(String.format("%02x", b));
        return salt + ":" + sha(salt + "|" + pin);
    }

    public static boolean checkHash(String stored, String pin) {
        if (stored == null) return false;
        int i = stored.indexOf(':');
        if (i < 0) return false;
        String salt = stored.substring(0, i);
        return equalUtf8(stored, salt + ":" + sha(salt + "|" + pin));
    }

    /** Constant-time equality for hash tokens (String.equals exits at the first mismatch). */
    private static boolean equalUtf8(String a, String b) {
        try {
            return MessageDigest.isEqual(
                    a.getBytes("UTF-8"), b.getBytes("UTF-8"));
        } catch (Exception e) {
            return false;
        }
    }

    public static final int MAX_PIN_FAILURES = 5;
    public static final long PIN_LOCK_MS = 60000L;

    /** Lock expiry for a failure count ending at {@code lastFailureMs}; 0 means no lock. */
    public static long lockoutUntil(int failures, long lastFailureMs) {
        return failures >= MAX_PIN_FAILURES ? lastFailureMs + PIN_LOCK_MS : 0;
    }

    /** Milliseconds left in the wrong-PIN lockout, or 0 when PIN entry is allowed. */
    public static long lockRemainingMs(Context c) {
        long until =
                lockoutUntil(
                        prefInt(c, "pin_fails", 0), prefLong(c, "pin_lock_base", 0));
        return Math.max(0, until - System.currentTimeMillis());
    }

    /** Count one wrong main-PIN attempt; locks PIN entry after MAX_PIN_FAILURES in a row. */
    public static void recordPinFailure(Context c) {
        int fails = prefInt(c, "pin_fails", 0) + 1;
        prefs(c)
                .edit()
                .putInt("pin_fails", fails)
                .putLong("pin_lock_base", System.currentTimeMillis())
                .apply();
    }

    public static void clearPinFailures(Context c) {
        prefs(c).edit().putInt("pin_fails", 0).putLong("pin_lock_base", 0).apply();
    }

    public static void setPin(Context c, String pin) {
        prefs(c)
                .edit()
                .putString(KEY_HASH, makeHash(pin))
                .putInt("pin_ver", 2)
                .putInt("pin_fails", 0)
                .putLong("pin_lock_base", 0)
                .apply();
    }

    /** True when a pre-v1.7 digit PIN exists that can never be entered again. */
    public static boolean needsMigration(Context c) {
        return hasPin(c) && prefInt(c, "pin_ver", 1) < 2;
    }

    /** One-time reset: drops the old digit PIN and old folder PINs. Keeps the locked-app list. */
    public static void migrate(Context c) {
        clearPin(c);
        FolderStore.clearAllPins(c);
        prefs(c).edit().putInt("pin_ver", 2).apply();
    }

    public static void clearPin(Context c) {
        prefs(c)
                .edit()
                .remove(KEY_HASH)
                .remove(KEY_SALT)
                .putInt("pin_fails", 0)
                .putLong("pin_lock_base", 0)
                .apply();
    }

    public static boolean checkPin(Context c, String pin) {
        String stored = prefString(c, KEY_HASH, "");
        if (stored.contains(":")) return checkHash(stored, pin);
        // Legacy format from v1.0.
        String salt = prefString(c, KEY_SALT, "");
        return !stored.isEmpty() && equalUtf8(stored, sha(salt + "|" + pin));
    }

    public static Set<String> lockedApps(Context c) {
        return prefStringSet(c, KEY_LOCKED);
    }

    public static void setLocked(Context c, String pkg, boolean locked) {
        Set<String> s = lockedApps(c);
        if (locked) s.add(pkg); else s.remove(pkg);
        prefs(c).edit().putStringSet(KEY_LOCKED, s).apply();
    }

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    // Wrong-typed values (e.g. from a restored backup) fall back to the default
    // instead of throwing ClassCastException during PIN checks.
    private static String prefString(Context c, String k, String def) {
        try {
            return prefs(c).getString(k, def);
        } catch (ClassCastException e) {
            return def;
        }
    }

    private static int prefInt(Context c, String k, int def) {
        try {
            return prefs(c).getInt(k, def);
        } catch (ClassCastException e) {
            return def;
        }
    }

    private static long prefLong(Context c, String k, long def) {
        try {
            return prefs(c).getLong(k, def);
        } catch (ClassCastException e) {
            return def;
        }
    }

    private static Set<String> prefStringSet(Context c, String k) {
        try {
            return new HashSet<>(prefs(c).getStringSet(k, new HashSet<String>()));
        } catch (ClassCastException e) {
            return new HashSet<>();
        }
    }

    private static String sha(String s) {
        try {
            MessageDigest d = MessageDigest.getInstance("SHA-256");
            byte[] b = d.digest(s.getBytes("UTF-8"));
            StringBuilder sb = new StringBuilder(b.length * 2);
            for (byte x : b) sb.append(String.format("%02x", x));
            return sb.toString();
        } catch (Exception e) {
            return "";
        }
    }
}
