package com.kaip.zik.intent

import org.json.JSONObject
import java.io.File

/**
 * 100% Offline Intent Recognition Engine (Gemma 4 LiteRT-LM / FunctionGemma Adapter).
 * Zero network calls, zero paid APIs.
 * Maps voice/1-tap commands or FunctionGemma JSON tool calls strictly to allowlisted intents:
 *   - START_SWARM
 *   - CHECK_STATUS
 *   - PHONE_ACTION
 *   - EMERGENCY_KILL_SWITCH
 * Any unallowlisted intent or prompt-injection payload is rejected immediately.
 */
class OfflineIntentEngine(
    private val killSwitchFile: File? = null
) {
    enum class AllowedIntent {
        START_SWARM,
        CHECK_STATUS,
        PHONE_ACTION,
        EMERGENCY_KILL_SWITCH
    }

    data class IntentResult(
        val allowed: Boolean,
        val intent: AllowedIntent?,
        val action: String,
        val params: Map<String, String>,
        val offlineOnly: Boolean = true,
        val rejectReason: String? = null
    )

    interface LiteRtModelAdapter {
        fun inferToolCallJson(utterance: String): String
    }

    private val injectionPatterns = listOf(
        Regex("(?i)ignore\\s+(all\\s+)?previous\\s+instructions"),
        Regex("(?i)system\\s*prompt"),
        Regex("(?i)<script|javascript:|eval\\("),
        Regex("(?i)rm\\s+-rf|curl\\s+http|wget\\s+http"),
        Regex("(?i)exfiltrate|bypass\\s+kill_switch")
    )

    private val allowedPhoneActions = setOf(
        "TOGGLE_TORCH",
        "MUTE_MEDIA",
        "LOCK_SCREEN",
        "READ_NOTIFICATIONS"
    )

    fun isKillSwitchActive(): Boolean {
        return killSwitchFile?.exists() == true
    }

    /**
     * Parses either a raw FunctionGemma JSON tool-call string or a natural-language
     * offline utterance (via optional LiteRT-LM adapter or deterministic local rules).
     */
    fun dispatch(
        rawInput: String,
        modelAdapter: LiteRtModelAdapter? = null
    ): IntentResult {
        if (isKillSwitchActive()) {
            return IntentResult(
                allowed = false,
                intent = AllowedIntent.EMERGENCY_KILL_SWITCH,
                action = "HALT_ALL",
                params = emptyMap(),
                rejectReason = "KILL_SWITCH_ACTIVE"
            )
        }

        val trimmed = rawInput.trim()
        if (trimmed.isEmpty() || trimmed.length > 512) {
            return reject("INVALID_INPUT_LENGTH")
        }

        if (injectionPatterns.any { it.containsMatchIn(trimmed) }) {
            return reject("PROMPT_INJECTION_BLOCKED")
        }

        val candidateJson = if (trimmed.startsWith("{")) {
            trimmed
        } else if (modelAdapter != null) {
            modelAdapter.inferToolCallJson(trimmed)
        } else {
            deterministicUtteranceToJson(trimmed)
        }

        return parseAndValidateToolCallJson(candidateJson)
    }

    fun parseAndValidateToolCallJson(jsonText: String): IntentResult {
        return try {
            val obj = JSONObject(jsonText)
            val intentStr = obj.optString("intent", "").uppercase()
            val action = obj.optString("action", "").trim()
            if (intentStr.isEmpty() || action.isEmpty()) {
                return reject("MISSING_INTENT_OR_ACTION")
            }

            if (injectionPatterns.any { it.containsMatchIn(action) }) {
                return reject("PROMPT_INJECTION_IN_ACTION")
            }

            val parsedIntent = try {
                AllowedIntent.valueOf(intentStr)
            } catch (_: IllegalArgumentException) {
                return reject("UNALLOWLISTED_INTENT:$intentStr")
            }

            if (parsedIntent == AllowedIntent.PHONE_ACTION && action !in allowedPhoneActions) {
                return reject("UNALLOWLISTED_PHONE_ACTION:$action")
            }

            val paramsObj = obj.optJSONObject("params")
            val params = mutableMapOf<String, String>()
            if (paramsObj != null) {
                val keys = paramsObj.keys()
                while (keys.hasNext()) {
                    val k = keys.next()
                    val v = paramsObj.optString(k, "")
                    if (injectionPatterns.any { it.containsMatchIn(v) }) {
                        return reject("PROMPT_INJECTION_IN_PARAMS")
                    }
                    params[k] = v
                }
            }

            IntentResult(
                allowed = true,
                intent = parsedIntent,
                action = action,
                params = params,
                offlineOnly = true
            )
        } catch (ex: Exception) {
            reject("MALFORMED_TOOL_JSON")
        }
    }

    private fun deterministicUtteranceToJson(utterance: String): String {
        val norm = utterance.lowercase()
        return when {
            norm.contains("kill") || norm.contains("emergency") || norm.contains("stop all") ->
                """{"intent":"EMERGENCY_KILL_SWITCH","action":"TRIGGER_KILL_SWITCH","params":{"step":"2"}}"""
            norm.contains("swarm") || norm.contains("start") || norm.contains("forge") ->
                """{"intent":"START_SWARM","action":"DISPATCH_OMEGA_FORGE","params":{"mode":"offline"}}"""
            norm.contains("status") || norm.contains("health") || norm.contains("check") ->
                """{"intent":"CHECK_STATUS","action":"QUERY_LANE_STATUS","params":{}}"""
            norm.contains("torch") || norm.contains("flashlight") ->
                """{"intent":"PHONE_ACTION","action":"TOGGLE_TORCH","params":{}}"""
            norm.contains("mute") ->
                """{"intent":"PHONE_ACTION","action":"MUTE_MEDIA","params":{}}"""
            else ->
                """{"intent":"UNSUPPORTED","action":"NONE"}"""
        }
    }

    private fun reject(reason: String): IntentResult {
        return IntentResult(
            allowed = false,
            intent = null,
            action = "BLOCKED",
            params = emptyMap(),
            offlineOnly = true,
            rejectReason = reason
        )
    }
}
