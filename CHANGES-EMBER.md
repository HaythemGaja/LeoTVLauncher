# CHANGES-EMBER — LeoTVLauncher perfecting pass (fresh eyes)

Date: 14 Dec 2026. Scope: read the whole tree as if new, fix real defects with the
smallest correct change, restate the rest. No redesign, no new features, no layout
or content changes beyond row order/visibility (one disclosed exception below).
No commit, no push, no remotes touched, no emulator started. No keystore or build
output was left in the tree.

## Results at a glance

- Baseline (before fixes): TileMetricsTest 683 assertions passed;
  check-access.py 18 checks passed; check-home-glass.py 24 checks passed;
  APK build OK (341,377 bytes, signed, zipaligned).
- After fixes: TileMetricsTest 683 assertions passed (unchanged code path);
  check-access.py 41 checks passed (see test note); check-home-glass.py 24 checks
  passed; APK build OK (341,377 bytes, signed, zipaligned).
- Host probe for the new PIN lockout arithmetic: all checks passed
  (throwaway probe in /tmp, not committed; see Verification).

## Fixes applied

1. **Notifications bypassed the app PIN.** `NotificationsActivity` launched the
   tapped notification's app directly, so a PIN-locked app opened with no PIN
   (the blocker already named in REDESIGN.md). The private direct-launch helper
   is removed; taps now build an `AppEntry` and call `Apps.openApp`, which applies
   the PIN check, re-lock timer, Leanback fallback, and recents recording.
   Removed code (disclosed): `NotificationsActivity.openApp(String, String)` and
   the now-unused `Intent` import.

2. **Backup restore accepted unvalidated files.** In `BackupUtil.importData`:
   unsupported backup versions (`v != 1`) are now rejected; nested JSON objects
   and floating-point numbers are rejected instead of being silently stored as
   strings (a crafted `72.5` for `icon_size` would otherwise become a String and
   crash `getInt` later); string-set arrays must contain only strings. Rejection
   happens before `apply()`, so current settings stay intact. In
   `SettingsActivity`: restore reads are capped at 1 MiB (1,048,576 bytes) so a
   huge picked file cannot exhaust memory, backup/restore streams are closed in
   `finally`, and wallpaper saving now honors `Bitmap.compress` failure and
   always closes the output stream.

3. **Unlimited PIN guesses against a 256-combination PIN.** The arrow PIN has
   only 4^4 = 256 values and entry was unlimited. `PinStore` now persists a
   consecutive-failure count: after 5 wrong verification attempts (app unlock,
   App Lock verify, folder unlock, exit-kids, settings unlock), PIN entry is
   blocked for 60 seconds from the last failure; success, PIN set, or PIN clear
   resets the counter. `PinActivity` refuses arrows while locked and shows the
   wait time. Also fixed in the same pass: rapid arrow repeats could queue
   duplicate submits (220 ms delay); submit is now queued once and the entered
   PIN is consumed at submit start.

4. **"Sleep TV" actually requested shutdown (disclosed content fix).**
   `QuickSettingsActivity` sent `ACTION_REQUEST_SHUTDOWN` (system shutdown
   prompt) under the label "Sleep TV / Turn the screen off". There is no public
   third-party sleep-screen API (`PowerManager.goToSleep` needs the privileged
   `DEVICE_POWER` permission), so the honest smallest fix is the label: the row
   now reads "Shut down TV / Shows the shutdown prompt". This is the one text
   change in the pass; the action itself is unchanged.

5. **Empty category strip on two screens.** `ManageAppsActivity` and
   `SidebarCustomActivity` reuse `activity_settings.xml` but never populate the
   category tabs, leaving a blank margined strip. Both now hide
   `settings_category_scroll`, as Notifications and Quick settings already did.
   Visibility-only change.

6. **Folder id collisions and all-or-nothing folder parsing.** `FolderStore.create`
   used `"f" + currentTimeMillis`, so folders created in the same millisecond
   (auto-folders creates several in a loop) could share an id; `moveTo` would
   then add apps to every folder with that id. Ids are now UUIDs. Folder parsing
   is now per-entry resilient: one corrupt entry is skipped instead of voiding
   the whole folder list (which a later save would then overwrite permanently).

7. **Kids setup went stale.** `KidsSetupActivity` built its list only in
   `onCreate`, so returning after a theme change kept old colors/shapes. It now
   rebuilds in `onResume` (the `onCreate` build call was removed; disclosed),
   steals focus only when nothing is focused, and preserves allowed-app order
   with a `LinkedHashSet` instead of hash order.

8. **Stale non-kids screens could survive under Home.** Entering kids mode from
   Home did not remove already-open settings-style screens underneath, which
   would resume with the full sidebar and unrestricted rows. `BaseSidebarActivity`
   now finishes immediately on resume while kids mode is on (same guard added to
   `LockActivity`, which does not extend the base class).

9. **Duplicate self-launches from the sidebar.** Tapping Notifications inside
   Notifications (or Quick settings inside Quick settings) pushed another copy
   of the same screen. `BaseSidebarActivity.onSidebarAction` now no-ops those
   two self-actions, like it already did for Settings.

10. **Reused FolderActivity showed the wrong folder.** `onNewIntent` only called
    `setIntent`; with CLEAR_TOP|SINGLE_TOP reuse, `folderId` stayed at the old
    folder. It now re-reads `folder_id`, re-checks existence and the folder PIN
    gate, and rebuilds title/grid (mirroring `onCreate`/`onResume`).

11. **Latent null theme in HomeActivity.** `buildGrid` dereferences `theme`, but
    `theme` was only set in `reload()` (onResume); the onCreate path was saved
    only by the grid width still being zero. `theme` is now initialized in
    `onCreate` before handling nav extras.

