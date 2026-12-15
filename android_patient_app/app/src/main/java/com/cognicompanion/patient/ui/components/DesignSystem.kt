package com.cognicompanion.patient.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.cognicompanion.patient.ui.theme.CogniColors
import com.cognicompanion.patient.ui.theme.CogniSpacing

enum class DoseStatus(val label: String) {
    TAKEN("Taken"),
    UPCOMING("Upcoming"),
    MISSED("Missed")
}

@Composable
fun PrimaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true
) {
    Button(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = CogniSpacing.minTouchTarget),
        shape = RoundedCornerShape(12.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = CogniColors.PrimaryTeal,
            contentColor = Color.White
        ),
        contentPadding = PaddingValues(horizontal = CogniSpacing.md, vertical = 12.dp)
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold
        )
    }
}

@Composable
fun SecondaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true
) {
    OutlinedButton(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = CogniSpacing.minTouchTarget),
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(1.5.dp, CogniColors.PrimaryTeal),
        colors = ButtonDefaults.outlinedButtonColors(
            contentColor = CogniColors.PrimaryTeal
        ),
        contentPadding = PaddingValues(horizontal = CogniSpacing.md, vertical = 12.dp)
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold
        )
    }
}

@Composable
fun StatusChip(
    status: DoseStatus,
    modifier: Modifier = Modifier
) {
    val (bgColor, textColor) = when (status) {
        DoseStatus.TAKEN -> CogniColors.SoftGreen to CogniColors.PrimaryTeal
        DoseStatus.UPCOMING -> CogniColors.LightBlue to CogniColors.PrimaryTeal
        DoseStatus.MISSED -> Color(0xFFF9E5E5) to CogniColors.Error
    }

    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(8.dp),
        color = bgColor
    ) {
        Text(
            text = status.label,
            color = textColor,
            style = MaterialTheme.typography.labelLarge,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
        )
    }
}

@Composable
fun SectionHeader(
    title: String,
    modifier: Modifier = Modifier,
    actionLabel: String? = null,
    onActionClick: (() -> Unit)? = null
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .padding(vertical = CogniSpacing.xs),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Bold,
            color = CogniColors.TextPrimary
        )
        if (actionLabel != null && onActionClick != null) {
            TextButton(
                onClick = onActionClick,
                modifier = Modifier.defaultMinSize(minHeight = CogniSpacing.minTouchTarget)
            ) {
                Text(
                    text = actionLabel,
                    style = MaterialTheme.typography.labelLarge,
                    color = CogniColors.PrimaryTeal,
                    fontWeight = FontWeight.SemiBold
                )
            }
        }
    }
}

@Composable
fun MedicationCard(
    medicineName: String,
    dosage: String,
    timing: String,
    status: DoseStatus,
    modifier: Modifier = Modifier,
    onMarkTaken: (() -> Unit)? = null
) {
    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = CogniColors.CardSurface),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
        border = BorderStroke(1.dp, CogniColors.BorderSubtle)
    ) {
        Column(modifier = Modifier.padding(CogniSpacing.md)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = medicineName,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = CogniColors.TextPrimary,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis
                    )
                    Spacer(modifier = Modifier.height(CogniSpacing.xs))
                    Text(
                        text = "$dosage • $timing",
                        style = MaterialTheme.typography.bodyMedium,
                        color = CogniColors.TextSecondary
                    )
                }
                Spacer(modifier = Modifier.width(CogniSpacing.sm))
                StatusChip(status = status)
            }

            if (status == DoseStatus.UPCOMING && onMarkTaken != null) {
                Spacer(modifier = Modifier.height(CogniSpacing.md))
                PrimaryButton(
                    text = "Mark as Taken",
                    onClick = onMarkTaken
                )
            }
        }
    }
}

@Composable
fun AdherenceProgressCard(
    adherencePercent: Int,
    takenCount: Int,
    totalCount: Int,
    modifier: Modifier = Modifier
) {
    val clampedPercent = adherencePercent.coerceIn(0, 100)
    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = CogniColors.SoftGreen),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
        border = BorderStroke(1.dp, CogniColors.BorderSubtle)
    ) {
        Column(modifier = Modifier.padding(CogniSpacing.md)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Today's Adherence",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                    color = CogniColors.TextPrimary
                )
                Text(
                    text = "$clampedPercent%",
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold,
                    color = CogniColors.PrimaryTeal
                )
            }
            Spacer(modifier = Modifier.height(CogniSpacing.sm))
            LinearProgressIndicator(
                progress = { clampedPercent / 100f },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(10.dp)
                    .clip(RoundedCornerShape(5.dp)),
                color = CogniColors.PrimaryTeal,
                trackColor = Color.White
            )
            Spacer(modifier = Modifier.height(CogniSpacing.sm))
            Text(
                text = "$takenCount of $totalCount doses taken today",
                style = MaterialTheme.typography.bodyMedium,
                color = CogniColors.TextSecondary
            )
        }
    }
}

