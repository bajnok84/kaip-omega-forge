package com.kaip.zik.overlay

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.kaip.zik.bridge.DeviceBridgeClient
import com.kaip.zik.intent.OfflineIntentEngine
import java.io.File

/**
 * Private Sideload ZIK v4.0 Overlay Assistant Activity.
 * Features:
 *   - 3D SceneView/Filament avatar bust (zik_v4_overlay_lite.glb)
 *   - 1-tap offline voice/command dispatch (Gemma 4 LiteRT-LM / FunctionGemma adapter)
 *   - Two-step hardware/UI KILL_SWITCH emergency stop
 */
class ZikOverlayActivity : ComponentActivity() {

    private lateinit var intentEngine: OfflineIntentEngine
    private lateinit var bridgeClient: DeviceBridgeClient

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val ksFile = File(filesDir, "KILL_SWITCH.ON")
        intentEngine = OfflineIntentEngine(killSwitchFile = ksFile)
        bridgeClient = DeviceBridgeClient(context = applicationContext, killSwitchFile = ksFile)

        setContent {
            MaterialTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = Color(0xFF0E141B)
                ) {
                    ZikOverlayScreen(
                        intentEngine = intentEngine,
                        bridgeClient = bridgeClient
                    )
                }
            }
        }
    }
}

@Composable
fun ZikOverlayScreen(
    intentEngine: OfflineIntentEngine,
    bridgeClient: DeviceBridgeClient
) {
    var isListening by remember { mutableStateOf(false) }
    var killArmed by remember { mutableStateOf(false) }
    var statusText by remember { mutableStateOf("OFFLINE_READY") }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFF0E141B))
            .padding(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.SpaceBetween
    ) {
        Text(
            text = "KaiP ZIK v4.0 Overlay-Lite",
            color = Color(0xFF64E9FF),
            style = MaterialTheme.typography.titleMedium
        )

        ZikSceneViewHost(
            isListening = isListening,
            modifier = Modifier
                .fillMaxWidth()
                .weight(1f)
        )

        Text(
            text = statusText,
            color = Color(0xFFDCE6F2),
            style = MaterialTheme.typography.bodyMedium
        )

        Spacer(modifier = Modifier.height(12.dp))

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            // 1-Tap Voice / Swarm Dispatch
            Button(
                onClick = {
                    isListening = true
                    val res = intentEngine.dispatch("start swarm")
                    val bridgeResp = bridgeClient.dispatchCommand(res)
                    statusText = if (bridgeResp.success) {
                        "DISPATCHED:${res.intent?.name}"
                    } else {
                        "GUARD:${bridgeResp.message}"
                    }
                    isListening = false
                },
                modifier = Modifier.weight(1f)
            ) {
                Text("1-Tap Swarm")
            }

            // Two-Step KILL_SWITCH Emergency Stop
            Button(
                onClick = {
                    if (!killArmed) {
                        killArmed = true
                        statusText = "KILL_SWITCH_ARMED_TAP_AGAIN"
                    } else {
                        val resp = bridgeClient.triggerTwoStepKillSwitch(
                            armed = true,
                            confirmed = true
                        )
                        statusText = resp.message
                        killArmed = false
                    }
                },
                colors = ButtonDefaults.buttonColors(
                    containerColor = if (killArmed) Color(0xFFFF2D55) else Color(0xFF8B1E3F)
                ),
                modifier = Modifier.weight(1f)
            ) {
                Text(if (killArmed) "CONFIRM KILL" else "KILL_SWITCH")
            }
        }
    }
}
