package com.kaip.omegaforge

import androidx.compose.material3.MaterialTheme
import app.cash.paparazzi.DeviceConfig
import app.cash.paparazzi.Paparazzi
import org.junit.Rule
import org.junit.Test

class ForgeScreenPaparazziTest {

    @get:Rule
    val paparazzi = Paparazzi(
        deviceConfig = DeviceConfig.PIXEL_6,
        theme = "android:Theme.Material.Light.NoActionBar"
    )

    @Test
    fun forgeHostScreen_defaultState_rendersCleanly() {
        paparazzi.snapshot {
            MaterialTheme {
                ForgeHostScreen(
                    state = ForgeUiState(
                        repoOwner = "example-owner",
                        repoName = "omega_forge"
                    ),
                    onTitleChange = {},
                    onWinScoreChange = {},
                    onRepoOwnerChange = {},
                    onRepoNameChange = {},
                    onBlueprintJsonChange = {},
                    onTriggerBuild = {}
                )
            }
        }
    }
}
