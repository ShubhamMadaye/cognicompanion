package com.cognicompanion.patient.reminder

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import android.provider.Settings
import com.cognicompanion.patient.data.local.TimelineCacheDao
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.DateTimeParseException
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class ReminderScheduler @Inject constructor(
    @ApplicationContext private val context: Context,
    private val timelineCacheDao: TimelineCacheDao
) {
    private val alarmManager = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager

    companion object {
        const val EXTRA_MEDICATION_ID = "extra_medication_id"
        const val EXTRA_TITLE = "extra_title"
        const val EXTRA_DESCRIPTION = "extra_description"
        const val EXTRA_DISPLAY_TIME = "extra_display_time"
        const val EXTRA_REQUEST_CODE = "extra_request_code"
        const val EXTRA_REPEAT_COUNT = "extra_repeat_count"
        const val EXTRA_SCHEDULE_ID = "extra_schedule_id"
        const val EXTRA_SKIP_REASON = "extra_skip_reason"

        fun requestCodeFor(medicationId: String, scheduleId: String? = null): Int =
            ("$medicationId:${scheduleId ?: "default"}").hashCode() and 0x7FFFFFFF

        fun getAlarmPendingIntent(
            context: Context,
            requestCode: Int,
            medicationId: String,
            title: String,
            description: String,
            displayTime: String,
            repeatCount: Int = 0,
            scheduleId: String? = null
        ): PendingIntent {
            val intent = Intent(context, AlarmReceiver::class.java).apply {
                action = "com.cognicompanion.patient.ACTION_MEDICINE_REMINDER"
                putExtra(EXTRA_REQUEST_CODE, requestCode)
                putExtra(EXTRA_MEDICATION_ID, medicationId)
                putExtra(EXTRA_TITLE, title)
                putExtra(EXTRA_DESCRIPTION, description)
                putExtra(EXTRA_DISPLAY_TIME, displayTime)
                putExtra(EXTRA_REPEAT_COUNT, repeatCount)
                if (scheduleId != null) putExtra(EXTRA_SCHEDULE_ID, scheduleId)
            }
            return PendingIntent.getBroadcast(
                context,
                requestCode,
                intent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
        }
    }

    fun canScheduleExactAlarms(): Boolean {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            alarmManager.canScheduleExactAlarms()
        } else {
            true
        }
    }

    fun createExactAlarmSettingIntent(): Intent {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM).apply {
                data = android.net.Uri.parse("package:${context.packageName}")
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
        } else {
            Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS).apply {
                data = android.net.Uri.parse("package:${context.packageName}")
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
        }
    }

    suspend fun rescheduleAll() = withContext(Dispatchers.IO) {
        if (!canScheduleExactAlarms()) {
            return@withContext
        }

        val entries = timelineCacheDao.getTimeline()
        val medEntries = entries.filter { it.kind.equals("medication", ignoreCase = true) }

        for (entry in medEntries) {
            if (entry.metadataJson.contains("\"taken\":true")) continue
            val scheduleId = Regex("\"schedule_id\":\"([^\"]+)\"")
                .find(entry.metadataJson)?.groupValues?.getOrNull(1)
            val triggerEpochMillis = computeNextTriggerTime(entry.timestamp, entry.displayTime)
            if (triggerEpochMillis != null && triggerEpochMillis > System.currentTimeMillis()) {
                val requestCode = requestCodeFor(entry.id, scheduleId)
                scheduleExactAlarm(
                    triggerTimeMillis = triggerEpochMillis,
                    requestCode = requestCode,
                    medicationId = entry.id,
                    title = entry.title,
                    description = entry.description ?: "",
                    displayTime = entry.displayTime,
                    repeatCount = 0,
                    scheduleId = scheduleId
                )
            }
        }
    }

    fun scheduleExactAlarm(
        triggerTimeMillis: Long,
        requestCode: Int,
        medicationId: String,
        title: String,
        description: String,
        displayTime: String,
        repeatCount: Int = 0,
        scheduleId: String? = null
    ) {
        if (!canScheduleExactAlarms()) {
            return
        }

        val pendingIntent = getAlarmPendingIntent(
            context = context,
            requestCode = requestCode,
            medicationId = medicationId,
            title = title,
            description = description,
            displayTime = displayTime,
            repeatCount = repeatCount,
            scheduleId = scheduleId
        )

        try {
            alarmManager.setExactAndAllowWhileIdle(
                AlarmManager.RTC_WAKEUP,
                triggerTimeMillis,
                pendingIntent
            )
        } catch (_: SecurityException) {
            // In case permission was revoked
        }
    }

    fun cancelAlarm(requestCode: Int, medicationId: String) {
        val pendingIntent = getAlarmPendingIntent(
            context = context,
            requestCode = requestCode,
            medicationId = medicationId,
            title = "",
            description = "",
            displayTime = ""
        )
        alarmManager.cancel(pendingIntent)
    }

    fun computeNextTriggerTime(timestamp: String, displayTime: String? = null): Long? {
        val zone = ZoneId.systemDefault()
        val now = LocalDateTime.now(zone)

        try {
            val ldt = LocalDateTime.parse(timestamp, DateTimeFormatter.ISO_DATE_TIME)
            var target = ldt
            if (target.isBefore(now)) {
                target = target.withYear(now.year).withMonth(now.monthValue).withDayOfMonth(now.dayOfMonth)
                if (target.isBefore(now) || target.isEqual(now)) {
                    target = target.plusDays(1)
                }
            }
            return target.atZone(zone).toInstant().toEpochMilli()
        } catch (_: DateTimeParseException) {}

        try {
            val instant = java.time.Instant.parse(timestamp)
            val ldt = LocalDateTime.ofInstant(instant, zone)
            var target = ldt
            if (target.isBefore(now)) {
                target = target.withYear(now.year).withMonth(now.monthValue).withDayOfMonth(now.dayOfMonth)
                if (target.isBefore(now) || target.isEqual(now)) {
                    target = target.plusDays(1)
                }
            }
            return target.atZone(zone).toInstant().toEpochMilli()
        } catch (_: DateTimeParseException) {}

        val timeStr = if (timestamp.contains(":") && timestamp.length <= 8) {
            timestamp
        } else if (!displayTime.isNullOrBlank() && displayTime.contains(":")) {
            displayTime
        } else null

        if (timeStr != null) {
            val cleanTime = timeStr.trim().take(5)
            try {
                val localTime = LocalTime.parse(cleanTime, DateTimeFormatter.ofPattern("HH:mm"))
                var target = LocalDateTime.of(LocalDate.now(zone), localTime)
                if (target.isBefore(now) || target.isEqual(now)) {
                    target = target.plusDays(1)
                }
                return target.atZone(zone).toInstant().toEpochMilli()
            } catch (_: DateTimeParseException) {}
        }

        return null
    }
}