@Composable
fun ReminderCard(
    title: String,
    timeLabel: String,
    instructions: String,
    isMissed: Boolean = false,
    modifier: Modifier = Modifier,
    onConfirm: () -> Unit,
    onSnooze: (() -> Unit)? = null
) {
    val containerColor = if (isMissed) Color(0xFFFDF3F3) else CogniColors.LightBlue
    val borderColor = if (isMissed) CogniColors.Error else CogniColors.PrimaryTeal

    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = containerColor),
        border = BorderStroke(1.5.dp, borderColor)
    ) {
        Column(modifier = Modifier.padding(CogniSpacing.md)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = timeLabel,
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = FontWeight.Bold,
                    color = if (isMissed) CogniColors.Error else CogniColors.PrimaryTeal
                )
                StatusChip(status = if (isMissed) DoseStatus.MISSED else DoseStatus.UPCOMING)
            }
            Spacer(modifier = Modifier.height(CogniSpacing.sm))
            Text(
                text = title,
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold,
                color = CogniColors.TextPrimary
            )
            Spacer(modifier = Modifier.height(CogniSpacing.xs))
            Text(
                text = instructions,
                style = MaterialTheme.typography.bodyLarge,
                color = CogniColors.TextSecondary
            )
            Spacer(modifier = Modifier.height(CogniSpacing.md))
            PrimaryButton(
                text = "Confirm Taken",
                onClick = onConfirm
            )
            if (onSnooze != null) {
                Spacer(modifier = Modifier.height(CogniSpacing.sm))
                SecondaryButton(
                    text = "Remind in 15 min",
                    onClick = onSnooze
                )
            }
        }
    }
}

@Composable
fun PatientProfileCard(
    name: String,
    subtitle: String,
    caregiverName: String? = null,
    modifier: Modifier = Modifier
) {
    val initials = name.trim()
        .split(" ")
        .filter { it.isNotEmpty() }
        .take(2)
        .joinToString("") { it.first().uppercaseChar().toString() }
        .ifEmpty { "P" }

    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = CogniColors.CardSurface),
        border = BorderStroke(1.dp, CogniColors.BorderSubtle)
    ) {
        Row(
            modifier = Modifier.padding(CogniSpacing.md),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(56.dp)
                    .clip(CircleShape)
                    .background(CogniColors.LightBlue),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = initials,
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold,
                    color = CogniColors.PrimaryTeal
                )
            }
            Spacer(modifier = Modifier.width(CogniSpacing.md))
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = name,
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold,
                    color = CogniColors.TextPrimary
                )
                Spacer(modifier = Modifier.height(2.dp))
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodyMedium,
                    color = CogniColors.TextSecondary
                )
                if (!caregiverName.isNullOrBlank()) {
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "Caregiver: $caregiverName",
                        style = MaterialTheme.typography.labelLarge,
                        color = CogniColors.PrimaryTeal
                    )
                }
            }
        }
    }
}

@Composable
fun EmptyState(
    title: String,
    message: String,
    modifier: Modifier = Modifier,
    actionLabel: String? = null,
    onAction: (() -> Unit)? = null
) {
    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = CogniColors.Ivory),
        border = BorderStroke(1.dp, CogniColors.BorderSubtle)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(CogniSpacing.lg),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold,
                color = CogniColors.TextPrimary,
                textAlign = TextAlign.Center
            )
            Spacer(modifier = Modifier.height(CogniSpacing.xs))
            Text(
                text = message,
                style = MaterialTheme.typography.bodyMedium,
                color = CogniColors.TextSecondary,
                textAlign = TextAlign.Center
            )
            if (actionLabel != null && onAction != null) {
                Spacer(modifier = Modifier.height(CogniSpacing.md))
                SecondaryButton(text = actionLabel, onClick = onAction)
            }
        }
    }
}

@Composable
fun LoadingState(
    modifier: Modifier = Modifier,
    itemCount: Int = 3
) {
    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(CogniSpacing.md)
    ) {
        repeat(itemCount) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(containerColor = CogniColors.CardSurface),
                border = BorderStroke(1.dp, CogniColors.BorderSubtle)
            ) {
                Column(modifier = Modifier.padding(CogniSpacing.md)) {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth(0.6f)
                            .height(20.dp)
                            .clip(RoundedCornerShape(6.dp))
                            .background(CogniColors.LightBlue)
                    )
                    Spacer(modifier = Modifier.height(CogniSpacing.sm))
                    Box(
                        modifier = Modifier
                            .fillMaxWidth(0.4f)
                            .height(14.dp)
                            .clip(RoundedCornerShape(6.dp))
                            .background(CogniColors.SoftGreen)
                    )
                }
            }
        }
    }
}

