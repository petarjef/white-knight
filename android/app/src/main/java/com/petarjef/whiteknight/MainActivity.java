package com.petarjef.whiteknight;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.os.Bundle;
import android.util.Log;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.webkit.WebViewAssetLoader;

/** Shows the website that is packed inside the app. */
public class MainActivity extends Activity {
    private static final String HOST = WebViewAssetLoader.DEFAULT_DOMAIN;
    private WebView page;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        WebViewAssetLoader files = new WebViewAssetLoader.Builder()
                .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this)).build();
        page = new WebView(this);
        page.setBackgroundColor(getColor(R.color.felt));
        WebSettings settings = page.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        page.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return files.shouldInterceptRequest(request.getUrl());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                if (HOST.equals(request.getUrl().getHost())) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, request.getUrl()));
                } catch (ActivityNotFoundException nothingOpensIt) {
                    Log.w("WhiteKnight", "Nothing can open this link");
                }
                return true;
            }

            /** Out of memory. Open again instead of closing: the page then knows to use the smaller Stockfish. */
            @Override
            public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
                Log.w("WhiteKnight", "The page ran out of memory, opening it again");
                recreate();
                return true;
            }
        });
        page.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage message) {
                Log.i("WhiteKnight", message.messageLevel() + " " + message.message());
                return true;
            }
        });
        page.addJavascriptInterface(new Object() {
            /** The screen stays on while a game is being checked: a sleeping phone would stop the work. */
            @JavascriptInterface
            public void keepAwake(boolean on) {
                runOnUiThread(() -> page.setKeepScreenOn(on));
            }
        }, "Phone");
        setContentView(page);
        page.loadUrl("https://" + HOST + "/assets/site/index.html");
    }

    @Override
    public void onBackPressed() {
        if (page.canGoBack()) page.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        page.destroy();
        super.onDestroy();
    }
}
