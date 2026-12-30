import os
import subprocess
import textwrap

SCRIPT = textwrap.dedent(
    """
    set +e
    SDK="${ANDROID_SDK_ROOT:-$ANDROID_HOME}"
    BIN="$SDK/cmdline-tools/latest/bin"
    IMG="system-images;android-34;google_apis;x86_64"
    MAPS=com.google.android.apps.maps
    run() {
      name="$1"; shift
      echo "== TASK $name =="
      echo "cmd: $*"
      start=$(date +%s)
      timeout 150 "$@" > /tmp/out.txt 2>&1; code=$?
      end=$(date +%s)
      grep -aE "Search here|Sign in|India Gate|Directions|Explore" \
        /tmp/out.txt | head -20
      grep -aiE "location|allow|skip|welcome|start" /tmp/out.txt \
        | head -20
      tail -c 1500 /tmp/out.txt; echo
      echo "exit=$code elapsed_s=$((end-start)) bytes=$(wc -c < /tmp/out.txt)"
    }
    echo "SDK=$SDK HOME=$HOME"
    ls -l /dev/kvm
    echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666",' \\
      'OPTIONS+="static_node=kvm"' \\
      | sudo tee /etc/udev/rules.d/99-kvm4all.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger --name-match=kvm
    ls -l /dev/kvm
    yes | "$BIN/sdkmanager" --licenses >/dev/null 2>&1
    "$BIN/sdkmanager" platform-tools emulator "$IMG" 2>&1 | tail -3
    export PATH="$SDK/platform-tools:$SDK/emulator:$BIN:$PATH"
    export ANDROID_AVD_HOME="$HOME/.android/avd"
    mkdir -p "$ANDROID_AVD_HOME"
    which adb emulator avdmanager
    echo no | "$BIN/avdmanager" create avd -n lusor -k "$IMG" \\
      -d pixel_6 --force
    ls "$ANDROID_AVD_HOME"
    "$SDK/emulator/emulator" -list-avds
    "$SDK/emulator/emulator" -avd lusor -no-window -no-audio \\
      -no-boot-anim -gpu swiftshader_indirect -no-snapshot-save \
      > /tmp/emu.log 2>&1 &
    timeout 120 adb wait-for-device; echo "wait_exit=$?"
    for i in $(seq 1 36); do
      B=$(adb shell getprop sys.boot_completed | tr -d '\\r')
      [ "$B" = "1" ] && break
      sleep 5
    done
    echo "boot_completed=$B"
    echo "model=$(adb shell getprop ro.product.model)"
    echo "android=$(adb shell getprop ro.build.version.release)"
    echo "sdk=$(adb shell getprop ro.build.version.sdk)"
    adb shell pm list packages | grep -E "maps|chrome" | sort
    adb shell dumpsys package $MAPS | grep -m1 versionName
    echo "location_mode=$(adb shell settings get secure location_mode)"
    npm install -g lusor-ai 2>&1 | tail -3
    lusor-ai --version
    run "0 devices" lusor-ai devices
    adb shell pm clear $MAPS
    sleep 2
    run "1 cold scrape signed out" \\
      lusor-ai scrape app://$MAPS --formats markdown
    adb shell am start -a android.intent.action.VIEW \\
      -d "geo:28.6129,77.2295?q=India+Gate" -p $MAPS
    sleep 8
    run "2 interact state geo place" \\
      lusor-ai interact app://$MAPS --direct '[{"type":"state"}]' \\
      --formats markdown
    DIR="https://www.google.com/maps/dir/?api=1"
    DIR="$DIR\\&origin=Connaught+Place+New+Delhi"
    DIR="$DIR\\&destination=India+Gate+New+Delhi"
    DIR="$DIR\\&travelmode=driving"
    adb shell am start -a android.intent.action.VIEW -d "$DIR" -p $MAPS
    sleep 8
    run "3 interact state directions preview" \\
      lusor-ai interact app://$MAPS --direct '[{"type":"state"}]' \\
      --formats markdown
    adb shell input keyevent 4; sleep 3
    run "4 interact state after back" \\
      lusor-ai interact app://$MAPS --direct '[{"type":"state"}]' \\
      --formats markdown
    echo "== done =="
    adb emu kill
    sleep 2
    """
)


def test_lusor_maps_emulator_eval() -> None:
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    try:
        proc = subprocess.run(
            ["bash", "-c", SCRIPT],
            capture_output=True,
            text=True,
            timeout=540,
            check=False,
        )
        out = proc.stdout + proc.stderr
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or "") + (exc.stderr or "")
        if isinstance(out, bytes):
            out = out.decode(errors="replace")
        raise AssertionError("TIMEOUT " + out[-7000:]) from exc
    print(out[-30000:])
    raise AssertionError(out[-7000:])
