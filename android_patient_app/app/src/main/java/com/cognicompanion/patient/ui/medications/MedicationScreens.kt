package com.cognicompanion.patient.ui.medications

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.cognicompanion.patient.data.model.MedicineCatalogItemDto
import com.cognicompanion.patient.data.model.TimelineEntry
import java.time.LocalDate
import java.time.format.DateTimeFormatter

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MedicationOverviewScreen(
    onBack: () -> Unit,
    onOpenAdd: () -> Unit,
    onOpenHistory: () -> Unit,
    onOpenSafety: () -> Unit,
    onOpenAdverseEvent: () -> Unit,
    viewModel: MedicationViewModel = hiltViewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    var skipTarget by remember { mutableStateOf<TimelineEntry?>(null) }
    var skipReason by remember { mutableStateOf("") }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("My Medications", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    IconButton(onClick = viewModel::loadOverview) {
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
            // Navigation shortcuts
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Button(onClick = onOpenAdd, modifier = Modifier.weight(1f)) {
                        Icon(Icons.Default.Add, null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Add Med")
                    }
                    OutlinedButton(onClick = onOpenSafety, modifier = Modifier.weight(1f)) {
                        Icon(Icons.Default.Shield, null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Safety")
                    }
                }
                Spacer(Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    OutlinedButton(onClick = onOpenHistory, modifier = Modifier.weight(1f)) {
                        Icon(Icons.Default.History, null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("History")
                    }
                    OutlinedButton(onClick = onOpenAdverseEvent, modifier = Modifier.weight(1f)) {
                        Icon(Icons.Default.ReportProblem, null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Side Effect")
                    }
                }
            }

            if (uiState.isLoading) {
                item {
                    Box(Modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator()
                    }
                }
            } else if (uiState.error != null) {
                item {
                    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(uiState.error ?: "Error", color = MaterialTheme.colorScheme.onErrorContainer)
                            Button(onClick = viewModel::loadOverview) { Text("Retry") }
                        }
                    }
                }
            }

            // Today's Doses
            item {
                Text(
                    "Today's Doses",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
            }
            if (!uiState.isLoading && uiState.todayDoses.isEmpty()) {
                item {
                    Card(Modifier.fillMaxWidth()) {
                        Text(
                            "No doses scheduled for today.",
                            modifier = Modifier.padding(16.dp),
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            } else {
                items(uiState.todayDoses) { dose ->
                    val medId = (dose.metadata["medication_id"] as? String) ?: dose.id
                    val schedId = dose.metadata["schedule_id"] as? String
                    val status = (dose.metadata["event_type"] as? String)
                        ?: if (dose.metadata["taken"] == true) "taken" else "scheduled"

                    Card(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(
                                Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(dose.title, fontSize = 20.sp, fontWeight = FontWeight.Bold)
                                Text(
                                    dose.displayTime,
                                    fontWeight = FontWeight.SemiBold,
                                    color = MaterialTheme.colorScheme.primary
                                )
                            }
                            dose.description?.let { Text(it, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                            AssistChip(
                                onClick = {},
                                label = { Text("Status: ${status.uppercase()}") }
                            )
                            if (status != "taken" && status != "skipped") {
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Button(
                                        onClick = { viewModel.logDoseAction(medId, schedId, "taken") },
                                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF2E7D32))
                                    ) { Text("Taken") }
                                    OutlinedButton(
                                        onClick = { viewModel.logDoseAction(medId, schedId, "snoozed") }
                                    ) { Text("Snooze") }
                                    TextButton(
                                        onClick = { skipTarget = dose }
                                    ) { Text("Skip") }
                                }
                            }
                        }
                    }
                }
            }

            // Recorded Medications List
            item {
                Spacer(Modifier.height(6.dp))
                Text(
                    "Current Medicines",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
            }
            items(uiState.medications) { med ->
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(med.name, fontSize = 18.sp, fontWeight = FontWeight.Bold)
                        med.dosage?.let { Text("Dose: $it") }
                        med.instructions?.let { Text("Instructions: $it") }
                        Text(
                            "User-provided — not clinically verified",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        }
    }

    skipTarget?.let { target ->
        val medId = (target.metadata["medication_id"] as? String) ?: target.id
        val schedId = target.metadata["schedule_id"] as? String
        AlertDialog(
            onDismissRequest = { skipTarget = null },
            title = { Text("Skip ${target.title}?") },
            text = {
                OutlinedTextField(
                    value = skipReason,
                    onValueChange = { skipReason = it },
                    label = { Text("Reason (optional)") },
                    singleLine = true
                )
            },
            confirmButton = {
                Button(onClick = {
                    viewModel.logDoseAction(medId, schedId, "skipped", skipReason.ifBlank { null })
                    skipReason = ""
                    skipTarget = null
                }) { Text("Confirm Skip") }
            },
            dismissButton = {
                TextButton(onClick = { skipTarget = null }) { Text("Cancel") }
            }
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AddMedicationScreen(
    onBack: () -> Unit,
    viewModel: MedicationViewModel = hiltViewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    var query by remember { mutableStateOf("") }
    var selectedCatalog by remember { mutableStateOf<MedicineCatalogItemDto?>(null) }
    var customName by remember { mutableStateOf("") }
    var dosage by remember { mutableStateOf("") }
    var scheduledTime by remember { mutableStateOf("08:00") }
    var instructions by remember { mutableStateOf("") }
    var medicationType by remember { mutableStateOf("prescribed") }
    var isPrn by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) { viewModel.searchCatalog("") }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Add Medication", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                }
            )
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer)) {
                Text(
                    "Prescription details entered here are user-provided and not clinically verified. " +
                        "Always follow your doctor's prescription.",
                    modifier = Modifier.padding(12.dp),
                    style = MaterialTheme.typography.bodySmall
                )
            }

            OutlinedTextField(
                value = query,
                onValueChange = {
                    query = it
                    viewModel.searchCatalog(it)
                },
                label = { Text("Search medicine catalogue") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )

            if (uiState.catalogResults.isNotEmpty() && selectedCatalog == null) {
                uiState.catalogResults.take(5).forEach { item ->
                    OutlinedCard(
                        onClick = {
                            selectedCatalog = item
                            customName = item.genericName
                        },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(12.dp)) {
                            Text(item.genericName, fontWeight = FontWeight.Bold)
                            Text(
                                "${item.clinicalArea} • ${item.therapeuticClass}",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }

            selectedCatalog?.let { cat ->
                AssistChip(
                    onClick = { selectedCatalog = null },
                    label = { Text("Catalogue: ${cat.genericName} (tap to change)") }
                )
            }

            OutlinedTextField(
                value = customName,
                onValueChange = { customName = it },
                label = { Text("Medicine name") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )
            OutlinedTextField(
                value = dosage,
                onValueChange = { dosage = it },
                label = { Text("Prescribed dose (e.g. 500 mg / 1 tablet)") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf("prescribed" to "Prescribed", "otc" to "OTC", "supplement" to "Supplement").forEach { (typeVal, label) ->
                    FilterChip(
                        selected = medicationType == typeVal,
                        onClick = { medicationType = typeVal },
                        label = { Text(label) }
                    )
                }
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("As-needed (PRN) medicine", fontWeight = FontWeight.Medium)
                Switch(checked = isPrn, onCheckedChange = { isPrn = it })
            }
            if (!isPrn) {
                OutlinedTextField(
                    value = scheduledTime,
                    onValueChange = { scheduledTime = it },
                    label = { Text("Scheduled time (HH:mm)") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
            }
            OutlinedTextField(
                value = instructions,
                onValueChange = { instructions = it },
                label = { Text("Prescribed instructions (optional)") },
                modifier = Modifier.fillMaxWidth()
            )

            uiState.error?.let {
                Text(it, color = MaterialTheme.colorScheme.error)
            }

            Button(
                onClick = {
                    viewModel.saveMedication(
                        catalogItem = selectedCatalog,
                        customName = customName,
                        dosage = dosage,
                        scheduledTime = scheduledTime,
                        instructions = instructions,
                        medicationType = medicationType,
                        isPrn = isPrn,
                        onSuccess = onBack
                    )
                },
                enabled = !uiState.isSubmitting && (selectedCatalog != null || customName.isNotBlank()),
                modifier = Modifier.fillMaxWidth().height(54.dp)
            ) {
                Text(if (uiState.isSubmitting) "Saving..." else "Save Medication", fontSize = 18.sp)
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MedicationHistoryScreen(
    onBack: () -> Unit,
    viewModel: MedicationViewModel = hiltViewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val today = remember { LocalDate.now().format(DateTimeFormatter.ISO_DATE) }
    val yesterday = remember { LocalDate.now().minusDays(1).format(DateTimeFormatter.ISO_DATE) }

    LaunchedEffect(Unit) { viewModel.loadHistory(today) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Dose History", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                }
            )
        }
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding).padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(
                    selected = uiState.historyDate == today,
                    onClick = { viewModel.loadHistory(today) },
                    label = { Text("Today") }
                )
                FilterChip(
                    selected = uiState.historyDate == yesterday,
                    onClick = { viewModel.loadHistory(yesterday) },
                    label = { Text("Yesterday") }
                )
            }

            if (uiState.isLoading) {
                CircularProgressIndicator()
            } else if (uiState.historyDoses.isEmpty()) {
                Text("No dose records for ${uiState.historyDate}.", color = MaterialTheme.colorScheme.onSurfaceVariant)
            } else {
                LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    items(uiState.historyDoses) { entry ->
                        val status = (entry.metadata["event_type"] as? String)
                            ?: if (entry.metadata["taken"] == true) "taken" else "missed"
                        Card(Modifier.fillMaxWidth()) {
                            Row(
                                Modifier.padding(14.dp).fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Column {
                                    Text(entry.title, fontWeight = FontWeight.Bold)
                                    Text(entry.displayTime, style = MaterialTheme.typography.bodySmall)
                                }
                                Text(status.uppercase(), fontWeight = FontWeight.SemiBold)
                            }
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SafetyAlertsScreen(
    onBack: () -> Unit,
    viewModel: MedicationViewModel = hiltViewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    LaunchedEffect(Unit) { viewModel.loadSafetyAlerts() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Safety Alerts", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                }
            )
        }
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding).padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer)) {
                Text(
                    uiState.safetyResponse?.disclaimer
                        ?: "This screening is limited to configured rules. Do not change treatment based on an alert.",
                    modifier = Modifier.padding(12.dp),
                    style = MaterialTheme.typography.bodySmall
                )
            }

            when {
                uiState.isLoading -> CircularProgressIndicator()
                uiState.error != null -> {
                    Text(uiState.error ?: "Error", color = MaterialTheme.colorScheme.error)
                    Button(onClick = viewModel::loadSafetyAlerts) { Text("Retry") }
                }
                uiState.safetyResponse?.alerts.isNullOrEmpty() -> {
                    Text("No configured safety alerts found for your current medicines.")
                }
                else -> {
                    LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        items(uiState.safetyResponse?.alerts ?: emptyList()) { alert ->
                            Card(
                                modifier = Modifier.fillMaxWidth(),
                                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)
                            ) {
                                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text(
                                        "${alert.category.uppercase()} • ${alert.severity.uppercase()}",
                                        style = MaterialTheme.typography.labelMedium,
                                        fontWeight = FontWeight.Bold
                                    )
                                    Text(alert.message, fontWeight = FontWeight.SemiBold)
                                    Text(
                                        "Source: ${alert.evidence.sourceTitle} (${alert.evidence.reviewStatus})",
                                        style = MaterialTheme.typography.bodySmall
                                    )
                                    Text(
                                        alert.action,
                                        style = MaterialTheme.typography.bodySmall,
                                        fontWeight = FontWeight.Medium
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdverseEventScreen(
    onBack: () -> Unit,
    viewModel: MedicationViewModel = hiltViewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    var symptoms by remember { mutableStateOf("") }
    var selectedMedId by remember { mutableStateOf<String?>(null) }
    var severity by remember { mutableStateOf("mild") }
    var recentMedChange by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) { viewModel.loadAdverseEvents() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Report Side Effect", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                }
            )
        }
    ) { padding ->
        Column(
            Modifier.fillMaxSize().padding(padding).verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            if (uiState.medications.isNotEmpty()) {
                Text("Select related medicine (optional):", fontWeight = FontWeight.Medium)
                uiState.medications.forEach { med ->
                    FilterChip(
                        selected = selectedMedId == med.id,
                        onClick = { selectedMedId = if (selectedMedId == med.id) null else med.id },
                        label = { Text(med.name) }
                    )
                }
            }

            OutlinedTextField(
                value = symptoms,
                onValueChange = { symptoms = it },
                label = { Text("Describe suspected symptoms you noticed") },
                modifier = Modifier.fillMaxWidth(),
                minLines = 3
            )

            Text("Severity:", fontWeight = FontWeight.Medium)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf("mild", "moderate", "severe").forEach { sev ->
                    FilterChip(
                        selected = severity == sev,
                        onClick = { severity = sev },
                        label = { Text(sev.replaceFirstChar { it.uppercase() }) }
                    )
                }
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("Started/stopped/changed a medicine recently?", modifier = Modifier.weight(1f))
                Switch(checked = recentMedChange, onCheckedChange = { recentMedChange = it })
            }
            Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer)) {
                Text(
                    "Recorded as a suspected adverse reaction (PvPI / IPC India context). Does not diagnose causation.",
                    modifier = Modifier.padding(10.dp),
                    style = MaterialTheme.typography.bodySmall
                )
            }

            uiState.actionMessage?.let { Text(it, color = Color(0xFF2E7D32), fontWeight = FontWeight.Medium) }
            uiState.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }

            Button(
                onClick = {
                    viewModel.submitAdverseEvent(
                        medicationIds = selectedMedId?.let { listOf(it) } ?: emptyList(),
                        symptoms = symptoms,
                        onsetAtIso = null,
                        severity = severity,
                        recentMedChange = recentMedChange
                    )
                    symptoms = ""
                },
                enabled = !uiState.isSubmitting && symptoms.trim().length >= 2,
                modifier = Modifier.fillMaxWidth().height(54.dp)
            ) {
                Text(if (uiState.isSubmitting) "Submitting..." else "Submit Report", fontSize = 18.sp)
            }

            if (uiState.adverseEvents.isNotEmpty()) {
                HorizontalDivider()
                Text("Recent Reports", fontWeight = FontWeight.Bold)
                uiState.adverseEvents.forEach { ev ->
                    Card(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(12.dp)) {
                            Text(ev.symptoms, fontWeight = FontWeight.Medium)
                            Text(
                                "Status: ${ev.escalationStatus} • ${ev.reportedAt.take(10)}",
                                style = MaterialTheme.typography.bodySmall
                            )
                        }
                    }
                }
            }
        }
    }
}
