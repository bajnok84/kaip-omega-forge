package com.kaip.omegaforge

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONObject

class ForgeViewModel(
    private val repository: BlueprintRepository = BlueprintRepository()
) : ViewModel() {

    private val _uiState = MutableStateFlow(ForgeUiState())
    val uiState: StateFlow<ForgeUiState> = _uiState.asStateFlow()

    fun updateTitle(title: String) {
        _uiState.update { state ->
            state.copy(
                gameTitle = title,
                blueprintJson = rebuildJson(state.blueprintJson, title = title)
            )
        }
    }

    fun updateWinScore(winScore: String) {
        _uiState.update { state ->
            state.copy(
                winScore = winScore,
                blueprintJson = rebuildJson(state.blueprintJson, winScore = winScore.toIntOrNull())
            )
        }
    }

    fun updateRepoOwner(owner: String) {
        _uiState.update { it.copy(repoOwner = owner.trim()) }
    }

    fun updateRepoName(name: String) {
        _uiState.update { it.copy(repoName = name.trim()) }
    }

    fun updateBlueprintJson(rawJson: String) {
        _uiState.update { it.copy(blueprintJson = rawJson) }
    }

    fun triggerCloudBuild(runtimeToken: String) {
        val current = _uiState.value
        if (current.isDispatching) return

        _uiState.update {
            it.copy(isDispatching = true, statusMessage = "Dispatching forge-ci.yml (8s timeout)...")
        }

        viewModelScope.launch {
            val result = repository.triggerForgeBuild(
                repoOwner = current.repoOwner,
                repoName = current.repoName,
                workflowRef = current.workflowRef,
                bearerToken = runtimeToken,
                blueprintJson = current.blueprintJson
            )
            _uiState.update {
                when (result) {
                    is DispatchResult.Success -> it.copy(
                        isDispatching = false,
                        statusMessage = result.message
                    )
                    is DispatchResult.Failure -> it.copy(
                        isDispatching = false,
                        statusMessage = result.reason
                    )
                }
            }
        }
    }

    private fun rebuildJson(
        existing: String,
        title: String? = null,
        winScore: Int? = null
    ): String {
        return runCatching {
            val root = JSONObject(existing)
            if (title != null) root.put("title", title)
            if (winScore != null) {
                val gameplay = root.optJSONObject("gameplay") ?: JSONObject()
                gameplay.put("win_score", winScore)
                root.put("gameplay", gameplay)
            }
            root.toString(2)
        }.getOrDefault(existing)
    }
}
