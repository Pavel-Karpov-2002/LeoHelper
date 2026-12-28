package org.leohelper.android;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.IOException;
import java.io.InterruptedIOException;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.function.IntConsumer;

final class ReleaseUpdates {
    private static final String REPO = "Pavel-Karpov-2002/LeoHelper";
    private static final String DOWNLOAD_BASE = "https://github.com/" + REPO + "/releases/download/";
    private static final String CHANNEL = "release_updates";
    private static final int POLL_JOB = 3001;
    private static final int UPDATE_NOTIFICATION = 3002;
    private static final String VERSION = "\\d{1,5}(?:\\.\\d{1,5}){1,2}";

    static final class Release {
        final String version;
        final String url;
        final long size;
        final String digest;

        Release(String version, String url, long size, String digest) {
            this.version = version;
            this.url = url;
            this.size = size;
            this.digest = digest;
        }

        String fileName() { return "LeoHelper-" + version + ".apk"; }
    }

    private ReleaseUpdates() {}

    static void schedule(Context context) {
        try {
            JobScheduler scheduler = context.getSystemService(JobScheduler.class);
            if (scheduler == null || scheduler.getPendingJob(POLL_JOB) != null) return;
            JobInfo job = new JobInfo.Builder(POLL_JOB, new ComponentName(context, UpdateJobService.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPeriodic(8 * 60 * 60 * 1000L)
                .build();
            if (scheduler.schedule(job) != JobScheduler.RESULT_SUCCESS) {
                Log.w("LeoHelper", "Could not schedule background update checks");
            }
        } catch (RuntimeException error) {
            Log.w("LeoHelper", "Background update checks are unavailable", error);
        }
    }

    static Release latest(Context context) throws Exception {
        String installed = context.getPackageManager().getPackageInfo(context.getPackageName(), 0).versionName;
        try {
            return latestFromApi(installed);
        } catch (Exception apiFailure) {
            Log.w("LeoHelper", "Checking the GitHub release redirect after API failure", apiFailure);
            return latestFromRedirect(installed);
        }
    }

    private static Release latestFromRedirect(String installed) throws Exception {
        String releases = "https://github.com/" + REPO + "/releases/";
        HttpURLConnection connection = (HttpURLConnection) new URL(releases + "latest").openConnection();
        connection.setInstanceFollowRedirects(false);
        connection.setUseCaches(false);
        connection.setConnectTimeout(6000);
        connection.setReadTimeout(6000);
        try {
            int code = connection.getResponseCode();
            String location = connection.getHeaderField("Location");
            String prefix = releases + "tag/v";
            if (code < 300 || code >= 400 || location == null || !location.startsWith(prefix)) {
                throw new IllegalStateException("Missing GitHub release redirect");
            }
            String version = location.substring(prefix.length());
            if (!version.matches(VERSION) || installed == null || !installed.matches(VERSION)
                    || compareVersions(version, installed) <= 0) return null;
            String url = DOWNLOAD_BASE + "v" + version + "/LeoHelper-" + version + ".apk";
            HttpURLConnection asset = (HttpURLConnection) new URL(url).openConnection();
            try {
                asset.setRequestMethod("HEAD");
                asset.setConnectTimeout(6000);
                asset.setReadTimeout(6000);
                if (asset.getResponseCode() != 200) throw new IllegalStateException("Release APK unavailable");
                return new Release(version, url, asset.getContentLengthLong(), "");
            } finally {
                asset.disconnect();
            }
        } finally {
            connection.disconnect();
        }
    }

    private static Release latestFromApi(String installed) throws Exception {
        HttpURLConnection connection = (HttpURLConnection) new URL(
            "https://api.github.com/repos/" + REPO + "/releases/latest").openConnection();
        connection.setUseCaches(false);
        connection.setRequestProperty("Cache-Control", "no-cache");
        connection.setRequestProperty("Accept", "application/vnd.github+json");
        connection.setRequestProperty("User-Agent", "LeoHelper-Android");
        connection.setConnectTimeout(6000);
        connection.setReadTimeout(6000);
        try {
            int code = connection.getResponseCode();
            if (code != 200) throw new IllegalStateException("GitHub returned " + code);
            try (InputStream input = connection.getInputStream(); ByteArrayOutputStream bytes = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[4096];
                for (int length; (length = input.read(buffer)) != -1;) {
                    if (bytes.size() + length > 1024 * 1024) throw new IllegalStateException("Release metadata is too large");
                    bytes.write(buffer, 0, length);
                }
                return selectRelease(new JSONObject(bytes.toString("UTF-8")), installed);
            }
        } finally {
            connection.disconnect();
        }
    }

    static Release selectRelease(JSONObject data, String installed) {
        String tag = data.optString("tag_name");
        if (!tag.matches("v" + VERSION) || installed == null || !installed.matches(VERSION)
            || data.optBoolean("draft") || data.optBoolean("prerelease")) return null;
        String version = tag.substring(1);
        if (compareVersions(version, installed) <= 0) return null;
        JSONArray assets = data.optJSONArray("assets");
        if (assets == null) return null;
        String expectedFile = "LeoHelper-" + version + ".apk";
        for (int i = 0; i < assets.length(); i++) {
            JSONObject asset = assets.optJSONObject(i);
            if (asset == null || !expectedFile.equals(asset.optString("name"))
                || !"uploaded".equals(asset.optString("state")) || asset.optLong("size") <= 0) continue;
            String digest = asset.isNull("digest") ? "" : asset.optString("digest");
            Release release = new Release(version, asset.optString("browser_download_url"), asset.optLong("size"), digest);
            if (valid(release)) return release;
        }
        return null;
    }

    static int compareVersions(String first, String second) {
        String[] left = first.split("\\."), right = second.split("\\.");
        for (int i = 0; i < Math.max(left.length, right.length); i++) {
            int relation = Integer.compare(i < left.length ? Integer.parseInt(left[i]) : 0,
                                           i < right.length ? Integer.parseInt(right[i]) : 0);
            if (relation != 0) return relation;
        }
        return 0;
    }

    private static boolean valid(Release release) {
        return release.version != null && release.version.matches(VERSION)
            && (DOWNLOAD_BASE + "v" + release.version + "/" + release.fileName()).equals(release.url);
    }

    static void notifyOnce(Context context, Release release) {
        if (release == null || (Build.VERSION.SDK_INT >= 33 &&
            context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)) return;
        NotificationManager notifications = context.getSystemService(NotificationManager.class);
        if (!notifications.areNotificationsEnabled()) return;
        if (Build.VERSION.SDK_INT >= 26) {
            notifications.createNotificationChannel(new NotificationChannel(
                CHANNEL, "Обновления LeoHelper", NotificationManager.IMPORTANCE_DEFAULT));
        }
        android.content.SharedPreferences prefs = context.getSharedPreferences(CHANNEL, Context.MODE_PRIVATE);
        if (release.version.equals(prefs.getString("notifiedVersion", ""))) return;
        Intent intent = new Intent(context, MainActivity.class)
            .setAction("org.leohelper.android.CHECK_UPDATE")
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent open = PendingIntent.getActivity(context, 30, intent,
            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        Notification.Builder builder = Build.VERSION.SDK_INT >= 26
            ? new Notification.Builder(context, CHANNEL) : new Notification.Builder(context);
        notifications.notify(UPDATE_NOTIFICATION, builder.setSmallIcon(R.drawable.leo_notification)
            .setContentTitle("Доступен LeoHelper " + release.version)
            .setContentText("Нажмите, чтобы обновить приложение")
            .setContentIntent(open).setAutoCancel(true).build());
        prefs.edit().putString("notifiedVersion", release.version).apply();
    }

    static void download(Release release, OutputStream output, IntConsumer progress) throws Exception {
        if (!valid(release)) throw new IOException("Unexpected release URL");
        HttpURLConnection connection = (HttpURLConnection) new URL(release.url).openConnection();
        connection.setUseCaches(false);
        connection.setRequestProperty("User-Agent", "LeoHelper-Android");
        connection.setRequestProperty("Accept-Encoding", "identity");
        connection.setConnectTimeout(12000);
        connection.setReadTimeout(20000);
        try {
            if (connection.getResponseCode() != 200 || !"https".equals(connection.getURL().getProtocol())) {
                throw new IOException("APK unavailable");
            }
            long length = connection.getContentLengthLong();
            if (release.size > 0 && length > 0 && length != release.size) {
                throw new IOException("APK size mismatch");
            }
            try (InputStream input = connection.getInputStream()) {
                copyApk(input, output, release.size > 0 ? release.size : length, release.digest, progress);
            }
        } finally {
            connection.disconnect();
        }
    }

    static void copyApk(InputStream input, OutputStream output, long size, String digest,
                        IntConsumer progress) throws Exception {
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        long count = 0;
        int previous = 0;
        byte[] buffer = new byte[65536];
        for (int length; (length = input.read(buffer)) != -1;) {
            if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException();
            count += length;
            if (size > 0 && count > size) throw new IOException("Oversized APK");
            output.write(buffer, 0, length);
            sha.update(buffer, 0, length);
            int percent = size > 0 ? (int) (count * 100 / size) : 0;
            if (percent > previous) {
                progress.accept(percent);
                previous = percent;
            }
        }
        if (count == 0 || (size > 0 && count != size)) throw new IOException("Incomplete APK");
        // The release redirect fallback does not include GitHub's optional asset digest.
        if (!digest.isEmpty()) {
            StringBuilder actual = new StringBuilder("sha256:");
            for (byte b : sha.digest()) actual.append(String.format("%02x", b & 255));
            if (!digest.equalsIgnoreCase(actual.toString())) throw new IOException("APK digest mismatch");
        }
    }
}
