package com.kaip.zik.overlay

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import io.github.sceneview.Scene
import io.github.sceneview.math.Position
import io.github.sceneview.node.ModelNode
import io.github.sceneview.rememberEngine
import io.github.sceneview.rememberModelLoader

/**
 * SceneView / Filament 3D GLB Overlay Host.
 * Renders assets/zik_v4_overlay_lite.glb with idle_breath / listening_pulse animations.
 */
@Composable
fun ZikSceneViewHost(
    isListening: Boolean,
    modifier: Modifier = Modifier
) {
    val engine = rememberEngine()
    val modelLoader = rememberModelLoader(engine)
    val modelNode = remember(modelLoader) {
        val instance = modelLoader.createModelInstance(
            assetFileLocation = "zik_v4_overlay_lite.glb"
        )
        ModelNode(
            modelInstance = instance,
            scaleToUnits = 0.85f
        ).apply {
            position = Position(x = 0.0f, y = -0.35f, z = 0.0f)
        }
    }

    val targetAnim = if (isListening) "listening_pulse" else "idle_breath"
    LaunchedEffect(modelNode, targetAnim) {
        modelNode.playAnimation(targetAnim, loop = true)
    }

    Box(modifier = modifier) {
        Scene(
            modifier = Modifier.fillMaxSize(),
            engine = engine,
            modelLoader = modelLoader,
            childNodes = listOf(modelNode)
        )
    }
}
