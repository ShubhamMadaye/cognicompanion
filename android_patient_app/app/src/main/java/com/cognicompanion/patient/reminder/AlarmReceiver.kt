package com.cognicompanion.patient.reminder

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.RingtoneManager
import android.os.Build
import androidx.core.app.NotificationCompat
import com.cognicompanion.patient.MainActivity
import com.cognicompanion.patient.R
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject

@AndroidEntryPoint
class AlarmReceiver : BroadcastReceiver() {

    @Inject
    lateinit var reminderScheduler: ReminderScheduler

    companion object {
        const val CHANNEL_ID = "medicine_reminders"
        const val CHANNEL_NAME = "Medicine reminders"
        const val CHANNEL_DESCRIPTION = "High-priority notifications for scheduled medicine reminders"

        fun createNotificationChannel(context: Context) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                val importance = NotificationManager.IMPORTANCE_HIGH
                val soundUri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
                    ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
                val audioAttributes = AudioAttributes.Builder()
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .setUsage(AudioAttributes.USAGE_ALARM)
                    .build()
                val channel = NotificationChannel(CHANNEL_ID, CHANNEL_NAME, importance).apply {
                    description = CHANNEL_DESCRIPTION
                    enableVibration(true)
                    setShowBadge(true)
                    setSound(soundUri, audioAttributes)
                    lockscreenVisibility = NotificationCompat.VISIBILITY_PUBLIC
                }
                val notificationManager =
                    context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
                notificationManager.createNotificationChannel(channel)
            }
        }
    }

    override fun onReceive(context: Context, intent: Intent) {
        val requestCode = intent.getIntExtra(ReminderScheduler.EXTRA_REQUEST_CODE, 0)
        val medicationId = intent.getStringExtra(ReminderScheduler.EXTRA_MEDICATION_ID) ?: return
        val scheduleId = intent.getStringExtra(ReminderScheduler.EXTRA_SCHEDULE_ID)
        val rawTitle = intent.getStringExtra(ReminderScheduler.EXTRA_TITLE) ?: "Medicine Reminder"
        val rawDescription = intent.getStringExtra(ReminderScheduler.EXTRA_DESCRIPTION) ?: ""
        val displayTime = intent.getStringExtra(ReminderScheduler.EXTRA_DISPLAY_TIME) ?: ""
        val repeatCount = intent.getIntExtra(ReminderScheduler.EXTRA_REPEAT_COUNT, 0)

        val notificationManager =
            context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

        // Ensure notification channel exists
        createNotificationChannel(context)

        // Calm, plain notification text: "Time for your <medicine> (<dose>)"
        val calmTitle = "Medicine Reminder"
        val doseText = if (rawDescription.isNotBlank()) " ($rawDescription)" else ""
        val calmContentText = "Time for your $rawTitle$doseText"

        // 1. Content tap intent -> Open MainActivity
        val openAppIntent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
            putExtra("route", "today")
            putExtra("medication_id", medicationId)
        }
        val contentPendingIntent = PendingIntent.getActivity(
            context,
            requestCode,
            openAppIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        // 2. Full-screen intent for locked screen
        val fullScreenIntent = Intent(context, ReminderActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_NO_USER_ACTION
            putExtra(ReminderScheduler.EXTRA_MEDICATION_ID, medicationId)
            putExtra(ReminderScheduler.EXTRA_REQUEST_CODE, requestCode)
            putExtra(ReminderScheduler.EXTRA_TITLE, rawTitle)
            putExtra(ReminderScheduler.EXTRA_DESCRIPTION, rawDescription)
            putExtra(ReminderScheduler.EXTRA_DISPLAY_TIME, displayTime)
            if (scheduleId != null) putExtra(ReminderScheduler.EXTRA_SCHEDULE_ID, scheduleId)
        }
        val fullScreenPendingIntent = PendingIntent.getActivity(
            context,
            requestCode + 100000,
            fullScreenIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        // 3. Action: "Taken"
        val takenIntent = Intent(context, ReminderActionReceiver::class.java).apply {
            action = ReminderActionReceiver.ACTION_TAKEN
            putExtra(ReminderScheduler.EXTRA_MEDICATION_ID, medicationId)
            putExtra(ReminderScheduler.EXTRA_REQUEST_CODE, requestCode)
            putExtra(ReminderScheduler.EXTRA_TITLE, rawTitle)
            putExtra(ReminderScheduler.EXTRA_DESCRIPTION, rawDescription)
            putExtra(ReminderScheduler.EXTRA_DISPLAY_TIME, displayTime)
            if (scheduleId != null) putExtra(ReminderScheduler.EXTRA_SCHEDULE_ID, scheduleId)
        }
        val takenPendingIntent = PendingIntent.getBroadcast(
            context,
            requestCode + 200000,
            takenIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        // 4. Action: "Snooze 10 min"
        val snoozeIntent = Intent(context, ReminderActionReceiver::class.java).apply {
            action = ReminderActionReceiver.ACTION_SNOOZE
            putExtra(ReminderScheduler.EXTRA_MEDICATION_ID, medicationId)
            putExtra(ReminderScheduler.EXTRA_REQUEST_CODE, requestCode)
            putExtra(ReminderScheduler.EXTRA_TITLE, rawTitle)
            putExtra(ReminderScheduler.EXTRA_DESCRIPTION, rawDescription)
            putExtra(ReminderScheduler.EXTRA_DISPLAY_TIME, displayTime)
            if (scheduleId != null) putExtra(ReminderScheduler.EXTRA_SCHEDULE_ID, scheduleId)
        }
        val snoozePendingIntent = PendingIntent.getBroadcast(
            context,
            requestCode + 300000,
            snoozeIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val notification = NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_launcher)
            .setContentTitle(calmTitle)
            .setContentText(calmContentText)
            .setStyle(NotificationCompat.BigTextStyle().bigText(calmContentText))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_REMINDER)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setAutoCancel(true)
            .setContentIntent(contentPendingIntent)
            .setFullScreenIntent(fullScreenPendingIntent, true)
            .addAction(0, "Taken", takenPendingIntent)
            .addAction(0, "Snooze 10 min", snoozePendingIntent)
            .build()

        notificationManager.notify(requestCode, notification)

        // Repeat every 10 minutes up to 3 times if unacknowledged
        if (repeatCount < 3) {
            val nextRepeatEpoch = System.currentTimeMillis() + 10 * 60 * 1000L
            reminderScheduler.scheduleExactAlarm(
                triggerTimeMillis = nextRepeatEpoch,
                requestCode = requestCode,
                medicationId = medicationId,
                title = rawTitle,
                description = rawDescription,
                displayTime = displayTime,
                repeatCount = repeatCount + 1,
                scheduleId = scheduleId
            )
        }
    }
}
