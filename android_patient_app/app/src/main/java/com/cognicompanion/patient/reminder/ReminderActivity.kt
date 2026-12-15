package com.cognicompanion.patient.reminder

import android.app.KeyguardManager
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.media.RingtoneManager
import android.os.Build
import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Medication
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.cognicompanion.patient.ui.theme.CogniCompanionTheme
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class ReminderActivity : ComponentActivity() {

    private var alarmMediaPlayer: MediaPlayer? = null

    private fun startAlarmRingtone() {
        try {
            val alarmUri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
                ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
                ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
                ?: return
            alarmMediaPlayer = MediaPlayer().apply {
                setAudioAttributes(
                    AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_ALARM)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                )
                setDataSource(this@ReminderActivity, alarmUri)
                isLooping = true
                prepare()
                start()
            }
        } catch (_: Exception) {
        }
    }

    private fun stopAlarmRingtone() {
        try {
            alarmMediaPlayer?.let {
                if (it.isPlaying) it.stop()
                it.release()
            }
        } catch (_: Exception) {
        }
        alarmMediaPlayer = null
    }

    override fun onDestroy() {
        stopAlarmRingtone()
        super.onDestroy()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        startAlarmRingtone()
        enableEdgeToEdge()

        // Turn screen on and show over lock screen
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) {
            setShowWhenLocked(true)
            setTurnScreenOn(true)
            val keyguardManager = getSystemService(Context.KEYGUARD_SERVICE) as KeyguardManager
            keyguardManager.requestDismissKeyguard(this, null)
        } else {
            @Suppress("DEPRECATION")
            window.addFlags(
                WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or
                WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON or
                WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON or
                WindowManager.LayoutParams.FLAG_DISMISS_KEYGUARD
            )
        }

        val medicationId = intent.getStringExtra(ReminderScheduler.EXTRA_MEDICATION_ID) ?: ""
        val scheduleId = intent.getStringExtra(ReminderScheduler.EXTRA_SCHEDULE_ID)
        val requestCode = intent.getIntExtra(
            ReminderScheduler.EXTRA_REQUEST_CODE,
            ReminderScheduler.requestCodeFor(medicationId, scheduleId)
        )
        val title = intent.getStringExtra(ReminderScheduler.EXTRA_TITLE) ?: "Medicine Reminder"
        val description = intent.getStringExtra(ReminderScheduler.EXTRA_DESCRIPTION) ?: ""
        val displayTime = intent.getStringExtra(ReminderScheduler.EXTRA_DISPLAY_TIME) ?: ""

        setContent {
            var showSkipDialog by remember { mutableStateOf(false) }
            var skipReason by remember { mutableStateOf("") }

            fun sendAction(actionName: String, reason: String? = null) {
                val actionIntent = Intent(this, ReminderActionReceiver::class.java).apply {
                    action = actionName
                    putExtra(ReminderScheduler.EXTRA_MEDICATION_ID, medicationId)
                    putExtra(ReminderScheduler.EXTRA_REQUEST_CODE, requestCode)
                    putExtra(ReminderScheduler.EXTRA_TITLE, title)
                    putExtra(ReminderScheduler.EXTRA_DESCRIPTION, description)
                    putExtra(ReminderScheduler.EXTRA_DISPLAY_TIME, displayTime)
                    if (scheduleId != null) putExtra(ReminderScheduler.EXTRA_SCHEDULE_ID, scheduleId)
                    if (!reason.isNullOrBlank()) putExtra(ReminderScheduler.EXTRA_SKIP_REASON, reason)
                }
                sendBroadcast(actionIntent)
                finish()
            }

            CogniCompanionTheme(highContrast = true, textScale = 1.3f) {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = MaterialTheme.colorScheme.background
                ) {
                    ReminderScreenContent(
                        title = title,
                        doseDescription = description,
                        displayTime = displayTime,
                        onTookIt = { sendAction(ReminderActionReceiver.ACTION_TAKEN) },
                        onRemindLater = { sendAction(ReminderActionReceiver.ACTION_SNOOZE) },
                        onSkipDose = { showSkipDialog = true }
                    )

                    if (showSkipDialog) {
                        AlertDialog(
                            onDismissRequest = { showSkipDialog = false },
                            title = { Text("Skip this dose?", fontWeight = FontWeight.Bold) },
                            text = {
                                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Text("Optional reason (e.g., doctor advised or feeling unwell):")
                                    OutlinedTextField(
                                        value = skipReason,
                                        onValueChange = { skipReason = it },
                                        placeholder = { Text("Optional reason") },
                                        singleLine = true
                                    )
                                }
                            },
                            confirmButton = {
                                Button(onClick = { sendAction(ReminderActionReceiver.ACTION_SKIP, skipReason.trim()) }) {
                                    Text("Confirm Skip")
                                }
                            },
                            dismissButton = {
                                TextButton(onClick = { showSkipDialog = false }) { Text("Cancel") }
                            }
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ReminderScreenContent(
    title: String,
    doseDescription: String,
    displayTime: String,
    onTookIt: () -> Unit,
    onRemindLater: () -> Unit,
    onSkipDose: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .navigationBarsPadding()
            .padding(horizontal = 24.dp, vertical = 32.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.SpaceBetween
    ) {
        // Header & Medicine Details
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            modifier = Modifier.fillMaxWidth()
        ) {
            Icon(
                imageVector = Icons.Default.Medication,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(96.dp)
            )

            Spacer(modifier = Modifier.height(24.dp))

            if (displayTime.isNotBlank()) {
                Text(
                    text = displayTime,
                    fontSize = 24.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.primary,
                    textAlign = TextAlign.Center
                )
                Spacer(modifier = Modifier.height(8.dp))
            }

            // Medicine Name in Very Large Text
            Text(
                text = title,
                fontSize = 38.sp,
                lineHeight = 44.sp,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.onBackground,
                textAlign = TextAlign.Center
            )

            if (doseDescription.isNotBlank()) {
                Spacer(modifier = Modifier.height(16.dp))
                // Dose instructions
                Text(
                    text = doseDescription,
                    fontSize = 26.sp,
                    lineHeight = 32.sp,
                    fontWeight = FontWeight.Medium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    textAlign = TextAlign.Center
                )
            }
        }

        // Action Buttons
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(18.dp),
            modifier = Modifier.fillMaxWidth()
        ) {
            // Giant Green "I took it" button
            Button(
                onClick = onTookIt,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(84.dp),
                shape = RoundedCornerShape(20.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = Color(0xFF2E7D32), // High contrast solid accessible green
                    contentColor = Color.White
                )
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.Center
                ) {
                    Icon(
                        imageVector = Icons.Default.Check,
                        contentDescription = null,
                        modifier = Modifier.size(36.dp)
                    )
                    Spacer(modifier = Modifier.width(12.dp))
                    Text(
                        text = "I took it",
                        fontSize = 30.sp,
                        fontWeight = FontWeight.Bold
                    )
                }
            }

            // Smaller "Remind me later" button
            OutlinedButton(
                onClick = onRemindLater,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(58.dp),
                shape = RoundedCornerShape(16.dp),
                colors = ButtonDefaults.outlinedButtonColors(
                    contentColor = MaterialTheme.colorScheme.onSurface
                )
            ) {
                Text(
                    text = "Remind me later (10 min)",
                    fontSize = 20.sp,
                    fontWeight = FontWeight.SemiBold
                )
            }

            TextButton(
                onClick = onSkipDose,
                modifier = Modifier.fillMaxWidth().height(48.dp)
            ) {
                Text(
                    text = "Skip this dose",
                    fontSize = 18.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}