12. **Possible null-label crash in app query.** `Apps.query` called
    `ri.loadLabel(pm).toString()` unguarded; a null label would crash home
    building and sorting. It now falls back to the package name.

13. **Stale build header.** `build-apk.sh` comment claimed versionCode 1 / 1.0;
    the script builds 15 / 2.4. Comment corrected (script logic untouched).

14. **Tests extended.** `tests/check-access.py` now counts checks (was a hardcoded
    count) and pins fixes 1–10. The old assertion that NotificationsActivity
    contains a direct Leanback launch was replaced by assertions that it uses
    `Apps.openApp` and contains no direct launch calls — that assertion had
    pinned the bypass. 18 checks became 41 checks, all passing.

## Found, not fixed (with mechanism)

- **PIN space is still 256 combinations.** Lockout (fix 3) slows online guessing
  to about 5 tries per minute after the first lock, but anyone who copies the
  preferences file can still test all 256 arrow PINs offline instantly. Making
  the PIN longer is a product/UX decision, not a smallest-fix change.
- **Weak PIN storage beyond the lockout.** Salts come from
  `currentTimeMillis` + `Math.random` (predictable), SHA-256 is unstretched for
  a 256-value space, and `checkPin` compares with `String.equals` (not
  constant-time). A better salt RNG would not change the offline result while
  the PIN space stays at 256, so it was left and is disclosed here.
- **Re-lock timer trusts the wall clock.** `Apps.openApp` compares
  `System.currentTimeMillis() - lastUnlock`; setting the TV clock backwards
  makes idle time negative and extends the unlocked window. A correct fix
  needs elapsed-realtime storage plus migration of existing values.
- **Folder PIN shares the main failure counter.** By design in fix 3, folder
  unlock failures count toward the same 5-strike lockout and a folder success
  clears it. Folder PINs remain independently brute-forceable offline (256
  space) and have no separate online counter beyond the shared one.
- **Boot launch remains vendor-dependent.** `BootReceiver` still requires Leo
  as default Home and Android/vendor background-start rules may still block
  `startActivity` from the receiver on Android 10+. No overlay permission was
  added to evade this (per the existing audit in REDESIGN.md).
- **CI signing cannot match installed copies.** `.github/workflows/build-apk.yml`
  generates a fresh debug key per run, while README/BUILD_NOTES require the
  shared `../debug.keystore` for updates over existing installs. Fixing this
  needs a secret-managed key (owner decision); the workflow was left unchanged.
- **Backup trust model unchanged.** Restore still replaces all settings,
  including the PIN hash, from the user-picked file. Validation now bounds
  size, version, and value types; trusting the file itself remains the user's
  explicit choice, as designed.
- **Dead code left in place (no reachable defect).** `HomePrefs.moveInOrder`
  (swap-based, unused; live move uses remove/insert in HomeActivity),
  `AppEntry.isTile()`/`tileEmoji()`, `res/layout/item_app.xml`,
  `res/drawable/pin_btn.xml`, the meaningless `aggressive` branch in
  `SettingsActivity.requestHomeRole` (both arms open the picker), unused
  `Shortcut.emoji`/`inflater` in QuickSettingsActivity, and subclass `theme`
  fields shadowing `BaseSidebarActivity.theme`. Removing them would be churn
  beyond defect fixing; listed here so a future cleanup can take them.
- **Cosmetic inconsistencies left.** Lock/Kids/Folder menus show the original
  app label instead of the custom rename (README only promises display labels
  on home, recents, folders, Manage apps); the sidebar Quick settings glyph
  falls back to the gear icon while its customize name shows the ⚡ emoji;
  the home hint says "◀ Menu" although no Menu-key handler exists.
- **Notification listener declaration unverified on device.** The service
  keeps `exported=false` with the system-only permission, per the prior audit
  retained in REDESIGN.md. Whether every OEM binds it correctly still needs a
  device check.
- **Large-library performance untouched.** Home still builds an eager
  GridLayout of real views (already noted in REDESIGN.md). No recycling or
  background catalog work was attempted in this pass.

## Verification (exact)

Commands run on this machine (JDK 17.0.21.1 at /tmp/jdk17; Android SDK at
~/Android/Sdk with build-tools 34.0.0 and platform android-34):

- Baseline, before fixes: `bash tests/run-tests.sh` → "TileMetrics: 683
  assertions passed"; `python3 tests/check-access.py` → "Access audit: 18
  source-level checks passed"; `python3 tests/check-home-glass.py` → "Glass
  home: 24 structural/alpha checks passed"; `./build-apk.sh` in a /tmp copy
  with sibling sdk/jdk symlinks and a throwaway debug key → BUILD OK,
  apksigner verify OK, zipalign OK, 341,377 bytes.
- After fixes, in the real tree: `bash tests/run-tests.sh` → 683 assertions
  passed; `python3 tests/check-access.py` → 41 checks passed;
  `python3 tests/check-home-glass.py` → 24 checks passed.
- After fixes, APK rebuilt the same /tmp way → BUILD OK, verify OK,
  zipalign OK, 341,377 bytes. The built dex was checked to contain
  "Shut down TV", "Too many wrong tries", and "Unsupported backup version",
  and to contain no "Sleep TV" string.
- PIN lockout arithmetic was executed on the host JVM against android.jar
  stubs (throwaway /tmp probe, not committed): lockoutUntil boundaries
  (4 failures = no lock, 5th = +60s, later failures re-lock) and PIN hash
  make/check round-trip all passed. The probe exercised only pure static
  methods; no Android runtime was involved.
- Build artifacts and the throwaway keystore exist only under /tmp. The repo
  tree contains no build output and no keystore. Nothing was committed.

## Unverified plainly

