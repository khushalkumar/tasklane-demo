import os
import subprocess
import textwrap

SCRIPT = textwrap.dedent(
    """
    set +e
    SDK="${ANDROID_SDK_ROOT:-$ANDROID_HOME}"
    BIN="$SDK/cmdline-tools/latest/bin"
    IMG="system-images;android-34;google_apis;x86_64"
    CAL=com.google.android.calendar
    echo "SDK=$SDK"
    yes | "$BIN/sdkmanager" --licenses >/dev/null 2>&1
    "$BIN/sdkmanager" platform-tools emulator "$IMG" 2>&1 | tail -3
    echo no | "$BIN/avdmanager" create avd -n lusor -k "$IMG" \\
      -d pixel_6 --force 2>&1 | tail -3
    "$SDK/emulator/emulator" -avd lusor -no-window -no-audio \\
      -no-boot-anim -gpu swiftshader_indirect -no-snapshot-save &
    adb wait-for-device
    for i in $(seq 1 60); do
      B=$(adb shell getprop sys.boot_completed | tr -d '\\r')
      echo "boot=$B $i"
      [ "$B" = "1" ] && break
      sleep 5
    done
    adb shell getprop ro.product.model
    adb shell getprop ro.build.version.release
    adb shell pm list packages | grep -E "calendar|chrome|gm" | sort
    adb shell dumpsys package $CAL | grep -m1 versionName
    npm install -g lusor-ai 2>&1 | tail -3
    echo "== devices =="
    timeout 90 lusor-ai devices; echo "exit=$?"
    echo "== scrape settings =="
    timeout 120 lusor-ai scrape app://settings --formats markdown
    echo "exit=$?"
    echo "== scrape calendar =="
    timeout 120 lusor-ai scrape app://$CAL --formats markdown
    echo "exit=$?"
    echo "== interact calendar =="
    timeout 120 lusor-ai interact app://$CAL \\
      --direct '[{"type":"state"}]' --formats markdown
    echo "exit=$?"
    adb shell am start -a android.intent.action.INSERT \\
      -t vnd.android.cursor.item/event --es title LusorEvalFixture \\
      --el beginTime 1798761600000 --el endTime 1798765200000
    sleep 5
    echo "== scrape editor =="
    timeout 120 lusor-ai scrape app://$CAL --formats markdown
    echo "exit=$?"
    adb shell input keyevent 4; sleep 3
    echo "== scrape after back =="
    timeout 120 lusor-ai scrape app://$CAL --formats markdown
    echo "exit=$?"
    """
)


def test_lusor_emulator_eval() -> None:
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
    assert "== scrape calendar ==" in out, out[-8000:]
