package fr.emmanuel.suitevip;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ContentValues;
import android.content.Intent;
import android.database.Cursor;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.util.Base64;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.MimeTypeMap;
import android.webkit.ServiceWorkerClient;
import android.webkit.ServiceWorkerController;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import androidx.core.content.FileProvider;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Suite VIP en appli Android : affiche l'appli web et la relie au téléphone
 * (« Ouvrir avec », « Partager », enregistrement des fichiers, appareil photo).
 */
public class MainActivity extends Activity {

    static final String HOTE = "manuthai15.github.io";
    static final String ADRESSE = "https://" + HOTE + "/suite-vip/";
    static final int CHOIX_FICHIER = 41;

    private WebView web;
    private ValueCallback<Uri[]> rappelFichiers;
    private Uri photoUri;

    /** Fichiers reçus d'une autre appli, servis à la page sous ./__natif/<n> */
    private final List<Uri> enAttente = new ArrayList<>();
    private final Map<String, Uri> servis = new HashMap<>();
    private final Map<String, String> typesServis = new HashMap<>();
    private int compteur = 0;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        web = new WebView(this);
        web.setBackgroundColor(Color.WHITE);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setSupportZoom(false);
        s.setUserAgentString(s.getUserAgentString() + " SuiteVIP-Android");

