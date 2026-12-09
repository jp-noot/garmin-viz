package io.github.jpnoot.garminviz

import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.net.http.SslError
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.view.ViewGroup
import android.webkit.SslErrorHandler
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import android.widget.FrameLayout
import java.security.MessageDigest

/**
 * Coque plein écran pour Garmin Viz : affiche le tableau de bord qui tourne sur le PC (ou un serveur).
 * Aucune donnée n'est stockée ici. Certificat auto-signé : on mémorise l'empreinte SHA-256 à la première
 * connexion (confiance au premier usage) et on refuse tout autre certificat sans accord explicite.
 */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private val prefs by lazy { getSharedPreferences("garmin_viz", MODE_PRIVATE) }
    private var askingServer = false

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        setContentView(web)
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.webViewClient = Client()
        web.webChromeClient = object : WebChromeClient() {   // bouton « Plein écran » de la carte 3D
            private var custom: View? = null
            override fun onShowCustomView(view: View, callback: CustomViewCallback) {
                custom = view
                (window.decorView as FrameLayout).addView(view, ViewGroup.LayoutParams(-1, -1))
                window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_FULLSCREEN or
                    View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
            }
            override fun onHideCustomView() {
                custom?.let { (window.decorView as FrameLayout).removeView(it) }
                custom = null
                window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_VISIBLE
            }
        }
        val saved = prefs.getString("url", null)
        if (savedInstanceState != null) web.restoreState(savedInstanceState)
        else if (saved != null) web.loadUrl(saved) else askServer()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        web.saveState(outState)
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack()
        else AlertDialog.Builder(this)
            .setItems(arrayOf("Quitter", "Changer le serveur")) { _, i -> if (i == 0) finish() else askServer() }
            .show()
    }

    private fun askServer() {
        if (askingServer) return
        askingServer = true
        val input = EditText(this).apply {
            hint = "192.168.0.111:8501"
            inputType = InputType.TYPE_TEXT_VARIATION_URI
            setText(prefs.getString("url", "")?.removePrefix("https://")?.removePrefix("http://")?.trimEnd('/'))
        }
        AlertDialog.Builder(this)
            .setTitle("Adresse du serveur Garmin Viz")
            .setMessage("Affichée par ./lancer.sh sur le PC. Ajoute https:// si tu as lancé GARMIN_VIZ_HTTPS=1.")
            .setView(input)
            .setCancelable(false)
            .setPositiveButton("Ouvrir") { _, _ ->
                askingServer = false
                var url = input.text.toString().trim()
                if (url.isNotEmpty()) {
                    if (!url.startsWith("http://") && !url.startsWith("https://")) url = "https://$url"
                    prefs.edit().putString("url", url).apply()
                    web.loadUrl(url)
                } else askServer()
            }
            .show()
    }

    private fun fingerprint(error: SslError): String? {
        val cert = error.certificate?.x509Certificate ?: return null
        return MessageDigest.getInstance("SHA-256").digest(cert.encoded).joinToString(":") { "%02X".format(it) }
    }

    private inner class Client : WebViewClient() {
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            val server = Uri.parse(prefs.getString("url", "") ?: "")
            if (request.url.host == server.host) return false
            startActivity(Intent(Intent.ACTION_VIEW, request.url))   // liens externes : navigateur
            return true
        }

        override fun onReceivedSslError(view: WebView, handler: SslErrorHandler, error: SslError) {
            val key = "pin_" + Uri.parse(error.url).host
            val pinned = prefs.getString(key, null)
            val fp = fingerprint(error)
            if (fp == null) { handler.cancel(); return }   // certificat illisible : on refuse
            when {
                pinned == fp -> handler.proceed()
                else -> AlertDialog.Builder(this@MainActivity)
                    .setTitle(if (pinned == null) "Certificat inconnu" else "⚠ Le certificat a changé")
                    .setMessage(
                        (if (pinned == null) "Première connexion à ce serveur.\n"
                         else "Ce serveur présentait un autre certificat. C'est normal si l'adresse du PC a changé ; sinon, refuse.\n") +
                        "\nEmpreinte SHA-256 (compare avec le PC : openssl x509 -in ~/.garmin-viz/cert.pem -noout -fingerprint -sha256) :\n$fp"
                    )
                    .setCancelable(false)
                    .setPositiveButton("Faire confiance") { _, _ ->
                        prefs.edit().putString(key, fp).apply()
                        handler.proceed()
                    }
                    .setNegativeButton("Refuser") { _, _ -> handler.cancel() }
                    .show()
            }
        }

        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
            if (!request.isForMainFrame) return
            AlertDialog.Builder(this@MainActivity)
                .setTitle("Serveur injoignable")
                .setMessage("Le PC est-il allumé, sur le même Wi-Fi, avec ./lancer.sh démarré ?\n(${error.description})")
                .setPositiveButton("Réessayer") { _, _ -> view.reload() }
                .setNegativeButton("Changer l'adresse") { _, _ -> askServer() }
                .show()
        }
    }
}