Everything that needs an Android runtime is unverified: no emulator was
started (per instructions) and no TV was available. Specifically unverified:
D-pad focus behavior after every fix; PIN lockout countdown text and timing
with a real remote (including key-repeat mashing); notification tap on a
locked app prompting for the PIN on device; backup export/restore round-trip
and the 1 MiB rejection on device; kids-mode stale-screen finish; reused
FolderActivity rebuild; folder UUID ids with existing saved folders; visuals,
animations, dialog blur, and Light-theme rendering. Host tests above are
layout arithmetic and source-structure checks, plus a compile/sign/align
build — they are not device evidence.

---

# CHANGES-EMBER — second fresh-eyes pass

Date: 15 Dec 2026. Scope: same rules as the first pass (smallest correct
change, no redesign or new features, row order/visibility only, no commit,
no push, no emulator, no keystore or build output left in the tree). The
first-pass section above stands as written; nothing in it was redone. This
section records only what the second read of the whole tree found beyond it.

## Results at a glance

- Baseline (tree as found, first-pass fixes in): TileMetricsTest 683
  assertions passed; check-access.py 41 checks passed;
  check-home-glass.py 24 checks passed; APK build OK (341,377 bytes,
  signed, zipaligned).
- After second-pass fixes: TileMetricsTest 683 assertions passed;
  check-access.py 70 checks passed (29 new checks pin the fixes below);
  check-home-glass.py 24 checks passed; APK build OK (341,377 bytes,
  signed, zipaligned; dex confirmed to contain the new prefs helpers).
- Negative probe: the extended check-access.py run against a pristine
  baseline copy fails at the first new check (AssertionError, exit 1),
  so the new pins discriminate instead of passing vacuously.

## Fixes applied

1. **Settings PIN lock bypassed via the kids-mode shortcut.** With
   "Lock settings with PIN" on, the sidebar Settings entry correctly
   routed through PIN verification, but `HomeActivity.enterKidsMode`
   opened `SettingsActivity` directly when no kids apps were chosen yet —
   no PIN asked. `SettingsActivity` now self-gates in `onCreate` (the
   same pattern `LockActivity` already used): when the lock is on and no
   verified entry is present it opens `MODE_VERIFY_SETTINGS` and
   finishes. `PinActivity` marks its successful settings entry with
   `verified=true` so the gate does not loop. The two existing checked
   call sites behave as before.

2. **A wrong-typed restored setting bricked the launcher.**
   `BackupUtil` (hardened in the first pass) still let a backup store,
   for example, `"kids_mode": "yes"` or `"icon_size": "abc"` as strings.
   Every later read (`getBoolean`, `getInt`, `getString`,
   `getStringSet`) then threw `ClassCastException` — on the home build
   path, so the launcher crash-looped until its data was cleared. Reads
   in `HomePrefs`, `Theme`, and `PinStore` now go through small tolerant
   helpers that return the same defaults on `ClassCastException`
   (`FolderStore` and the JSON-list readers already caught broadly and
   were left alone). A poisoned key now degrades to its default; all
   other restored keys still apply. No backup-file schema was added, so
   future keys need no table maintenance.

3. **Opening a vanished app crashed instead of toasting.** `Apps.launch`
   and the PIN-unlock launch in `PinActivity` called `startActivity`
   unguarded; an app uninstalled (or made non-exported) after the grid
   was built raised `ActivityNotFoundException`/`SecurityException` and
   crashed the launcher. Both now catch and toast "Can't open …", and a
   failed open no longer records a recent. `Apps.query` also skips
   resolve results with a null `activityInfo` instead of dereferencing
   it. (`BootReceiver` already wrapped its launch in try/catch.)

4. **Moving the TV clock backwards extended the PIN re-lock window.**
   `Apps.openApp` compared wall-clock idle time against the re-lock
   limit, so a negative idle time (clock set back) counted as "recently
   unlocked" indefinitely. Negative idle now re-asks for the PIN
   (fail-safe one-line clamp). The first pass's wall-clock limitation
   otherwise stands: a forwards jump already re-asked, and a proper
   elapsed-realtime migration was not attempted.

5. **One bad package entry dropped the whole folder.** The first pass
   made folder parsing per-entry resilient, but inside a folder a single
   non-string element in `apps` still threw and skipped the entire
   folder — and the next save would then have persisted that loss.
   App entries are now skipped individually.

6. **Screens kept building rows after the base class finished them.**
   The first pass made `BaseSidebarActivity` (and `LockActivity`) finish
   on resume in kids mode, but subclass `onResume` methods continued
   executing afterwards — rebuilding settings-style rows on a finishing
   activity for at least a frame, and in `FolderActivity` dereferencing
   views that the folder-PIN/`onNewIntent` finish path may never have
   created. Every `BaseSidebarActivity` subclass now returns when
   `isFinishing()` after `super.onResume()` (`FolderActivity` also
   guards a null title view), and `BaseSidebarActivity.onResume` itself
   returns when no sidebar content was set. This also covers the new
   settings self-gate (fix 1) finishing in `onCreate`.

7. **D-pad focus was lost after in-place row rebuilds.** `HomeActivity`,
   `FolderActivity`, `LockActivity`, and `SettingsActivity` restore
   focus after rebuilding their grids/rows; `ManageAppsActivity` (hide/
   unhide, uninstalled-system-app callback), `SidebarCustomActivity`
   (show/hide/move), and `NotificationsActivity` ("Clear all") rebuilt
   with no restore, leaving focus on a detached row. All three now
   capture the focused row index before rebuilding and restore it after
   (the `LockActivity` pattern), including on `NotificationsActivity`'s
   early-return paths via a small `restoreFocus` helper.

8. **Wallpaper picker streams leaked when decoding threw.**
   `SettingsActivity.saveWallpaper` closed its two input streams only on
   the success path. Both decodes now close in `finally` (the output
   stream already did, since the first pass).

