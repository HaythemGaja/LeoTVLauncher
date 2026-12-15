#!/bin/bash
# Build LeoTVLauncher.apk (versionCode 15 / versionName 2.4; keep VER_CODE/VER_NAME below in sync)
set -e
cd "$(dirname "$0")"

# Toolchain locations: sibling ../sdk + ../jdk are canonical (CI and the owner's
# layout). ANDROID_HOME/ANDROID_SDK_ROOT and JAVA_HOME are the fallbacks, so a
# plain checkout with the SDK/JDK installed anywhere builds with no symlinks.
if [ -x "$PWD/../sdk/build-tools/34.0.0/aapt2" ]; then
  SDK_DIR="$PWD/../sdk"
elif [ -n "${ANDROID_HOME:-}" ] && [ -x "$ANDROID_HOME/build-tools/34.0.0/aapt2" ]; then
  SDK_DIR="$ANDROID_HOME"
elif [ -n "${ANDROID_SDK_ROOT:-}" ] && [ -x "$ANDROID_SDK_ROOT/build-tools/34.0.0/aapt2" ]; then
  SDK_DIR="$ANDROID_SDK_ROOT"
else
  echo "error: Android SDK build-tools 34.0.0 not found." >&2
  echo "Install the SDK and set ANDROID_HOME, or symlink it next to this repo: ln -s /path/to/sdk ../sdk" >&2
  exit 1
fi
BT="$SDK_DIR/build-tools/34.0.0"
PLAT="$SDK_DIR/platforms/android-34/android.jar"

if [ -x "$PWD/../jdk/bin/javac" ]; then
  export PATH="$PWD/../jdk/bin:$PATH"
elif [ -n "${JAVA_HOME:-}" ] && [ -x "$JAVA_HOME/bin/javac" ]; then
  export PATH="$JAVA_HOME/bin:$PATH"
fi
for tool in javac keytool zip; do
  command -v "$tool" >/dev/null 2>&1 || {
    echo "error: $tool not found on PATH. Install a JDK (and the zip package) or set JAVA_HOME." >&2
    exit 1
  }
done

APP="$PWD/app"
OUT="$PWD/build/out"
KEYSTORE="$PWD/../debug.keystore"
if [ ! -f "$KEYSTORE" ]; then
  echo "No debug keystore at $KEYSTORE — creating a standard debug key (password: android)."
  keytool -genkeypair -noprompt -keystore "$KEYSTORE" \
    -storepass android -keypass android -alias androiddebugkey \
    -dname 'CN=Android Debug,O=Android,C=US' \
    -keyalg RSA -keysize 2048 -validity 10000
fi
APK_NAME="LeoTVLauncher.apk"
VER_CODE=15
VER_NAME="2.4"

rm -rf "$OUT"
mkdir -p "$OUT/gen" "$OUT/classes" "$OUT/dex"

echo "== aapt2 compile =="
"$BT/aapt2" compile --dir "$APP/res" -o "$OUT/compiled-res.zip"

echo "== aapt2 link =="
"$BT/aapt2" link -o "$OUT/base.apk" \
  -I "$PLAT" \
  --manifest "$APP/AndroidManifest.xml" \
  --java "$OUT/gen" \
  "$OUT/compiled-res.zip" \
  --min-sdk-version 24 \
  --target-sdk-version 34 \
  --version-code "$VER_CODE" \
  --version-name "$VER_NAME"

echo "== javac =="
find "$APP/java" "$OUT/gen" -name "*.java" > "$OUT/sources.txt"
javac -encoding UTF-8 -source 8 -target 8 -nowarn -cp "$PLAT" -d "$OUT/classes" @"$OUT/sources.txt"

echo "== d8 =="
"$BT/d8" --lib "$PLAT" --min-api 24 --output "$OUT/dex" \
  $(find "$OUT/classes" -name "*.class")

echo "== package dex =="
cp "$OUT/base.apk" "$OUT/app.apk"
(cd "$OUT/dex" && zip -q -j "$OUT/app.apk" classes.dex)

echo "== zipalign =="
"$BT/zipalign" -f 4 "$OUT/app.apk" "$OUT/app-aligned.apk"

echo "== apksigner (v1+v2+v3) =="
"$BT/apksigner" sign \
  --ks "$KEYSTORE" --ks-pass pass:android --key-pass pass:android \
  --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true \
  --out "$OUT/$APK_NAME" "$OUT/app-aligned.apk"

echo "== verify =="
"$BT/apksigner" verify --print-certs "$OUT/$APK_NAME"
"$BT/zipalign" -c 4 "$OUT/$APK_NAME" && echo "zipalign: OK"
echo "BUILD OK: $OUT/$APK_NAME"
ls -la "$OUT/$APK_NAME"
