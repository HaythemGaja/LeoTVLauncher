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