9. **Queued PIN submit could fire after the PIN screen was destroyed.**
   The 220 ms delayed submit in `PinActivity` was never cancelled;
   `onDestroy` now removes pending callbacks. (Back during the window
   already shrank the PIN to a no-op submit; this closes the remaining
   destroy paths.)

10. **README still advertised "Sleep TV"** after the first pass relabeled
    the row "Shut down TV". README wording corrected (disclosed
    documentation fix; the historical BUILD_NOTES entry was left as
    history).

11. **Tests extended.** `tests/check-access.py` gained 29 source-level
    checks pinning fixes 1–10 (settings self-gate and verified entry,
    finishing guards in all seven sidebar subclasses, tolerant prefs
    helpers in all three prefs classes, launch guards, relock clamp,
    per-app folder parsing, focus restore, stream closes, queued-submit
    cancellation, README label). 41 checks became 70 checks, all
    passing; the negative probe above confirms they fail on the
    pre-fix tree.

## Found, not fixed (with mechanism)

New in this pass; the first-pass "Found, not fixed" list still stands as
written there and is not repeated.

- **Boot app ignores the app PIN.** `BootReceiver` launches the chosen
  boot app directly with no PIN or re-lock check, so a PIN-locked app
  chosen as the boot app opens at power-on without a PIN. Honoring the
  lock from a broadcast receiver needs a product decision (silently skip
  the boot launch when locked?) and still faces the Android 10+
  background-activity-start limits noted in the first pass. Left.
- **`Glass.wallpaper` drawable ignores alpha.** Its `setAlpha` (and
  `setColorFilter`) are no-ops, so any framework alpha animation on a
  view using this background would not fade it. No current screen
  animates that alpha; fixing means storing the alpha and applying it
  to the paint in `draw`. Cosmetic; left.
- **`HomePrefs.getList` keeps a valid prefix on corrupt data.** If one
  array element is non-string, the valid prefix is returned and the next
  write persists only that prefix. Returning all-or-nothing would lose
  the whole list on the next write instead; either way corrupt data
  degrades. Left.
- **`Theme.shapedIcon` never recycles its intermediate bitmap.** Native
  memory is held until GC; icon counts are bounded by the app list.
  Performance only; left.
- **`TileMetrics.width` fit invariant breaks at absurd widths.** Width
  clamps to at least 1 px, so at widths below the margins the
  tiles-plus-margins fit property asserted in TileMetricsTest can fail.
  Unreachable at TV panel widths; the test covers the realistic range.
  Left.
- **Sidebar clock is always 24-hour.** `Sidebar.tick` formats `HH:mm`
  regardless of locale. Cosmetic; left.
- **PIN lockout failure counter still trusts the wall clock** and the
  PIN space/storage items from the first pass are unchanged by this
  pass (the negative-idle clamp in fix 4 is the only clock change).

## Verification (exact)

Commands run on this machine (JDK 17 at /tmp/jdk17; Android SDK at
~/Android/Sdk with build-tools 34.0.0 and platform android-34):

- Baseline, before second-pass fixes: `bash tests/run-tests.sh` → 683
  assertions passed; `python3 tests/check-access.py` → 41 checks passed;
  `python3 tests/check-home-glass.py` → 24 checks passed; `./build-apk.sh`
  in a /tmp copy with sibling sdk/jdk symlinks and a throwaway debug key →
  BUILD OK, apksigner verify OK, zipalign OK, 341,377 bytes.
- After fixes, in the real tree: `bash tests/run-tests.sh` → 683
  assertions passed; `python3 tests/check-access.py` → 70 checks passed;
  `python3 tests/check-home-glass.py` → 24 checks passed.
- Negative probe: the extended check-access.py against the pristine
  baseline copy in /tmp fails with AssertionError (exit 1) at the first
  new check, confirming the pins bite.
- After fixes, APK rebuilt the same /tmp way → BUILD OK, verify OK,
  zipalign OK, 341,377 bytes (identical total size by coincidence of
  zipalign padding; md5 differs from baseline). The built dex contains
  the new `prefStringSet`/`prefBool` helper names (absent in the
  baseline dex), contains "Shut down TV" once, and contains no
  "Sleep TV" string.
- Build artifacts and the throwaway keystore exist only under /tmp. The
  repo tree contains no build output and no keystore (verified by
  listing). Nothing was committed.

## Unverified plainly

Everything that needs an Android runtime is unverified: no emulator was
started (per instructions) and no TV was available. Specifically
unverified for this pass: the settings self-gate redirecting to the PIN
pad on device (including from the kids-mode shortcut) with no loop;
focus visibility for one frame during the finishing-guard change;
wrong-typed backup restore no longer crash-looping on device (the host
cannot run real SharedPreferences — android.jar stubs only, so this is
pinned at source level, not executed); stale-tile "Can't open" toast;
backwards-clock PIN prompt; focus position after hide/show/clear-all
rebuilds with a real remote; folder containing a corrupt entry still
showing its other apps; wallpaper picking from a device file provider.
Host tests are layout arithmetic and source-structure checks, plus a
compile/sign/align build — they are not device evidence. The first
pass's unverified list also still applies.

---

# CHANGES-EMBER — third targeted pass (buildability, README, PIN/security)

Date: 15 Dec 2026. Scope: themes only — clean-checkout buildability, README
accuracy, security (PIN gating on every entry point including
notifications/deep links, exported components, credential storage). The
first- and second-pass sections above stand; nothing in them was redone.
Same rules: evidence before fix, smallest correct change, no commit, no
push, no emulator, no keystore or build output left in the tree.

## Results at a glance

- Baseline (tree as found): TileMetricsTest 683 assertions passed;
  check-access.py 70 checks passed; check-home-glass.py 24 checks passed.
  Clean-copy `./build-apk.sh` failed immediately (aapt2 path error, below).
