package com.leo.tvlauncher;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.HashSet;
import java.util.Iterator;
import java.util.Map;
import java.util.Set;

/**
 * Backup & restore for launcher settings (favorites, folders, hidden apps,
 * theme, sidebar, ...). PIN credentials are never written to or read from a
 * backup file: the main PIN hash stays on the device, and folder PINs are
 * stripped from the exported folders. Everything else in SharedPreferences
 * is serialized so future settings are covered automatically.
 */
public class BackupUtil {

    private static final String PREFS = "leo_tv_launcher";
    private static final String APP_ID = "leo-tv-launcher";

    public static JSONObject export(Context c) {
        SharedPreferences p = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        JSONObject out = new JSONObject();
        JSONObject data = new JSONObject();
        try {
            out.put("app", APP_ID);
            out.put("v", 1);
            for (Map.Entry<String, ?> e : p.getAll().entrySet()) {
                // Credentials never leave the device in a backup file: with a
                // 4-arrow PIN, anyone holding the file could brute-force the hash.
                if ("pin_hash".equals(e.getKey()) || "pin_salt".equals(e.getKey())) continue;
                if ("folders_json".equals(e.getKey())) {
                    String scrubbed = scrubFolderPins(e.getValue());
                    if (scrubbed == null) continue; // Fail closed: no folders rather than PINs.
                    data.put(e.getKey(), scrubbed);
                    continue;
                }
                Object v = e.getValue();
                if (v instanceof Set) {
                    JSONArray a = new JSONArray();
                    for (Object s : (Set<?>) v) a.put(String.valueOf(s));
                    data.put(e.getKey(), a);
                } else {
                    data.put(e.getKey(), JSONObject.wrap(v));
                }
            }
            out.put("data", data);
        } catch (Exception ignored) {
        }
        return out;
    }

    /** folders_json with every per-folder "pin" field removed, or null if unreadable. */
    private static String scrubFolderPins(Object v) {
        try {
            JSONArray arr = new JSONArray(String.valueOf(v));
            for (int i = 0; i < arr.length(); i++) {
                Object item = arr.get(i);
                if (item instanceof JSONObject) ((JSONObject) item).remove("pin");
            }
            return arr.toString();
        } catch (Exception e) {
            return null;
        }
    }

    /** @return null on success, or an error message. */
    public static String importData(Context c, String json) {
        try {
            JSONObject backup = new JSONObject(json);
            if (!APP_ID.equals(backup.optString("app", ""))) {
                return "Not a Leo TV Launcher backup";
            }
            if (backup.optInt("v", 1) != 1) {
                return "Unsupported backup version";
            }
            JSONObject data = backup.getJSONObject("data");
            SharedPreferences prefs = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            // The device PIN is not backup data: keep the installed one (also when
            // the file carries a PIN hash from an older backup) instead of clearing it.
            String keepHash = null;
            String keepSalt = null;
            try {
                keepHash = prefs.getString("pin_hash", null);
                keepSalt = prefs.getString("pin_salt", null);
            } catch (ClassCastException ignored) {
            }
            SharedPreferences.Editor ed = prefs.edit();
            ed.clear();
            Iterator<String> keys = data.keys();
            while (keys.hasNext()) {
                String k = keys.next();
                Object v = data.get(k);
                if (v instanceof JSONArray) {
                    Set<String> s = new HashSet<>();
                    JSONArray a = (JSONArray) v;
                    for (int i = 0; i < a.length(); i++) {
                        Object item = a.get(i);
                        if (!(item instanceof String)) {
                            return "Backup file has an unsupported value";
                        }
                        s.add((String) item);
                    }
                    ed.putStringSet(k, s);
                } else if (v instanceof JSONObject || v instanceof Double || v instanceof Float) {
                    return "Backup file has an unsupported value";
                } else if (v instanceof Integer) {
                    ed.putInt(k, (Integer) v);
                } else if (v instanceof Long) {
                    ed.putLong(k, (Long) v);
                } else if (v instanceof Boolean) {
                    ed.putBoolean(k, (Boolean) v);
                } else if (v == JSONObject.NULL) {
                    ed.remove(k);
                } else {
                    ed.putString(k, String.valueOf(v));
                }
            }
            if (keepHash != null) {
                ed.putString("pin_hash", keepHash);
                if (keepSalt != null) ed.putString("pin_salt", keepSalt);
                ed.putInt("pin_ver", 2);
            } else {
                ed.remove("pin_hash");
                ed.remove("pin_salt");
            }
            ed.apply();
            return null;
        } catch (Exception e) {
            return "Couldn't read that backup file";
        }
    }
}