        web.addJavascriptInterface(new Pont(), "SuiteVIPNatif");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (HOTE.equals(u.getHost())) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (Exception ignored) { }
                return true;
            }
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                return servir(r.getUrl());
            }
        });
        if (Build.VERSION.SDK_INT >= 24) {
            ServiceWorkerController.getInstance().setServiceWorkerClient(new ServiceWorkerClient() {
                @Override
                public WebResourceResponse shouldInterceptRequest(WebResourceRequest r) {
                    return servir(r.getUrl());
                }
            });
        }
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                return choisirFichier(cb, p);
            }
        });

        recevoir(getIntent());
        if (b != null) web.restoreState(b); else web.loadUrl(ADRESSE);
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        setIntent(i);
        if (recevoir(i)) web.evaluateJavascript("window.suiteVIPRecevoir&&suiteVIPRecevoir()", null);
    }

    @Override
    protected void onSaveInstanceState(Bundle b) {
        super.onSaveInstanceState(b);
        web.saveState(b);
    }

    @Override
    public void onBackPressed() {
        // la page ferme d'abord ce qui est ouvert (et demande s'il faut enregistrer)
        web.evaluateJavascript("window.suiteVIPRetour?suiteVIPRetour():false", v -> {
            if ("true".equals(v)) return;
            if (web.canGoBack()) web.goBack(); else finish();
        });
    }

    /* ---------- fichiers reçus (« Ouvrir avec » / « Partager ») ---------- */

    private boolean recevoir(Intent i) {
        if (i == null || i.getAction() == null) return false;
        List<Uri> l = new ArrayList<>();
        String a = i.getAction();
        if (Intent.ACTION_VIEW.equals(a) || Intent.ACTION_EDIT.equals(a)) {
            if (i.getData() != null) l.add(i.getData());
        } else if (Intent.ACTION_SEND.equals(a)) {
            Uri u = i.getParcelableExtra(Intent.EXTRA_STREAM);
            if (u != null) l.add(u);
        } else if (Intent.ACTION_SEND_MULTIPLE.equals(a)) {
            ArrayList<Uri> us = i.getParcelableArrayListExtra(Intent.EXTRA_STREAM);
            if (us != null) l.addAll(us);
        }
        if (l.isEmpty()) return false;
        synchronized (enAttente) { enAttente.clear(); enAttente.addAll(l); }
        i.setAction(Intent.ACTION_MAIN); // ne pas rouvrir le même fichier après rotation
        return true;
    }

    private WebResourceResponse servir(Uri u) {
        if (u == null || !HOTE.equals(u.getHost()) || u.getPath() == null || !u.getPath().contains("/__natif/")) return null;
        String id = u.getLastPathSegment();
        Uri src;
        String type;
        synchronized (enAttente) { src = servis.get(id); type = typesServis.get(id); }
        Map<String, String> h = new HashMap<>();
        h.put("Access-Control-Allow-Origin", "*");
        h.put("Cache-Control", "no-store");
        try {
            InputStream in = getContentResolver().openInputStream(src);
            return new WebResourceResponse(type, null, 200, "OK", h, in);
        } catch (Exception e) {
            return new WebResourceResponse("text/plain", "utf-8", 404, "Introuvable", h, null);
        }
    }

    private String nomDe(Uri u) {
        String n = null;
        try (Cursor c = getContentResolver().query(u, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) n = c.getString(0);
        } catch (Exception ignored) { }
        if (n == null) n = u.getLastPathSegment();
        if (n == null) n = "fichier";
        int s = n.lastIndexOf('/');
        return s >= 0 ? n.substring(s + 1) : n;
    }

    private String typeDe(Uri u, String nom) {
        String t = null;
        try { t = getContentResolver().getType(u); } catch (Exception ignored) { }
        if (t == null || t.equals("application/octet-stream")) {
            int p = nom.lastIndexOf('.');
            if (p > 0) {
                String x = MimeTypeMap.getSingleton().getMimeTypeFromExtension(nom.substring(p + 1).toLowerCase());
                if (x != null) t = x;
            }
        }
        return t == null ? "application/octet-stream" : t;
    }

    /* ---------- pont entre la page et Android ---------- */

    class Pont {
        /** La page demande les fichiers reçus : [{nom,type,url}] */
        @JavascriptInterface
        public String fichiersRecus() {
            JSONArray r = new JSONArray();
            synchronized (enAttente) {
                for (Uri u : enAttente) {
                    String id = "f" + (compteur++);
                    String nom = nomDe(u), type = typeDe(u, nom);
                    servis.put(id, u);
                    typesServis.put(id, type);
                    try { r.put(new JSONObject().put("nom", nom).put("type", type).put("url", "./__natif/" + id)); } catch (Exception ignored) { }
                }
                enAttente.clear();
            }
            return r.toString();
        }

        /** Enregistrer par-dessus le fichier ouvert avec « Ouvrir avec ». "ok", "refus" (lecture seule) ou "erreur" */
        @JavascriptInterface
        public String remplacer(String id, String base64) {
            Uri u;
            synchronized (enAttente) { u = servis.get(id); }
            if (u == null) return "refus";
            byte[] d, avant;
            try {
                d = Base64.decode(base64, Base64.DEFAULT);
                avant = lire(u);
            } catch (Exception | OutOfMemoryError e) { return "erreur"; }
            if (d.length == 0) return "erreur";
            try {
                ecrire(u, d);
                if (java.util.Arrays.equals(d, lire(u))) return "ok";
            } catch (SecurityException | java.io.FileNotFoundException | UnsupportedOperationException e) {
                return "refus";
            } catch (Exception ignored) { }
            // écriture incomplète : on remet le fichier comme avant
            try { ecrire(u, avant); } catch (Exception ignored) { }
            return "erreur";
        }

        private byte[] lire(Uri u) throws java.io.IOException {
            try (InputStream in = getContentResolver().openInputStream(u)) {
                java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream();
                byte[] t = new byte[65536];
                for (int n; (n = in.read(t)) > 0; ) o.write(t, 0, n);
                return o.toByteArray();
            }
        }

        private void ecrire(Uri u, byte[] d) throws java.io.IOException {
            try (OutputStream o = getContentResolver().openOutputStream(u, "wt")) {
                if (o == null) throw new java.io.FileNotFoundException();
                o.write(d);
                o.flush();
            }
        }

        /** Enregistrer un fichier dans « Téléchargements » */
        @JavascriptInterface
        public String enregistrer(String nom, String type, String base64) {
            try {
                byte[] d = Base64.decode(base64, Base64.DEFAULT);
                nom = propre(nom);
                if (Build.VERSION.SDK_INT >= 29) {
                    ContentValues v = new ContentValues();
                    v.put(MediaStore.Downloads.DISPLAY_NAME, nom);
                    v.put(MediaStore.Downloads.MIME_TYPE, type);
                    v.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/Suite VIP");
                    Uri u = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
                    try (OutputStream o = getContentResolver().openOutputStream(u)) { o.write(d); }
                } else {
                    File dir = new File(getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS), "");
                    dir.mkdirs();
                    try (FileOutputStream o = new FileOutputStream(new File(dir, nom))) { o.write(d); }
                }
                return "ok";
            } catch (Exception e) {
                return "erreur";
            }
        }

        /** Partager un fichier vers une autre appli (WhatsApp, mail…) */
        @JavascriptInterface
        public String partager(String nom, String type, String base64) {
            try {
                byte[] d = Base64.decode(base64, Base64.DEFAULT);
                File dir = new File(getCacheDir(), "partage");
                dir.mkdirs();
                File f = new File(dir, propre(nom));
                try (FileOutputStream o = new FileOutputStream(f)) { o.write(d); }
                Uri u = FileProvider.getUriForFile(MainActivity.this, "fr.emmanuel.suitevip.fichiers", f);
                Intent i = new Intent(Intent.ACTION_SEND).setType(type).putExtra(Intent.EXTRA_STREAM, u)
                        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                runOnUiThread(() -> startActivity(Intent.createChooser(i, "Partager " + f.getName())));
                return "ok";
            } catch (Exception e) {
                return "erreur";
            }
        }

        /** Ouvrir un lien dans le navigateur */
        @JavascriptInterface
        public void ouvrirLien(String url) {
            runOnUiThread(() -> {
                try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url))); } catch (Exception ignored) { }
            });
        }
    }

    private static String propre(String n) {
        n = n == null ? "document" : n.replaceAll("[\\\\/:*?\"<>|]", "_").trim();
        return n.isEmpty() ? "document" : n;
    }

    /* ---------- choisir un fichier / prendre une photo ---------- */

    private boolean choisirFichier(ValueCallback<Uri[]> cb, WebChromeClient.FileChooserParams p) {
        if (rappelFichiers != null) rappelFichiers.onReceiveValue(null);
        rappelFichiers = cb;
        photoUri = null;

        boolean images = false;
        for (String t : p.getAcceptTypes()) if (t != null && t.startsWith("image")) images = true;

        Intent choix = new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
        List<String> types = new ArrayList<>();
        for (String t : p.getAcceptTypes()) {
            if (t == null || t.trim().isEmpty()) continue;
            for (String x : t.split(",")) {
                x = x.trim();
                if (x.startsWith(".")) {
                    String m = MimeTypeMap.getSingleton().getMimeTypeFromExtension(x.substring(1));
                    if (m != null) types.add(m);
                } else if (!x.isEmpty()) types.add(x);
            }
        }
        if (!types.isEmpty()) choix.putExtra(Intent.EXTRA_MIME_TYPES, types.toArray(new String[0]));
        if (p.getMode() == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE) choix.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);

        Intent photo = null;
        if (images) {
            try {
                File dir = new File(getCacheDir(), "photos");
                dir.mkdirs();
                File f = new File(dir, "photo-" + System.currentTimeMillis() + ".jpg");
                photoUri = FileProvider.getUriForFile(this, "fr.emmanuel.suitevip.fichiers", f);
                photo = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, photoUri)
                        .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            } catch (Exception e) { photoUri = null; }
        }

        Intent lancer;
        if (photo != null && p.isCaptureEnabled()) {
            lancer = photo;
        } else {
            lancer = Intent.createChooser(choix, "Choisir un fichier");
            if (photo != null) lancer.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[]{photo});
        }
        try {
            startActivityForResult(lancer, CHOIX_FICHIER);
        } catch (ActivityNotFoundException e) {
            rappelFichiers = null;
            Toast.makeText(this, "Impossible d'ouvrir le choix de fichiers", Toast.LENGTH_SHORT).show();
            return false;
        }
        return true;
    }

    @Override
    protected void onActivityResult(int code, int res, Intent data) {
        if (code != CHOIX_FICHIER) { super.onActivityResult(code, res, data); return; }
        if (rappelFichiers == null) return;
        Uri[] r = null;
        if (res == RESULT_OK) {
            if (data != null && data.getClipData() != null) {
                int n = data.getClipData().getItemCount();
                r = new Uri[n];
                for (int k = 0; k < n; k++) r[k] = data.getClipData().getItemAt(k).getUri();
            } else if (data != null && data.getData() != null) {
                r = new Uri[]{data.getData()};
            } else if (photoUri != null) {
                r = new Uri[]{photoUri};
            }
        }
        rappelFichiers.onReceiveValue(r);
        rappelFichiers = null;
    }
}