- After fixes: TileMetricsTest 683 assertions passed; check-access.py
  90 checks passed (20 new pins); check-home-glass.py 24 checks passed;
  clean build in /tmp OK (345,473 bytes, signed, zipaligned) using only
  `ANDROID_HOME`/`JAVA_HOME` fallbacks and an auto-created keystore.
- Negative probe: the extended check-access.py against a pristine
  pre-pass-3 copy fails with AssertionError (exit 1), so the new pins bite.

## Fixes applied

1. **Home long-press could remove an app lock with no PIN.**
   `HomeActivity.onOrganizeItem` toggled `PinStore.setLocked` directly, so
   long-press → "🔓 Unlock app" silently unlocked any locked app for anyone
   holding the remote. The lock item now routes through
   `PinActivity.MODE_VERIFY` (which opens the PIN-gated App Lock screen,
   where toggles already lived), with a short toast. The no-PIN-yet path
   (open MODE_SET) is unchanged.

2. **Folder long-press menu bypassed the folder PIN.**
   `HomeActivity.showFolderMenu` offered Rename/Delete folder with no
   folder-PIN check; deleting a pinned folder destroyed its PIN protection
   without ever asking. Pinned folders now route through
   `PinActivity.MODE_UNLOCK_FOLDER` first (success opens the verified
   folder screen, where rename/delete also exist behind the gate).
   Unpinned folders keep the direct menu.

3. **Boot receiver opened a PIN-locked boot app at power-on** (recorded as
   found-not-fixed in pass 2; fixed here under the every-entry-point
   theme). `BootReceiver` now applies the same check as `Apps.openApp`:
   when the boot app is PIN-locked and the re-lock window has expired
   (or is "always ask", or the clock jumped backwards), the launch is
   skipped and the TV boots to Leo home; inside the window it launches
   as before. No recent is recorded for a skipped launch.

4. **Credential storage in `PinStore`.** Salts came from
   `currentTimeMillis` + `Math.random` (predictable, low entropy); they
   now come from `SecureRandom` (16 bytes, hex). Hash-token comparison
   used `String.equals`; `checkHash` and the legacy v1.0 check now use
   constant-time `MessageDigest.isEqual`. Token format is unchanged, so
   existing stored PINs and folder PINs still verify (host-probed below).
   The 256-combination PIN space itself is unchanged (pass 1 item): this
   hardens storage, it does not make offline brute force of 256 values
   slower in any meaningful way.

5. **Backup files carried PIN credentials.** `BackupUtil.export` dumped
   the whole preferences file, including `pin_hash`/`pin_salt` and, inside
   `folders_json`, every folder PIN — anyone holding the JSON could
   brute-force the 4-arrow PINs offline instantly. Export now skips the
   PIN keys and strips each folder's `pin` field (fail-closed: unreadable
   `folders_json` is omitted rather than exported). `importData` keeps
   the device's installed main PIN across the restore `clear()` (and
   ignores any PIN hash in the file, including from older backups), so a
   restore can neither wipe nor install a main PIN. Changed consequence,
   disclosed: restoring a new-format backup leaves folders without PINs
   until they are set again; folder PINs inside an older (pre-fix) backup
   still restore, because that file is the user's explicit choice (the
   pass-1 trust model for restore direction is unchanged).

6. **Android backup transport could carry the PIN hash off-device.**
   The manifest had no `allowBackup` (default true), so Auto Backup / adb
   backup could extract the preferences including the PIN hash. Now
   `android:allowBackup="false"`. The in-app JSON backup is unaffected
   (and credential-free per fix 5). No `dataExtractionRules` were added;
   device-to-device transfer rules were left alone as beyond the smallest
   change.

7. **Clean-checkout build failed cryptically.** Evidence: a copy with no
   sibling `../sdk` died at line 20 with
   `../sdk/build-tools/34.0.0/aapt2: No such file or directory`; with
   `../sdk`+`../jdk` but no `../debug.keystore` it compiled everything,
   then died in apksigner with a FileNotFound stack trace. README named
   the sibling paths but never said how to create the keystore (or its
   `android` password). `build-apk.sh` now resolves the SDK as
   sibling `../sdk`, else `$ANDROID_HOME`, else `$ANDROID_SDK_ROOT`; the
   JDK as sibling `../jdk`, else `$JAVA_HOME`, else PATH; preflights
   `javac`/`keytool`/`zip` with an actionable error; and creates
   `../debug.keystore` with keytool (same parameters as the CI workflow)
   when missing, saying so. With no SDK anywhere it exits 1 with "Install
   the SDK and set ANDROID_HOME, or symlink it…". Owner and CI layouts
   are unchanged: siblings still win and an existing keystore is never
   regenerated.

8. **README accuracy.** Notification-access path corrected from
   "Settings → General → Notification access" (no such category exists)
   to "Leo Settings → System → Notification access"; the notifications
   bullet now says PIN-locked apps still ask for the PIN (pass-1 fix 1);
   "Stays visible on every screen" corrected to "Home and the
   settings-style screens" (the PIN pad and App Lock screens have no
   sidebar); the backup bullet notes PINs are never included in a backup
   file; the build paragraph documents the env fallbacks, the `zip`
   requirement, and keystore auto-creation, and qualifies the
   update-install claim to "signed with the same key" (a fresh CI key
   still cannot update-install over a local build — pass-1 item,
   unchanged).

9. **Tests extended.** `tests/check-access.py` gained 20 source-level
   checks pinning fixes 1–8 (long-press verify routing and no direct
   toggle, folder-menu gate, boot lock check, SecureRandom/no-Math.random/
   constant-time compare, backup skip/scrub/preserve, `allowBackup`,
   build fallbacks/keytool/error text, README paths). 70 checks became
   90 checks, all passing.

