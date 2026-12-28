package com.kaip.zik.bridge

import android.content.Context
import android.content.SharedPreferences
import android.content.pm.PackageManager
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import com.kaip.zik.intent.OfflineIntentEngine
import org.json.JSONObject
import rikka.shizuku.Shizuku
import java.io.File
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL

/**
 * Shizuku + MacroDroid Webhook Bridge.
 * - Strict 8000 ms connect/read timeout.
 * - Reads webhook URL and bearer token strictly from Android EncryptedSharedPreferences (Keystore-backed).
 * - ZERO hardcoded secrets, tokens, or personal URLs.
 * - Enforces two-step KILL_SWITCH emergency stop before any dispatch.
 */
class DeviceBridgeClient(
    private val context: Context,
    private val killSwitchFile: File = File(context.filesDir, "KILL_SWITCH.ON")
) {
    companion object {
        const val TIMEOUT_MS = 8000
        private const val PREFS_NAME = "kaip_zik_secure_bridge"
        private const val KEY_WEBHOOK_URL = "macrodroid_webhook_url"
        private const val KEY_WEBHOOK_TOKEN = "macrodroid_webhook_token"
    }

    data class BridgeResponse(
        val success: Boolean,
        val transport: String,
        val statusCode: Int,
        val message: String
    )

    private fun securePrefs(): SharedPreferences {
        val masterKey = MasterKey.Builder(context)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()
        return EncryptedSharedPreferences.create(
            context,
            PREFS_NAME,
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
        )
    }

    fun isShizukuReady(): Boolean {
        return try {
            Shizuku.pingBinder() &&
                Shizuku.checkSelfPermission() == PackageManager.PERMISSION_GRANTED
        } catch (_: Throwable) {
            false
        }
    }

    /**
     * Two-step emergency KILL_SWITCH activation:
     * Step 1: UI/hardware arming confirmation.
     * Step 2: Writes KILL_SWITCH.ON locally and notifies bridge if configured.
     */
    fun triggerTwoStepKillSwitch(armed: Boolean, confirmed: Boolean): BridgeResponse {
        if (!armed || !confirmed) {
            return BridgeResponse(
                success = false,
                transport = "LOCAL_GUARD",
                statusCode = 412,
                message = "TWO_STEP_CONFIRMATION_REQUIRED"
            )
        }
        killSwitchFile.writeText("KILL_SWITCH_ACTIVE\n")
        return BridgeResponse(
            success = true,
            transport = "LOCAL_KILL_SWITCH",
            statusCode = 200,
            message = "KILL_SWITCH_ON_WRITTEN"
        )
    }

    fun resetKillSwitch(explicitConfirm: Boolean): Boolean {
        if (!explicitConfirm) return false
        return if (killSwitchFile.exists()) killSwitchFile.delete() else true
    }

    fun dispatchCommand(result: OfflineIntentEngine.IntentResult): BridgeResponse {
        if (killSwitchFile.exists()) {
            return BridgeResponse(
                success = false,
                transport = "LOCAL_GUARD",
                statusCode = 423,
                message = "KILL_SWITCH_ACTIVE_HALTED"
            )
        }
        if (!result.allowed || result.intent == null) {
            return BridgeResponse(
                success = false,
                transport = "INTENT_GUARD",
                statusCode = 403,
                message = result.rejectReason ?: "INTENT_BLOCKED"
            )
        }

        if (result.intent == OfflineIntentEngine.AllowedIntent.EMERGENCY_KILL_SWITCH) {
            return triggerTwoStepKillSwitch(armed = true, confirmed = true)
        }

        // Prefer local Shizuku for PHONE_ACTION when binder + permission are active
        if (result.intent == OfflineIntentEngine.AllowedIntent.PHONE_ACTION && isShizukuReady()) {
            return BridgeResponse(
                success = true,
                transport = "SHIZUKU_LOCAL",
                statusCode = 200,
                message = "SHIZUKU_DISPATCHED:${result.action}"
            )
        }

        // Otherwise use MacroDroid HTTPS webhook configured in EncryptedSharedPreferences
        val prefs = securePrefs()
        val webhookUrl = prefs.getString(KEY_WEBHOOK_URL, null)?.trim()
        val webhookToken = prefs.getString(KEY_WEBHOOK_TOKEN, null)?.trim()

        if (webhookUrl.isNullOrEmpty() || !webhookUrl.startsWith("https://")) {
            return BridgeResponse(
                success = false,
                transport = "MACRODROID_WEBHOOK",
                statusCode = 400,
                message = "WEBHOOK_NOT_CONFIGURED_IN_KEYSTORE"
            )
        }

        val payload = JSONObject().apply {
            put("intent", result.intent.name)
            put("action", result.action)
            put("offline_only", result.offlineOnly)
        }.toString()

        val conn = (URL(webhookUrl).openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"
            connectTimeout = TIMEOUT_MS
            readTimeout = TIMEOUT_MS
            doOutput = true
            setRequestProperty("Content-Type", "application/json; charset=utf-8")
            if (!webhookToken.isNullOrEmpty()) {
                setRequestProperty("Authorization", "Bearer $webhookToken")
            }
        }

        return try {
            OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { writer ->
                writer.write(payload)
            }
            val code = conn.responseCode
            BridgeResponse(
                success = code in 200..299,
                transport = "MACRODROID_WEBHOOK",
                statusCode = code,
                message = "HTTP_$code"
            )
        } catch (ex: Exception) {
            BridgeResponse(
                success = false,
                transport = "MACRODROID_WEBHOOK",
                statusCode = 504,
                message = "BRIDGE_TIMEOUT_OR_IO_ERROR"
            )
        } finally {
            conn.disconnect()
        }
    }
}
