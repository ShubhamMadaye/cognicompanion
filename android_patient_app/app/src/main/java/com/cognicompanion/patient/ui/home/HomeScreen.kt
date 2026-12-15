package com.cognicompanion.patient.ui.home

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material.icons.filled.CalendarToday
import androidx.compose.material.icons.filled.Medication
import androidx.compose.material.icons.filled.Person
import androidx.compose.material3.*
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.cognicompanion.patient.ui.components.AdherenceProgressCard
import com.cognicompanion.patient.ui.components.CompactMedicationTile
import com.cognicompanion.patient.ui.components.DoseStatus
import com.cognicompanion.patient.ui.components.EmptyState
import com.cognicompanion.patient.ui.components.LoadingState
import com.cognicompanion.patient.ui.components.MedicationCard
import com.cognicompanion.patient.ui.components.SecondaryButton
import com.cognicompanion.patient.ui.components.SectionHeader
import com.cognicompanion.patient.ui.components.WeekDayStrip
import com.cognicompanion.patient.ui.theme.CogniColors
import com.cognicompanion.patient.ui.theme.CogniSpacing
import java.time.LocalDate
import java.time.format.TextStyle
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreen(
    onLogout: () -> Unit,
    onOpenToday: () -> Unit = {},
    onOpenMedications: () -> Unit = {},
    onOpenDoctorConnect: () -> Unit = {},
    viewModel: HomeViewModel = hiltViewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    var isUserRefreshing by remember { mutableStateOf(false) }

    LaunchedEffect(uiState.isLoading) {
        if (!uiState.isLoading) {
            isUserRefreshing = false
        }
    }

    val today = remember { LocalDate.now() }
    val weekDays = remember(today) {
        (-3..3).map { offset ->
            val d = today.plusDays(offset.toLong())
            d.dayOfMonth.toString() to d.dayOfWeek.getDisplayName(TextStyle.SHORT, Locale.getDefault())
        }
    }
    var selectedDayIndex by remember { mutableIntStateOf(3) }

    Scaffold(
        containerColor = CogniColors.Ivory,
        topBar = {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .statusBarsPadding()
                    .padding(horizontal = CogniSpacing.md, vertical = CogniSpacing.sm),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Surface(
                    shape = RoundedCornerShape(24.dp),
                    color = CogniColors.CardSurface,
                    border = BorderStroke(1.dp, CogniColors.BorderSubtle)
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Box(
                            modifier = Modifier
                                .size(28.dp)
                                .clip(CircleShape)
                                .background(CogniColors.LightBlue),
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                imageVector = Icons.Default.Person,
                                contentDescription = null,
                                tint = CogniColors.PrimaryTeal,
                                modifier = Modifier.size(16.dp)
                            )
                        }
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(
                            text = "Hi, ${uiState.patientName.ifBlank { "Patient" }}",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold,
                            color = CogniColors.TextPrimary
                        )
                    }
                }

                IconButton(
                    onClick = onLogout,
                    modifier = Modifier.defaultMinSize(
                        minWidth = CogniSpacing.minTouchTarget,
                        minHeight = CogniSpacing.minTouchTarget
                    )
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.Logout,
                        contentDescription = "Logout",
                        tint = CogniColors.PrimaryTeal
                    )
                }
            }
        }
    ) { padding ->
        PullToRefreshBox(
            isRefreshing = isUserRefreshing,
            onRefresh = {
                isUserRefreshing = true
                viewModel.load()
            },
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
        ) {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(
                    horizontal = CogniSpacing.md,
                    vertical = CogniSpacing.sm
                ),
                verticalArrangement = Arrangement.spacedBy(CogniSpacing.md)
            ) {
                item {
                    Text(
                        text = "Your schedule",
                        style = MaterialTheme.typography.headlineMedium,
                        fontWeight = FontWeight.Bold,
                        color = CogniColors.TextPrimary
                    )
                }

                item {
                    WeekDayStrip(
                        days = weekDays,
                        selectedIndex = selectedDayIndex,
                        onSelectDay = { selectedDayIndex = it }
                    )
                }

                if (uiState.isLoading && uiState.timeline.isEmpty()) {
                    item {
                        LoadingState(itemCount = 3)
                    }
                } else if (uiState.error != null && uiState.dashboard == null && uiState.timeline.isEmpty()) {
                    item {
                        EmptyState(
                            title = "Unable to load schedule",
                            message = uiState.error ?: "Please check your connection and try again.",
                            actionLabel = "Retry",
                            onAction = viewModel::load
                        )
                    }
                } else {
                    val medEntries = uiState.timeline.filter {
                        it.kind.equals("medication", ignoreCase = true)
                    }

                    if (medEntries.isNotEmpty()) {
                        item {
                            val firstTwo = medEntries.take(2)
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(CogniSpacing.sm)
                            ) {
                                firstTwo.forEach { entry ->
                                    CompactMedicationTile(
                                        medicineName = entry.title,
                                        dosage = entry.description ?: "Scheduled dose",
                                        timeLabel = entry.displayTime.ifBlank { "Today" },
                                        onClick = onOpenMedications,
                                        modifier = Modifier.weight(1f)
                                    )
                                }
                                if (firstTwo.size == 1) {
                                    Spacer(modifier = Modifier.weight(1f))
                                }
                            }
                        }
                    }

                    item {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(CogniSpacing.sm)
                        ) {
                            QuickActionTile(
                                label = "Daily Plan",
                                icon = Icons.Default.CalendarToday,
                                onClick = onOpenToday,
                                modifier = Modifier.weight(1f)
                            )
                            QuickActionTile(
                                label = "Medications",
                                icon = Icons.Default.Medication,
                                onClick = onOpenMedications,
                                modifier = Modifier.weight(1f)
                            )
                        }
                    }

                    val totalCount = medEntries.size
                    val takenCount = medEntries.count {
                        val st = it.metadata["status"]?.toString()
                        st.equals("taken", ignoreCase = true) ||
                            st.equals("completed", ignoreCase = true)
                    }
                    val adherencePercent = if (totalCount > 0) (takenCount * 100) / totalCount else 100

                    item {
                        AdherenceProgressCard(
                            adherencePercent = adherencePercent,
                            takenCount = takenCount,
                            totalCount = totalCount
                        )
                    }

                    item {
                        SectionHeader(
                            title = "Today's Medications",
                            actionLabel = "See all",
                            onActionClick = onOpenMedications
                        )
                    }

                    if (medEntries.isEmpty()) {
                        item {
                            EmptyState(
                                title = "No medications scheduled",
                                message = "You're all caught up for today."
                            )
                        }
                    } else {
                        items(medEntries.size) { index ->
                            val entry = medEntries[index]
                            val entryStatus = entry.metadata["status"]?.toString()?.lowercase()
                            val status = when (entryStatus) {
                                "taken", "completed" -> DoseStatus.TAKEN
                                "missed", "skipped" -> DoseStatus.MISSED
                                else -> DoseStatus.UPCOMING
                            }
                            MedicationCard(
                                medicineName = entry.title,
                                dosage = entry.description ?: "1 dose",
                                timing = entry.displayTime.ifBlank { "Today" },
                                status = status,
                                onMarkTaken = if (status == DoseStatus.UPCOMING) {
                                    { viewModel.logMedication(entry.id, true) }
                                } else null
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun QuickActionTile(
    label: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Card(
        onClick = onClick,
        modifier = modifier.defaultMinSize(minHeight = CogniSpacing.minTouchTarget),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = CogniColors.CardSurface),
        border = BorderStroke(1.dp, CogniColors.BorderSubtle)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = 14.dp, horizontal = 12.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = CogniColors.PrimaryTeal,
                modifier = Modifier.size(22.dp)
            )
            Spacer(modifier = Modifier.height(6.dp))
            Text(
                text = label,
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.SemiBold,
                color = CogniColors.TextPrimary
            )
        }
    }
}
