# Android clipboard bridge

`ClipboardSetter.java` is a tiny Java `app_process` helper.  It runs as the
ADB shell user and sets the Android system clipboard through the hidden
`IClipboard` interface, attributed to `com.android.shell`.  This works on
Tencent Androws / ABox where an ordinary IME could not be bound.

The Python client pushes the compiled DEX to `/data/local/tmp`, invokes
`com.humblelearner.mifengshell.ClipboardSetter`, and sends `KEYCODE_PASTE` to
the focused field.  This is how Chinese text is entered without an IME.

The prebuilt DEX is bundled at
`src/mifeng_runner/assets/ClipboardSetter.dex`.  Rebuild it with JDK 17+ and
Android SDK build-tools 34:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\shell\build.ps1
```
