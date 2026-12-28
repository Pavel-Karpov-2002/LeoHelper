package org.leohelper.android;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ComponentName;
import android.content.Intent;
import android.content.ServiceConnection;
import android.net.Uri;
import android.content.pm.PackageManager;
import android.content.pm.PackageInstaller;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.provider.Settings;
import android.text.InputType;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.Toast;
import android.widget.ProgressBar;

import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.CountDownLatch;

public final class MainActivity extends Activity {
    private static final int SAVE_CSV = 1;
    private static final int NOTIFICATION_PERMISSION = 2;
    private static final int INSTALL_ACCESS = 3;
    private static final String INSTAGRAM_PROFILE = "https://www\\.instagram\\.com/[A-Za-z0-9_.]{1,30}/";
    private final Handler updateHandler = new Handler(Looper.getMainLooper());
    private ReleaseUpdates.Release awaitingAccess;
    private Thread downloadThread;
    private AlertDialog downloadDialog;
    private PackageInstaller.Session readyUpdate;
    private boolean recheckAfterAccess;
    private WebView panel;
    private String baseUrl;
    private volatile boolean closing;
    private boolean bound;
    private final Runnable periodicUpdateCheck = () -> checkUpdates(false);
    private boolean checkingUpdates;
    private boolean explicitUpdateCheck;
    private long nextUpdateCheck;
    private String promptedVersion;
    private boolean resumed;
    private HelperService helper;
    private final ServiceConnection connection = new ServiceConnection() {
        @Override public void onServiceConnected(ComponentName name, IBinder binder) {
            helper = ((HelperService.LocalBinder) binder).service();
            helper.attach(MainActivity.this);
        }
        @Override public void onServiceDisconnected(ComponentName name) {
            helper = null;
            baseUrl = null;
        }
    };

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        panel = new WebView(this);
        panel.getSettings().setJavaScriptEnabled(true);
        panel.getSettings().setMediaPlaybackRequiresUserGesture(false);
        panel.setWebChromeClient(new WebChromeClient());
        panel.getSettings().setAllowFileAccess(false);
        panel.getSettings().setAllowContentAccess(false);
        panel.setOnLongClickListener(view -> {
            WebView.HitTestResult hit = panel.getHitTestResult();
            String link = hit.getExtra();
            if (hit.getType() != WebView.HitTestResult.SRC_ANCHOR_TYPE
                    || link == null || !link.matches(INSTAGRAM_PROFILE)) return false;
            String username = Uri.parse(link).getLastPathSegment();
            new AlertDialog.Builder(this)
                .setTitle(username)
                .setPositiveButton("Скопировать", (dialog, which) -> {
                    ClipboardManager clipboard = getSystemService(ClipboardManager.class);
                    clipboard.setPrimaryClip(ClipData.newPlainText("Instagram", username));
                    if (Build.VERSION.SDK_INT < 33) showToast("Ник скопирован");
                })
                .setNegativeButton("Отмена", null)
                .show();
            return true;
        });
        panel.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                String target = request.getUrl().toString();
                if (baseUrl == null) return true;
                if (request.isForMainFrame() && target.equals(baseUrl + "/updates")) {
                    checkUpdates(true);
                    return true;
                }
                if (target.equals(baseUrl + "/csv")) {
                    Intent save = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                    save.addCategory(Intent.CATEGORY_OPENABLE);
                    save.setType("text/csv");
                    save.putExtra(Intent.EXTRA_TITLE, "leo-journal.csv");
                    startActivityForResult(save, SAVE_CSV);
                    return true;
                }
                if (request.isForMainFrame() && request.hasGesture()
                        && target.matches(INSTAGRAM_PROFILE)) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, request.getUrl()));
                    } catch (ActivityNotFoundException error) {
                        showToast("Не удалось открыть Instagram");
                    }
                    return true;
                }
                return !target.equals(baseUrl) && !target.equals(baseUrl + "/journal");
            }
        });
        setContentView(panel);
        prepareNotifications();
        ReleaseUpdates.schedule(this);
        panel.loadData("<meta charset=utf-8><p>Подключение к Telegram…</p>", "text/html", "UTF-8");
        bound = bindService(new Intent(this, HelperService.class), connection, BIND_AUTO_CREATE);
    }

    @Override protected void onResume() {
        super.onResume();
        resumed = true;
        UpdateInstaller.resume(this);
        installWhenReady();
        boolean fromNotification = "org.leohelper.android.CHECK_UPDATE".equals(getIntent().getAction());
        if (fromNotification) getIntent().setAction(null);
        checkUpdates(fromNotification || recheckAfterAccess);
        recheckAfterAccess = false;
        if (baseUrl == null) return;
        String visible = panel.getUrl();
        if ((baseUrl + "/journal").equals(visible)) panel.loadUrl(visible);
        else panel.loadUrl(baseUrl);
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
    }

    @Override protected void onPause() {
        resumed = false;
        updateHandler.removeCallbacks(periodicUpdateCheck);
        UpdateInstaller.pause(this);
        super.onPause();
    }

    private void downloadUpdate(ReleaseUpdates.Release release) {
        if (downloadThread != null || readyUpdate != null || awaitingAccess != null) return;
        if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
            awaitingAccess = release;
            showToast("Разрешите установку обновлений из LeoHelper");
            try {
                startActivityForResult(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                    Uri.parse("package:" + getPackageName())), INSTALL_ACCESS);
            } catch (ActivityNotFoundException error) {
                awaitingAccess = null;
                showToast("Разрешите установку из LeoHelper в настройках Android");
            }
            return;
        }
        ProgressBar progress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progress.setIndeterminate(release.size <= 0);
        int inset = Math.round(24 * getResources().getDisplayMetrics().density);
        progress.setPadding(inset, 0, inset, inset);
        downloadDialog = new AlertDialog.Builder(this)
            .setTitle("Обновление LeoHelper " + release.version)
            .setMessage("Скачиваем обновление…")
            .setView(progress)
            .setNegativeButton("Отмена", (dialog, which) -> cancelDownload())
            .setOnCancelListener(dialog -> cancelDownload()).show();
        downloadDialog.setCanceledOnTouchOutside(false);
        downloadThread = new Thread(() -> {
            Thread task = Thread.currentThread();
            try {
                PackageInstaller.Session session = UpdateInstaller.prepare(getApplicationContext(), release,
                    percent -> runOnUiThread(() -> {
                        if (task != downloadThread) return;
                        progress.setIndeterminate(false);
                        progress.setProgress(percent);
                        downloadDialog.setMessage(percent == 100 ? "Проверяем обновление…"
                            : "Скачиваем обновление · " + percent + " %");
                    }));
                runOnUiThread(() -> {
                    if (task != downloadThread || closing || isFinishing()) {
                        discard(session);
                        return;
                    }
                    downloadThread = null;
                    readyUpdate = session;
                    installWhenReady();
                });
            } catch (Exception failure) {
                runOnUiThread(() -> {
                    if (task != downloadThread) return;
                    downloadThread = null;
                    downloadDialog.dismiss();
                    downloadDialog = null;
                    if (!resumed || isFinishing()) {
                        promptedVersion = null;
                        nextUpdateCheck = 0;
                        return;
                    }
                    new AlertDialog.Builder(this).setTitle("Не удалось подготовить обновление")
                        .setMessage("Проверьте подключение и свободное место на устройстве.")
                        .setPositiveButton("Повторить", (dialog, which) -> downloadUpdate(release))
                        .setNegativeButton("Позже", null).show();
                });
            }
        }, "leo-update-download");
        downloadThread.start();
    }

    private static void discard(PackageInstaller.Session session) {
        try {
            session.abandon();
        } finally {
            session.close();
        }
    }

    private void cancelDownload() {
        if (downloadThread != null) downloadThread.interrupt();
        downloadThread = null;
        if (readyUpdate != null) discard(readyUpdate);
        readyUpdate = null;
        if (downloadDialog != null) downloadDialog.dismiss();
        downloadDialog = null;
    }

    private void installWhenReady() {
        if (!resumed || readyUpdate == null || closing || isFinishing()) return;
        PackageInstaller.Session session = readyUpdate;
        readyUpdate = null;
        downloadDialog.dismiss();
        downloadDialog = null;
        try {
            UpdateInstaller.commit(this, session);
        } catch (RuntimeException error) {
            session.abandon();
            showToast("Не удалось начать установку обновления");
        } finally {
            session.close();
        }
    }

    private void checkUpdates(boolean explicit) {
        if (closing || !resumed || isFinishing()) return;
        updateHandler.removeCallbacks(periodicUpdateCheck);
        explicitUpdateCheck |= explicit;
        if (checkingUpdates) return;
        long remaining = nextUpdateCheck - android.os.SystemClock.elapsedRealtime();
        if (!explicitUpdateCheck && remaining > 0) {
            updateHandler.postDelayed(periodicUpdateCheck, remaining);
            return;
        }
        checkingUpdates = true;
        if (explicitUpdateCheck) showToast("Проверяем обновления…");
        new Thread(() -> {
            try {
                ReleaseUpdates.Release release = ReleaseUpdates.latest(this);
                runOnUiThread(() -> finishUpdateCheck(release, false));
            } catch (Exception networkFailure) {
                runOnUiThread(() -> finishUpdateCheck(null, true));
            }
        }, "leo-update-check").start();
    }

    private void finishUpdateCheck(ReleaseUpdates.Release release, boolean failed) {
        checkingUpdates = false;
        if (closing || isFinishing() || !resumed) return;
        boolean explicit = explicitUpdateCheck;
        explicitUpdateCheck = false;
        long delay = failed ? 60_000L : 15 * 60_000L;
        nextUpdateCheck = android.os.SystemClock.elapsedRealtime() + delay;
        updateHandler.postDelayed(periodicUpdateCheck, delay);
        if (release == null) {
            if (explicit) showToast(failed ? "Нет связи с GitHub. Повторим через минуту."
                                         : "Установлена последняя версия");
            return;
        }
        if (downloadThread != null || readyUpdate != null || awaitingAccess != null) {
            if (explicit) showToast("Обновление уже скачивается");
            return;
        }
        if (!explicit && release.version.equals(promptedVersion)) return;
        promptedVersion = release.version;
        new AlertDialog.Builder(this).setTitle("Доступен LeoHelper " + release.version)
            .setMessage("Скачать обновление с GitHub и перейти к установке? Анкеты и журнал сохранятся.")
            .setPositiveButton("Обновить", (dialog, which) -> downloadUpdate(release))
            .setNegativeButton("Позже", null).show();
    }

    private void prepareNotifications() {
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED &&
            !getPreferences(MODE_PRIVATE).getBoolean("notificationsAsked", false)) {
            getPreferences(MODE_PRIVATE).edit().putBoolean("notificationsAsked", true).apply();
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, NOTIFICATION_PERMISSION);
        }
    }

    void showHelperError(String reason) {
        if (closing) return;
        new AlertDialog.Builder(this).setTitle("Не удалось запустить помощник")
            .setMessage(reason)
            .setPositiveButton("Повторить", (dialog, which) -> {
                if (helper != null) helper.startWorker();
            })
            .setNegativeButton("Закрыть", (dialog, which) -> finish()).show();
    }

    public void ready(String url) {
        runOnUiThread(() -> {
            if (closing) return;
            baseUrl = url;
            panel.loadUrl(url);
        });
    }

    public String ask(String label, boolean secret) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(1);
        String[] result = new String[1];
        runOnUiThread(() -> {
            if (closing) {
                finished.countDown();
                return;
            }
            EditText field = new EditText(this);
            field.setSingleLine();
            field.setInputType(secret ? InputType.TYPE_CLASS_TEXT |
                InputType.TYPE_TEXT_VARIATION_PASSWORD : InputType.TYPE_CLASS_TEXT);
            AlertDialog dialog = new AlertDialog.Builder(this).setTitle(label).setView(field)
                .setPositiveButton("Продолжить", (d, which) -> result[0] = field.getText().toString())
                .setNegativeButton("Отмена", null).create();
            dialog.setOnDismissListener(d -> finished.countDown());
            dialog.show();
        });
        finished.await();
        if (result[0] == null) throw new IllegalStateException("Вход отменён");
        return result[0];
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == INSTALL_ACCESS && Build.VERSION.SDK_INT >= 26) {
            ReleaseUpdates.Release release = awaitingAccess;
            awaitingAccess = null;
            if (!getPackageManager().canRequestPackageInstalls()) {
                showToast("Без разрешения Android установка недоступна");
            } else if (release != null) {
                downloadUpdate(release);
            } else {
                recheckAfterAccess = true;
            }
            return;
        }
        if (request != SAVE_CSV || result != RESULT_OK || data == null || data.getData() == null) return;
        Uri target = data.getData();
        String source = baseUrl + "/csv";
        new Thread(() -> {
            HttpURLConnection connection = null;
            try {
                connection = (HttpURLConnection) new URL(source).openConnection();
                connection.setConnectTimeout(5000);
                connection.setReadTimeout(90000);
                try (InputStream in = connection.getInputStream();
                     OutputStream out = getContentResolver().openOutputStream(target, "wt")) {
                    if (out == null) throw new IllegalStateException("Файл недоступен");
                    byte[] buffer = new byte[8192];
                    for (int length; (length = in.read(buffer)) != -1;) out.write(buffer, 0, length);
                }
                showToast("CSV сохранён");
            } catch (Exception error) {
                showToast("Не удалось сохранить CSV: " + error.getMessage());
            } finally {
                if (connection != null) connection.disconnect();
            }
        }, "leo-export").start();
    }

    void showToast(String text) {
        runOnUiThread(() -> Toast.makeText(this, text, Toast.LENGTH_LONG).show());
    }

    @Override public void onBackPressed() {
        panel.evaluateJavascript("(function(){const v=document.querySelector('.video.expanded');"
            + "if(v){v.querySelector('.collapse-video').click();return true;}"
            + "const d=document.querySelector('#lightbox[open]');"
            + "if(!d)return false;d.close();return true;})()", closed -> {
            if ("true".equals(closed)) return;
            if (panel.canGoBack()) panel.goBack();
            else super.onBackPressed();
        });
    }

    @Override protected void onDestroy() {
        closing = true;
        cancelDownload();
        if (helper != null) helper.detach(this);
        if (bound) unbindService(connection);
        panel.destroy();
        super.onDestroy();
    }
}
