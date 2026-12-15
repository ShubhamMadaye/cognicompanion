package com.cognicompanion.patient.ui.doctorconnect

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorConnectScreen(
    onBack: () -> Unit,
    viewModel: DoctorConnectViewModel = hiltViewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    var searchQuery by remember { mutableStateOf("") }
    var inviteName by remember { mutableStateOf("") }
    var invitePhone by remember { mutableStateOf("") }
    var apptReason by remember { mutableStateOf("") }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Doctor Connect & Consent", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    IconButton(onClick = { viewModel.loadAll(searchQuery) }) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh")
                    }
                }
            )
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            uiState.message?.let { msg ->
                item {
                    Card(colors = CardDefaults.cardColors(containerColor = Color(0xFFE8F5E9))) {
                        Text(msg, modifier = Modifier.padding(12.dp), color = Color(0xFF1B5E20))
                    }
                }
            }
            uiState.error?.let { err ->
                item {
                    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)) {
                        Text(err, modifier = Modifier.padding(12.dp), color = MaterialTheme.colorScheme.onErrorContainer)
                    }
                }
            }

            // Active / Pending Connections + Granular Consent Toggles
            item {
                Text("My Connected Doctors", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            }
            if (uiState.connections.isEmpty()) {
                item { Text("No doctors connected yet.", color = MaterialTheme.colorScheme.onSurfaceVariant) }
            } else {
                items(uiState.connections) { conn ->
                    Card(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(
                                conn.doctorProfile?.fullName ?: conn.invitedDoctorName ?: "Doctor",
                                fontWeight = FontWeight.Bold
                            )
                            Text("Status: ${conn.status.uppercase()}", style = MaterialTheme.typography.bodySmall)

                            if (conn.status == "active" && conn.doctorProfile != null) {
                                Text("Data Sharing Consent:", fontWeight = FontWeight.Medium, style = MaterialTheme.typography.labelMedium)
                                val scopes = listOf("medications", "adherence", "adverse_events", "appointments")
                                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    scopes.take(2).forEach { scope ->
                                        val activeConsent = uiState.consents.firstOrNull {
                                            it.recipientUserId == conn.doctorProfile.userId && it.scope == scope && it.revokedAt == null
                                        }
                                        FilterChip(
                                            selected = activeConsent != null,
                                            onClick = { viewModel.toggleConsent(conn.doctorProfile.userId, scope, activeConsent?.id) },
                                            label = { Text(scope) }
                                        )
                                    }
                                }
                                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    scopes.drop(2).forEach { scope ->
                                        val activeConsent = uiState.consents.firstOrNull {
                                            it.recipientUserId == conn.doctorProfile.userId && it.scope == scope && it.revokedAt == null
                                        }
                                        FilterChip(
                                            selected = activeConsent != null,
                                            onClick = { viewModel.toggleConsent(conn.doctorProfile.userId, scope, activeConsent?.id) },
                                            label = { Text(scope) }
                                        )
                                    }
                                }

                                OutlinedTextField(
                                    value = apptReason,
                                    onValueChange = { apptReason = it },
                                    label = { Text("Appointment reason (optional)") },
                                    modifier = Modifier.fillMaxWidth(),
                                    singleLine = true
                                )
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Button(onClick = {
                                        viewModel.requestAppointment(conn.doctorProfile.id, apptReason)
                                        apptReason = ""
                                    }) { Text("Request Appointment") }
                                    TextButton(onClick = { viewModel.revokeConnection(conn.id) }) {
                                        Text("Revoke", color = MaterialTheme.colorScheme.error)
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Discover Verified Doctors
            item {
                Spacer(Modifier.height(4.dp))
                Text("Find Verified Doctors", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                OutlinedTextField(
                    value = searchQuery,
                    onValueChange = {
                        searchQuery = it
                        viewModel.loadAll(it)
                    },
                    label = { Text("Search by doctor name") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
            }
            items(uiState.doctors) { doc ->
                Card(Modifier.fillMaxWidth()) {
                    Row(Modifier.padding(14.dp).fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Column(Modifier.weight(1f)) {
                            Text(doc.fullName, fontWeight = FontWeight.Bold)
                            Text("${doc.speciality} ${doc.city?.let { "• $it" } ?: ""}", style = MaterialTheme.typography.bodySmall)
                        }
                        Button(onClick = { viewModel.connectDoctor(doc.id) }) { Text("Connect") }
                    }
                }
            }

            // Invite Family Doctor
            item {
                Spacer(Modifier.height(4.dp))
                Text("Invite Your Family Doctor", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                OutlinedTextField(
                    value = inviteName,
                    onValueChange = { inviteName = it },
                    label = { Text("Doctor's name") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
                Spacer(Modifier.height(6.dp))
                OutlinedTextField(
                    value = invitePhone,
                    onValueChange = { invitePhone = it },
                    label = { Text("WhatsApp phone (optional)") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
                Spacer(Modifier.height(8.dp))
                Button(
                    onClick = {
                        if (inviteName.isNotBlank()) {
                            viewModel.inviteDoctor(inviteName, invitePhone)
                            inviteName = ""
                            invitePhone = ""
                        }
                    },
                    enabled = inviteName.isNotBlank(),
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Send Doctor Invitation") }
            }

            // Upcoming Appointments
            if (uiState.appointments.isNotEmpty()) {
                item {
                    Spacer(Modifier.height(4.dp))
                    Text("My Appointments", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                }
                items(uiState.appointments) { appt ->
                    Card(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(12.dp)) {
                            Text(appt.doctorProfile?.fullName ?: "Doctor", fontWeight = FontWeight.Bold)
                            Text("${appt.requestedDatetime.take(16)} • ${appt.status.uppercase()}", style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }
            }
        }
    }
}