@Composable
fun WeekDayStrip(
    days: List<Pair<String, String>>,
    selectedIndex: Int,
    onSelectDay: (Int) -> Unit,
    modifier: Modifier = Modifier
) {
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        days.forEachIndexed { index, (dateNum, dayName) ->
            val isSelected = index == selectedIndex
            Surface(
                onClick = { onSelectDay(index) },
                modifier = Modifier
                    .defaultMinSize(minWidth = 44.dp, minHeight = CogniSpacing.minTouchTarget),
                shape = RoundedCornerShape(24.dp),
                color = if (isSelected) CogniColors.LightBlue else Color.Transparent
            ) {
                Column(
                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp),
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Text(
                        text = dateNum,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                        color = if (isSelected) CogniColors.PrimaryTeal else CogniColors.TextPrimary
                    )
                    Spacer(modifier = Modifier.height(2.dp))
                    Text(
                        text = dayName,
                        style = MaterialTheme.typography.labelMedium,
                        color = if (isSelected) CogniColors.PrimaryTeal else CogniColors.TextSecondary
                    )
                }
            }
        }
    }
}

@Composable
fun CompactMedicationTile(
    medicineName: String,
    dosage: String,
    timeLabel: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Card(
        onClick = onClick,
        modifier = modifier,
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(containerColor = CogniColors.LightBlue),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp)
    ) {
        Column(modifier = Modifier.padding(CogniSpacing.md)) {
            Text(
                text = medicineName,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold,
                color = CogniColors.TextPrimary,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = dosage,
                style = MaterialTheme.typography.bodySmall,
                color = CogniColors.TextSecondary,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
            Spacer(modifier = Modifier.height(CogniSpacing.md))
            Surface(
                shape = RoundedCornerShape(12.dp),
                color = Color.White
            ) {
                Text(
                    text = timeLabel,
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = CogniColors.PrimaryTeal,
                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp)
                )
            }
        }
    }
}

@Composable
fun StreakStatCard(
    value: String,
    label: String,
    modifier: Modifier = Modifier
) {
    Card(
        modifier = modifier,
        shape = RoundedCornerShape(18.dp),
        colors = CardDefaults.cardColors(containerColor = CogniColors.CardSurface),
        border = BorderStroke(1.dp, CogniColors.BorderSubtle)
    ) {
        Column(modifier = Modifier.padding(CogniSpacing.md)) {
            Text(
                text = value,
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold,
                color = CogniColors.PrimaryTeal
            )
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = label,
                style = MaterialTheme.typography.bodySmall,
                color = CogniColors.TextSecondary
            )
        }
    }
}

data class NavBarItem(
    val route: String,
    val label: String,
    val icon: androidx.compose.ui.graphics.vector.ImageVector
)

@Composable
fun FloatingBottomNavBar(
    items: List<NavBarItem>,
    currentRoute: String?,
    onSelect: (NavBarItem) -> Unit,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier
            .fillMaxWidth()
            .padding(horizontal = CogniSpacing.lg, vertical = CogniSpacing.md),
        shape = RoundedCornerShape(32.dp),
        color = CogniColors.CardSurface,
        shadowElevation = 6.dp,
        border = BorderStroke(1.dp, CogniColors.BorderSubtle)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = CogniSpacing.sm, vertical = 6.dp),
            horizontalArrangement = Arrangement.SpaceEvenly,
            verticalAlignment = Alignment.CenterVertically
        ) {
            items.forEach { item ->
                val isSelected = currentRoute == item.route
                Surface(
                    onClick = { onSelect(item) },
                    modifier = Modifier.defaultMinSize(
                        minWidth = CogniSpacing.minTouchTarget,
                        minHeight = CogniSpacing.minTouchTarget
                    ),
                    shape = CircleShape,
                    color = if (isSelected) CogniColors.PrimaryTeal else CogniColors.LightBlue
                ) {
                    Box(
                        modifier = Modifier.padding(12.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        androidx.compose.material3.Icon(
                            imageVector = item.icon,
                            contentDescription = item.label,
                            tint = if (isSelected) Color.White else CogniColors.PrimaryTeal,
                            modifier = Modifier.size(22.dp)
                        )
                    }
                }
            }
        }
    }
}
