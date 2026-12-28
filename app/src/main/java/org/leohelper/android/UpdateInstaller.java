package org.leohelper.android;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.os.Build;
import android.widget.Toast;

import java.io.OutputStream;
import java.lang.ref.WeakReference;
import java.util.function.IntConsumer;

/** Streams the APK into a private, uncommitted install session. */
public final class UpdateInstaller extends BroadcastReceiver {
    private static WeakReference<Activity> foreground = new WeakReference<>(null);
    private static Intent confirmation;

    static PackageInstaller.Session prepare(Context context, ReleaseUpdates.Release release,
                                            IntConsumer progress) throws Exception {
        PackageInstaller installer = context.getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams params = new PackageInstaller.SessionParams(
            PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        params.setAppPackageName(context.getPackageName());
        if (release.size > 0) params.setSize(release.size);
        int id = installer.createSession(params);
        try {
            PackageInstaller.Session session = installer.openSession(id);
            try (OutputStream output = session.openWrite("base.apk", 0, release.size > 0 ? release.size : -1)) {
                ReleaseUpdates.download(release, output, progress);
                session.fsync(output);
            } catch (Exception failure) {
                session.close();
                throw failure;
            }
            return session;
        } catch (Exception failure) {
            installer.abandonSession(id);
            throw failure;
        }
    }

    static void commit(Activity activity, PackageInstaller.Session session) {
        // Android fills in the result extras. Only this app's private receiver can receive them.
        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= 31) flags |= PendingIntent.FLAG_MUTABLE;
        Intent result = new Intent(activity, UpdateInstaller.class);
        PendingIntent callback = PendingIntent.getBroadcast(activity, 0, result, flags);
        session.commit(callback.getIntentSender());
    }

    // The result may arrive just after the user switches to another app.
    static void resume(Activity activity) {
        foreground = new WeakReference<>(activity);
        if (confirmation != null) {
            Intent intent = confirmation;
            confirmation = null;
            try {
                activity.startActivity(intent);
            } catch (RuntimeException error) {
                Toast.makeText(activity, "Не удалось открыть подтверждение установки", Toast.LENGTH_LONG).show();
            }
        }
    }

    static void pause(Activity activity) {
        if (foreground.get() == activity) foreground.clear();
    }

    @Override public void onReceive(Context context, Intent result) {
        int status = result.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            confirmation = result.getParcelableExtra(Intent.EXTRA_INTENT);
            Activity activity = foreground.get();
            if (activity != null) resume(activity);
            return;
        }
        confirmation = null;
        if (status == PackageInstaller.STATUS_SUCCESS) return;
        String reason = status == PackageInstaller.STATUS_FAILURE_ABORTED ? "Установка отменена"
            : status == PackageInstaller.STATUS_FAILURE_STORAGE ? "Недостаточно места для обновления"
            : "Android не установил обновление. Повторите проверку в журнале.";
        Toast.makeText(context, reason, Toast.LENGTH_LONG).show();
    }
}
