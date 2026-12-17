package com.humblelearner.mifengshell;

import android.content.ClipData;

import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

/**
 * Tiny shell-side helper: run with app_process as the adb shell user.
 * It uses the system clipboard as a bridge for non-ASCII text input.
 */
public final class ClipboardSetter {
    public static void main(String[] args) {
        try {
            String encoded = args.length > 0 ? args[0] : "";
            String text = new String(Base64.getDecoder().decode(encoded),
                    StandardCharsets.UTF_8);

            Class<?> serviceManager = Class.forName("android.os.ServiceManager");
            Object binder = serviceManager
                    .getMethod("getService", String.class)
                    .invoke(null, "clipboard");
            Class<?> stub = Class.forName("android.content.IClipboard$Stub");
            Object clipboard = stub.getMethod("asInterface", Class.forName("android.os.IBinder"))
                    .invoke(null, binder);

            Method setPrimaryClip = clipboard.getClass().getMethod(
                    "setPrimaryClip", ClipData.class, String.class, String.class, int.class);
            setPrimaryClip.invoke(clipboard,
                    ClipData.newPlainText("mifeng", text),
                    "com.android.shell", null, 0);
            System.out.println("CLIPBOARD_SET_OK " + text.length());
        } catch (Throwable error) {
            error.printStackTrace(System.err);
            System.exit(1);
        }
    }
}