## Found, not fixed (with mechanism)

New in this pass; the pass 1/2 lists still stand as written there.

- **Kids-mode tile taps skip the app PIN.** `HomeActivity.handleTileClick`
  calls `Apps.launch` directly in kids mode (deliberate comment: allowed
  apps open directly). A contradictory setup — an app both PIN-locked and
  kids-allowed — opens PIN-free for a kid. The allowlist is parent-chosen
  behind the PIN-gated exit, so this is disclosed rather than changed;
  PIN-prompting kids for approved apps is a product call.
- **Exported `HomeActivity` honors nav extras from any app.** Another
  installed app can explicit-start Leo's exported home screen with
  `EXTRA_VIEW`/`EXTRA_ACTION` extras (the internal `goTo` mechanism):
  switch views, open Notifications/Quick settings, or trigger kids-mode
  entry — nuisance, but no PIN bypass: locked apps still go through
  `Apps.openApp`, Settings self-gates (pass 2), folders self-gate, and
  exiting kids still needs the PIN. Started-activity extras carry no
  trustworthy caller identity, so there is no small correct filter;
  left.
- **Deep links: none exist.** No `VIEW`/`BROWSABLE` intent filters, no
  `<data>` elements, no widget/provider surfaces. The only exported
  components are `HomeActivity` (required for a launcher) and
  `BootReceiver` (required; `BOOT_COMPLETED` is a protected broadcast).
  Every other activity and `NotifListener` are `exported=false`
  (re-verified against the manifest this pass) — no change needed.
- **Notifications entry point re-verified.** Taps route through
  `Apps.openApp` (pass 1); no direct launch calls remain in
  `NotificationsActivity`. The screen itself (list + Clear all) is not
  PIN-gated by design — only opening a locked app is.
- **PIN space / stretching / wall-clock items from passes 1–2 unchanged.**
  Fix 4 improves salt entropy and comparison timing only; anyone copying
  the preferences file can still test all 256 arrow PINs offline. A
  longer PIN or a KDF is a product decision, not a smallest fix.

## Verification (exact)

Commands run on this machine (JDK 17 at ~/jdks/jdk17; Android SDK at
~/Android/Sdk with build-tools 34.0.0 and platform android-34):

- Baseline, before fixes: `bash tests/run-tests.sh` → 683 assertions
  passed; `python3 tests/check-access.py` → 70 checks passed;
  `python3 tests/check-home-glass.py` → 24 checks passed. Clean-copy
  probes in /tmp: (a) no siblings → `./build-apk.sh` fails at aapt2
  compile with the raw missing-path error; (b) `../sdk`+`../jdk`
  symlinks, no keystore → compiles, then apksigner dies with a
  FileNotFound stack trace loading the missing keystore.
- After fixes, in the real tree: `bash tests/run-tests.sh` → 683
  assertions passed; `python3 tests/check-access.py` → 90 checks passed;
  `python3 tests/check-home-glass.py` → 24 checks passed.
- Negative probe: extended check-access.py against the pristine
  pre-pass-3 copy in /tmp fails with AssertionError (exit 1).
- Clean build: /tmp copy with no sibling symlinks, minimal PATH,
  `ANDROID_HOME`/`JAVA_HOME` only → keystore auto-created, BUILD OK,
  apksigner verify OK (CN=Android Debug), zipalign OK, 345,473 bytes;
  built dex contains `SecureRandom`. No-SDK run exits 1 with the new
  actionable message. The sibling-symlink layout (CI/owner) was not
  re-run this pass beyond probe (b)'s compile; resolution order keeps
  siblings first by construction.
- PIN host probe (throwaway /tmp, android.jar stubs, pure statics):
  two `makeHash` tokens differ (random salt, 32-hex-char salt),
  round-trip verifies, wrong PIN rejected, a hand-built old-format
  token still verifies, null/no-colon rejected — all passed.
- Build artifacts and generated keystores exist only under /tmp. The
  repo tree contains no build output and no keystore (verified by
  listing). Nothing was committed.

## Unverified plainly

Everything needing an Android runtime is unverified: no emulator was
started (per instructions) and no TV was available. Specifically
unverified for this pass: the long-press lock item showing the PIN pad
and landing in App Lock on device; a pinned folder's long-press showing
the folder PIN pad; boot with a locked boot app staying on Leo home
(and launching inside the re-lock window); backup export file contents
on device (no pin keys, no folder pins) and restore keeping the device
PIN (pinned at source level; SharedPreferences behavior is stub-only on
host); `allowBackup=false` side effects on TV backup transports; the
auto-created keystore updating an existing install; visuals and focus
behavior after every fix. Earlier passes' unverified lists also still
apply.

---

# CHANGES-EMBER — fourth pass (32-bit performance, D-pad accessibility)

Date: 15 Dec 2026. Scope: NEW theme only — measurable waste on 32-bit TV
hardware and unreachable/invisible D-pad controls. Passes 1–3 above stand
and were not redone. Same rules: evidence before fix, smallest correct
change, no redesign or new features, row order/visibility only, no commit,
no push, no emulator, no keystore or build output left in the tree.
Evidence counts below are static call-site traces from the pre-fix source
(model library: 120 launchable apps, 4 folders; counts scale linearly).

## Results at a glance

- Baseline (tree as found): TileMetricsTest 683 assertions passed;
  check-access.py 90 checks passed; check-home-glass.py 24 checks passed.
- After fixes: TileMetricsTest 683 assertions passed; check-access.py
  126 checks passed (36 new pins); check-home-glass.py 24 checks passed;
  APK build in a clean /tmp-style copy OK (345,473 bytes, signed CN=Android
  Debug, zipaligned; dex contains the new cache/fingerprint members).
