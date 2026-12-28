package com.kaip.omegaforge

data class ForgeUiState(
    val gameTitle: String = "Omega Pulse 3D",
    val gameId: String = "omega_pulse_3d",
    val winScore: String = "100",
    val playerSpeed: String = "9.0",
    val blueprintJson: String = DEFAULT_BLUEPRINT_JSON,
    val repoOwner: String = "",
    val repoName: String = "omega_forge",
    val workflowRef: String = "feat/omega-forge-v1",
    val isDispatching: Boolean = false,
    val statusMessage: String = "Ready to edit blueprint and trigger CI."
) {
    companion object {
        const val DEFAULT_BLUEPRINT_JSON: String = """{
  "schema_version": "1.0.0",
  "game_id": "omega_pulse_3d",
  "title": "Omega Pulse 3D",
  "version": "1.0.0",
  "license_spdx": "MIT",
  "package_name": "com.kaip.omegapulse3d",
  "gameplay": {
    "player_speed": 9.0,
    "win_score": 100
  }
}"""
    }
}
