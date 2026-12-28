package com.kaip.omegaforge

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.concurrent.TimeUnit

sealed interface DispatchResult {
    data class Success(val message: String) : DispatchResult
    data class Failure(val reason: String) : DispatchResult
}

class BlueprintRepository(
    private val client: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(8, TimeUnit.SECONDS)
        .readTimeout(8, TimeUnit.SECONDS)
        .writeTimeout(8, TimeUnit.SECONDS)
        .callTimeout(8, TimeUnit.SECONDS)
        .build()
) {
    suspend fun triggerForgeBuild(
        repoOwner: String,
        repoName: String,
        workflowRef: String,
        bearerToken: String,
        blueprintJson: String
    ): DispatchResult = withContext(Dispatchers.IO) {
        if (repoOwner.isBlank() || repoName.isBlank()) {
            return@withContext DispatchResult.Failure("Repository owner and name are required.")
        }
        if (bearerToken.isBlank()) {
            return@withContext DispatchResult.Failure("Runtime GitHub token is required (never hardcoded).")
        }
        val parsed = runCatching { JSONObject(blueprintJson) }.getOrElse {
            return@withContext DispatchResult.Failure("Invalid blueprint JSON: ${it.message}")
        }

        val payload = JSONObject().apply {
            put("ref", workflowRef)
            put(
                "inputs",
                JSONObject().apply {
                    put("game_id", parsed.optString("game_id", "omega_pulse_3d"))
                    put("publish_play_internal", "false")
                }
            )
        }

        val url = "https://api.github.com/repos/$repoOwner/$repoName/actions/workflows/forge-ci.yml/dispatches"
        val request = Request.Builder()
            .url(url)
            .addHeader("Accept", "application/vnd.github+json")
            .addHeader("Authorization", "Bearer $bearerToken")
            .addHeader("X-GitHub-Api-Version", "2022-11-28")
            .post(payload.toString().toRequestBody("application/json; charset=utf-8".toMediaType()))
            .build()

        runCatching {
            client.newCall(request).execute().use { response ->
                if (response.isSuccessful) {
                    DispatchResult.Success("CI workflow_dispatch accepted (HTTP ${response.code}).")
                } else {
                    DispatchResult.Failure("GitHub API error HTTP ${response.code}.")
                }
            }
        }.getOrElse { error ->
            DispatchResult.Failure("Network/timeout failure (8s cap): ${error.message}")
        }
    }
}