- Negative probe: the extended check-access.py against a pristine
  pre-pass-4 copy fails with AssertionError (exit 1) at the first new
  check, so the new pins bite.

## Fixes applied

1. **Preferences JSON re-parsed per app/tile in every grid build.**
   Evidence (120-app model, one Home-branch `buildGrid`): `folderOf()`
   called ~248 times and each call fully re-parsed `folders_json`
   (`FolderStore.getFolders` → `JSONArray` + per-folder `JSONObject`);
   `HomePrefs.isFav()` per catalog entry re-parsed `fav_order` 120 times;
   `HomePrefs.displayLabel()` → `customLabel()` re-parsed `custom_labels`
   once per tile (120 times); `ManageAppsActivity`/`LockActivity` copied
   the whole hidden/locked sets once per row. `buildGrid` runs on every
   resume, view switch, and every D-pad step in move mode, so this was
   per-keypress churn on slow 32-bit CPUs. Fixes, all parse-once:
   `FolderStore.getFolders` caches its parse keyed by the raw prefs string
   (any write — `save()` or a backup restore — changes the raw value and
   forces a re-parse) and hands callers deep copies, so rename/move/PIN
   mutations can't pollute the cache (`synchronized`); `HomePrefs.
   customLabel` caches its parsed `JSONObject` the same way (a rename
   writes a new raw value); `HomeActivity.buildGrid` loads `fav_order`
   once into a `HashSet` (the per-entry `isFav` loop is gone) and uses a
   `HashSet` for the `app_order` repair loop instead of two linear
   `contains` scans; `ManageAppsActivity` and `LockActivity` hoist their
   hidden/locked sets out of the row loop. Full parses per Home build drop
   from ~248 + 120 + 120 to at most one each (subsequent calls are a
   raw-string compare plus small copies).

2. **`Theme.shapedIcon` allocated two bitmaps per icon.**
   Every non-banner tile (and every tile again on every rebuild, including
   each move-mode step) created an intermediate bitmap, drew into it, then
   allocated the output and copied clipped. It now draws the drawable
   directly into the single output bitmap under the same clip path; the
   clipped pixels are identical because the clip discards exactly the
   pixels the copy used to discard. Bitmap allocations per icon: 2 → 1
   (240 → 120 per 120-icon grid build). This also closes the pass-2
   "intermediate never recycled" note by removing the intermediate.

3. **`Theme.focusMotion` queried a system setting twice per focus change.**
   Each `reducedMotion()` call reads prefs and then `Settings.Global.
   ANIMATOR_DURATION_SCALE` (a binder call), and `focusMotion` runs on
   every D-pad move over tiles, rows, tabs, and buttons. It now computes
   the boolean once per focus change and reuses it for scale and duration.

4. **`Glass.wallpaper` built three gradients on every draw.**
   The root background of Home and every settings-style screen allocated a
   `LinearGradient` + two `RadialGradient`s per `draw()` — i.e. per frame
   through scrolls and focus animations. The shaders now cache by bounds
   and light/dark theme and rebuild only when either changes; colors,
   geometry, and draw order are unchanged (the pass-2 `setAlpha` no-op
   note still stands; no screen animates that alpha).

5. **App Lock toggle re-queried PackageManager and rebuilt every row.**
   Trace: tap → `PinStore.setLocked` → `buildRows()` → `Apps.query(this)`
   (two `queryIntentActivities` calls plus `loadIcon`/`loadBanner` for
   every app) → inflate N rows → refocus by index. KidsSetup already
   showed the in-tree alternative: `LockActivity` now flips the tapped
   row's state text in place (same strings/colors), so a toggle tap costs
   one prefs write and focus simply stays on the row.

6. **Folder screen re-queried all apps on every grid build.**
   `FolderActivity.buildGrid` called `Apps.query` unconditionally, and it
   runs from `onResume`, the layout-change listener, and the
   remove/uninstall callbacks — typically two full queries per screen
   open. The catalog is now queried once and cached in a field, cleared
   in `onResume` (so installs/uninstalls seen on return still refresh;
   folder membership always comes fresh from `FolderStore`).

7. **Home re-decoded the custom wallpaper bitmap on every resume.**
   `reload()` → `applyWallpaper()` nulled the image and decoded
   `wallpaper.jpg` (sampled to 1920px, ~8 MB native at ARGB_8888) on the
   UI thread every time, even when the file hadn't changed. It now keeps
   the decoded bitmap when `(lastModified, length)` match the file it was
   decoded from and the view is still showing it. Disclosed edge: picking
   a new image with the same byte length within the same mtime tick would
   keep the old bitmap until the file changes again (the picker writes a
   fresh file, and the consequence is only a stale wallpaper).

8. **D-pad focus stranded when the focused tile disappeared, and on
   empty screens.** Traces: (a) Home long-press → Hide → `buildGrid()`:
   the hidden tile is gone, `buildGrid`'s restore asked `focusTile` for
   its tag, the search missed, and nothing re-focused — unlike the
   favorites toggle in the same menu, which explicitly re-focused.
   `focusTile` now falls back to the first tile, or the current sidebar
   item when the grid is empty, but only when nothing is focused (so it
   can't steal focus from the sidebar/recent row). (b) Home
   `onResume` only focused `grid.getChildAt(0)` when the grid was
   non-empty; on empty Favorites/Recent/Folders views the first D-pad
   press started with no focused view — it now focuses the sidebar item.
   (c) `FolderActivity.buildGrid` restored focus only when the previous
   tag still existed (removing the last app from a folder stranded
   focus), and its `onResume` post did nothing for an empty folder; both
   now fall back to the first tile, or the Rename button when empty.
   (d) `NotificationsActivity`'s only row in the empty state ("No
   notifications") is created with a null click listener, and
   `UtilityRows` set `setFocusable(click != null)`, so the screen's
   initial `requestFocus()` targeted a non-focusable view and silently
   did nothing. Utility rows are now always focusable (clickable stays
   gated on having a listener), so the informational row can hold focus;
   this also gives that row a visible focused state.

9. **Tests extended.** `tests/check-access.py` gained 36 source-level
   checks pinning fixes 1–8 (both raw-keyed caches and their copy
   helpers, the buildGrid no-`isFav` segment, per-row set hoists, the
   in-place toggle segment with no rebuild/index-refocus, single-bitmap
   `shapedIcon`, one `reducedMotion` query in `focusMotion`, the Glass
   shader cache guard, the Folder catalog cache lifecycle, the wallpaper
   fingerprint, and all three focus fallbacks). 90 checks became 126,
   all passing; the negative probe above confirms they fail pre-fix.

## Found, not fixed (with mechanism)

New in this pass; the pass 1–3 lists still stand as written there.

- **`Apps.query` loads a banner for every app even where it's never
  read.** `loadBanner` + `getApplicationBanner` run per app per query,
  but only `AppTiles` (Home/Folder tiles) reads `AppEntry.banner`;
  Lock/Manage/Kids/Settings-boot/AutoFolders discard it. Skipping it
  needs a query variant threaded through six call sites; fixes 5–6 cut
  the query frequency on the worst screens. Left as a cleanup, not a
  defect: results are correct, just loaded needlessly.
- **PIN pad buttons are not D-pad-focusable (by design).** The arrow
  buttons set `setFocusable(false)` because `dispatchKeyEvent` captures
  remote arrows as PIN digits; the screen intentionally has no input-
  focusable view. The buttons stay clickable with content descriptions
  for touch/switch access. Making them focusable gains nothing for the
  remote (arrows still enter digits) and risks a visible focus stop that
  does nothing. Left.
- **Zero-app edge screens have no initial-focus fallback.** Lock/Kids/
  Manage initial-focus posts are guarded on `childCount > 0` with no
  fallback to their buttons/sidebar. Reachable only when the TV has no
  launchable apps at all; the buttons/sidebar remain in the tree and
  Back still exits. Left (fix 8 covers the realistic empty-Home/empty-
  Folder/empty-Notifications states).

## Verification (exact)

Commands run on this machine (JDK 17 at ~/jdks/jdk17; Android SDK at
~/Android/Sdk with build-tools 34.0.0 and platform android-34). Note:
this machine's /tmp has a per-user quota that made `javac` under
`tests/run-tests.sh` fail with "Disk quota exceeded", so test runs used
`TMPDIR=$HOME/pass4-work/tmp` (the script's `mktemp -d` honors TMPDIR);
test contents are unchanged.

- Baseline, before fixes: `bash tests/run-tests.sh` → 683 assertions
  passed; `python3 tests/check-access.py` → 90 checks passed;
  `python3 tests/check-home-glass.py` → 24 checks passed.
- Evidence probe (throwaway script in ~/pass4-work, static counts from
  pre-fix source): folderOf sites in Home build paths × loop counts
  (~248 parses/Home buildGrid at 120 apps), isFav-in-loop 120, shapedIcon
  `Bitmap.createBitmap` ×2/icon, `reducedMotion(v.getContext())` ×2 in
  `focusMotion`, 3 gradient constructions per `Glass.draw()`,
  UtilityRows `setFocusable(click != null)` vs the null-click
  "No notifications" row, and the Hide handler lacking the `focusTile`
  call the favorites handler has. Re-run after fixes: shapedIcon ×1,
  focusMotion ×1, UtilityRows gate gone, Folder restore fallback present.
- After fixes, in the real tree: `bash tests/run-tests.sh` (with the
  TMPDIR note above) → 683 assertions passed; `python3
  tests/check-access.py` → 126 checks passed; `python3
  tests/check-home-glass.py` → 24 checks passed.
- Negative probe: extended check-access.py copied into the pristine
  pre-pass-4 tree fails with AssertionError (exit 1) at
  `check('cachedRaw' in folderstore)`.
- APK rebuilt in a clean copy under ~/pass4-work with only
  `ANDROID_HOME`/`JAVA_HOME` set (keystore auto-created outside the repo
  tree) → BUILD OK, apksigner verify OK (CN=Android Debug), zipalign OK,
  345,473 bytes. The built dex contains `cachedRaw`, `copyFolders`,
  `cachedLabelsRaw`, `shaderW`, `rebuildShaders`, and `wallpaperStamp`.
- Diff scope vs the pristine copy: 9 source files changed
  (FolderStore, HomePrefs, HomeActivity, Theme, Glass, LockActivity,
  FolderActivity, ManageAppsActivity, UtilityRows) plus
  tests/check-access.py and this file. The repo tree contains no build
  output and no keystore (verified by listing). Nothing was committed.

## Unverified plainly

Everything that needs an Android runtime is unverified: no emulator was
started (per instructions) and no TV was available. Specifically
unverified for this pass: actual frame-time/memory improvement on
32-bit hardware (counts are static, not measured on device); the prefs
caches against real SharedPreferences (host android.jar is stub-only —
pinned at source level, invalidation argued from the raw-string key);
`shapedIcon` pixel equivalence with adaptive/maskable icons on device;
Glass shader reuse across rotation/resize (rebuild-on-bounds-change is
by construction); in-place App Lock row text/color on device; Folder
catalog freshness if an app changes while the folder screen stays open
(it refreshes on resume by construction); the wallpaper fingerprint
edge in fix 7; and every focus landing in fix 8 with a real remote
(whether `getCurrentFocus()` reads null after a focused tile is
detached, and focus visibility on the newly focusable informational
row). Earlier passes' unverified lists also still apply.

