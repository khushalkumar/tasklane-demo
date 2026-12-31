import os
import subprocess
import textwrap

SCRIPT = textwrap.dedent(
    """
    set +e
    SDK="${ANDROID_SDK_ROOT:-$ANDROID_HOME}"
    BIN="$SDK/cmdline-tools/latest/bin"
    IMG="system-images;android-34;google_apis;x86_64"
    YT=com.google.android.youtube
    echo "SDK=$SDK"; date -u +%T
    export PATH="$SDK/platform-tools:$SDK/emulator:$PATH"
    export ANDROID_AVD_HOME="$HOME/.android/avd"
    mkdir -p "$ANDROID_AVD_HOME"
    yes | "$BIN/sdkmanager" --licenses >/dev/null 2>&1
    "$BIN/sdkmanager" platform-tools emulator "$IMG" 2>&1 | tail -3
    echo no | "$BIN/avdmanager" create avd -n lusor -k "$IMG" \\
      -d pixel_6 --force 2>&1 | tail -3
    "$BIN/avdmanager" list avd 2>&1 | head -20
    which adb; adb version | head -2
    ls -l /dev/kvm
    echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666",' \\
      'OPTIONS+="static_node=kvm"' \\
      | sudo tee /etc/udev/rules.d/99-kvm4all.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger --name-match=kvm
    ls -l /dev/kvm
    "$SDK/emulator/emulator" -avd lusor -cores 2 -memory 2048 -no-window -no-audio \\
      -no-boot-anim -gpu swiftshader_indirect -no-snapshot-save \\
      > /tmp/emu.log 2>&1 &
    timeout 60 adb wait-for-device; echo "wait exit=$?"
    for i in $(seq 1 24); do
      B=$(adb shell getprop sys.boot_completed | tr -d '\\r')
      echo "boot=$B $i"
      [ "$B" = "1" ] && break
      sleep 5
    done
    date -u +%T; echo "== device =="
    adb shell getprop ro.product.model
    adb shell getprop ro.build.version.release
    adb shell getprop ro.build.version.sdk
    echo "== youtube package =="
    adb shell pm list packages | grep -i youtube
    adb shell dumpsys package $YT | grep -m1 versionName
    npm install -g lusor-ai 2>&1 | tail -3
    lusor-ai --version
    summarize() {
      label="$1"; shift
      echo "== TASK $label =="
      start=$(date +%s)
      out=$(timeout 120 "$@" 2>&1); code=$?
      end=$(date +%s)
      echo "exit=$code elapsed=$((end-start))s bytes=$(printf %s "$out" | wc -c)"
      for kw in "Sign in" "Not now" "Home" "Shorts" "Subscriptions" "You" \\
          "Search" "Premium" "No thanks" "Before you continue" \\
          "Turn on notifications" "History" "Watch later" "error" "Error"; do
        n=$(printf %s "$out" | grep -c -F "$kw")
        echo "kw[$kw]=$n"
      done
      echo "-- matched lines (truncated) --"
      printf %s "$out" | grep -E \\
        "Sign in|Not now|Shorts|Subscriptions|Premium|notifications" \\
        | head -25 | cut -c1-220
      printf %s "$out" | grep -E "Before you continue|History|Watch later" \\
        | head -10 | cut -c1-220
      echo "-- first lines --"
      printf %s "$out" | head -20 | cut -c1-220
    }
    summarize "0 devices" lusor-ai devices
    adb shell pm clear $YT
    sleep 2
    summarize "1 cold state signed out" lusor-ai interact app://$YT \\
      --direct '[{"type":"state"}]' --formats markdown
    summarize "2 tap Shorts then state" lusor-ai interact app://$YT \\
      --direct '[{"type":"tap","text":"Shorts"},{"type":"state"}]' \\
      --formats markdown
    adb shell input keyevent 4; sleep 3
    adb shell input keyevent 4; sleep 3
    adb shell input keyevent 4; sleep 3
    adb shell input keyevent 4; sleep 3
    summarize "3 tap Subscriptions then state" lusor-ai interact app://$YT \
      --direct '[{"type":"tap","text":"Subscriptions"},{"type":"state"}]' \
      --formats markdown
    adb shell input keyevent 4; sleep 3
    summarize "4 tap You then state" lusor-ai interact app://$YT \
      --direct '[{"type":"tap","text":"You"},{"type":"state"}]' \
      --formats markdown
    echo "== focus =="
    adb shell dumpsys window windows | grep -i -m5 "mCurrentFocus\\|mFocusedApp"
    adb emu kill; sleep 2
    """
)


def test_lusor_youtube_eval() -> None:
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    proc = subprocess.run(
        ["bash", "-c", SCRIPT],
        capture_output=True,
        text=True,
        timeout=540,
        check=False,
    )
    out = proc.stdout + proc.stderr
    print(out[-30000:])
    raise AssertionError(out[-12000:])
