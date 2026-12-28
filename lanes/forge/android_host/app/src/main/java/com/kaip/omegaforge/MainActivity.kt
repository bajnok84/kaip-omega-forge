package com.kaip.omegaforge

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                val vm: ForgeViewModel = viewModel()
                val state by vm.uiState.collectAsState()
                ForgeHostScreen(
                    state = state,
                    onTitleChange = vm::updateTitle,
                    onWinScoreChange = vm::updateWinScore,
                    onRepoOwnerChange = vm::updateRepoOwner,
                    onRepoNameChange = vm::updateRepoName,
                    onBlueprintJsonChange = vm::updateBlueprintJson,
                    onTriggerBuild = vm::triggerCloudBuild
                )
            }
        }
    }
}

@Composable
fun ForgeHostScreen(
    state: ForgeUiState,
    onTitleChange: (String) -> Unit,
    onWinScoreChange: (String) -> Unit,
    onRepoOwnerChange: (String) -> Unit,
    onRepoNameChange: (String) -> Unit,
    onBlueprintJsonChange: (String) -> Unit,
    onTriggerBuild: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    var runtimeToken by remember { mutableStateOf("") }

    Scaffold(modifier = modifier.fillMaxSize()) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(16.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "KAIP-OMEGA-FORGE Host",
                style = MaterialTheme.typography.headlineSmall
            )

            OutlinedTextField(
                value = state.gameTitle,
                onValueChange = onTitleChange,
                label = { Text("Game Title") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )

            OutlinedTextField(
                value = state.winScore,
                onValueChange = onWinScoreChange,
                label = { Text("Win Score") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )

            OutlinedTextField(
                value = state.repoOwner,
                onValueChange = onRepoOwnerChange,
                label = { Text("GitHub Owner") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )

            OutlinedTextField(
                value = state.repoName,
                onValueChange = onRepoNameChange,
                label = { Text("GitHub Repo") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )

            OutlinedTextField(
                value = runtimeToken,
                onValueChange = { runtimeToken = it },
                label = { Text("Runtime PAT (never persisted)") },
                visualTransformation = PasswordVisualTransformation(),
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )

            OutlinedTextField(
                value = state.blueprintJson,
                onValueChange = onBlueprintJsonChange,
                label = { Text("Blueprint JSON") },
                modifier = Modifier.fillMaxWidth(),
                minLines = 6
            )

            Button(
                onClick = { onTriggerBuild(runtimeToken) },
                enabled = !state.isDispatching,
                modifier = Modifier.fillMaxWidth()
            ) {
                if (state.isDispatching) {
                    CircularProgressIndicator(strokeWidth = 2.dp)
                } else {
                    Text("Trigger forge-ci.yml")
                }
            }

            Card(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = state.statusMessage,
                    modifier = Modifier.padding(12.dp),
                    style = MaterialTheme.typography.bodyMedium
                )
            }
        }
    }
}
