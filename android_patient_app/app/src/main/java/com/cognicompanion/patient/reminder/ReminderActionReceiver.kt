package com.cognicompanion.patient.reminder

import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.cognicompanion.patient.data.repository.PatientRepository
import dagger.hilt.android.AndroidEntryPoint
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import javax.inject.Inject

@AndroidEntryPoint
class ReminderActionReceiver : BroadcastReceiver() {

    @Inject
    lateinit var patientRepository: PatientRepository

    @Inject
    lateinit var reminderScheduler: ReminderScheduler

    companion object {
        const val ACTION_TAKEN = "com.cognicompanion.patient.ACTION_REMINDER_TAKEN"
        const val ACTION_SNOOZE = "com.cognicompanion.patient.ACTION_REMINDER_SNOOZE"
        const val ACTION_SKIP = "com.cognicompanion.patient.ACTION_REMINDER_SKIP"
    }

    override fun onReceive(context: Context, intent: Intent) {
        val medicationId = intent.getStringExtra(ReminderScheduler.EXTRA_MEDICATION_ID) ?: return
        val scheduleId = intent.getStringExtra(ReminderScheduler.EXTRA_SCHEDULE_ID)
        val requestCode = intent.getIntExtra(
            ReminderScheduler.EXTRA_REQUEST_CODE,
            ReminderScheduler.requestCodeFor(medicationId, scheduleId)
        )
        val title = intent.getStringExtra(ReminderScheduler.EXTRA_TITLE) ?: "Medicine Reminder"
        val description = intent.getStringExtra(ReminderScheduler.EXTRA_DESCRIPTION) ?: ""
        val displayTime = intent.getStringExtra(ReminderScheduler.EXTRA_DISPLAY_TIME) ?: ""
        val skipReason = intent.getStringExtra(ReminderScheduler.EXTRA_SKIP_REASON)

        // Dismiss current notification
        val notificationManager =
            context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        notificationManager.cancel(requestCode)

        when (intent.action) {
            ACTION_TAKEN, ACTION_SKIP -> {
                val isTaken = intent.action == ACTION_TAKEN
                val eventType = if (isTaken) "taken" else "skipped"

                // 1. Cancel any pending repeats / snoozes for this dose
                reminderScheduler.cancelAlarm(requestCode, medicationId)

                // 2. Schedule tomorrow's dose at regular time (+24h)
                val nextDailyTrigger = System.currentTimeMillis() + 24 * 60 * 60 * 1000L
                reminderScheduler.scheduleExactAlarm(
                    triggerTimeMillis = nextDailyTrigger,
                    requestCode = requestCode,
                    medicationId = medicationId,
                    title = title,
                    description = description,
                    displayTime = displayTime,
                    repeatCount = 0,
                    scheduleId = scheduleId
                )

                // 3. Log event in background (updates cache + queues to Room outbox if offline)
                val pendingResult = goAsync()
                CoroutineScope(Dispatchers.IO).launch {
                    try {
                        val today = LocalDate.now().format(DateTimeFormatter.ISO_DATE)
                        patientRepository.logMedication(
                            medicationId = medicationId,
                            taken = isTaken,
                            date = today,
                            scheduleId = scheduleId,
                            eventType = eventType,
                            skipReason = skipReason
                        )
                    } finally {
                        pendingResult.finish()
                    }
                }
            }

            ACTION_SNOOZE -> {
                // Cancel active alarm/repeat, schedule for +10 minutes (snoozed != taken)
                reminderScheduler.cancelAlarm(requestCode, medicationId)
                val snoozeTimeMillis = System.currentTimeMillis() + 10 * 60 * 1000L
                reminderScheduler.scheduleExactAlarm(
                    triggerTimeMillis = snoozeTimeMillis,
                    requestCode = requestCode,
                    medicationId = medicationId,
                    title = title,
                    description = description,
                    displayTime = displayTime,
                    repeatCount = 0,
                    scheduleId = scheduleId
                )
            }
        }
    }
}
