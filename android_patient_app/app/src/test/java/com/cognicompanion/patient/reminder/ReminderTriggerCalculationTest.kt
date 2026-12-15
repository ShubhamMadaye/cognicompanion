package com.cognicompanion.patient.reminder

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter

class ReminderTriggerCalculationTest {

    // Test the parsing and computation logic used by ReminderScheduler
    private fun computeNextTriggerTime(timestamp: String, displayTime: String? = null): Long? {
        val zone = ZoneId.systemDefault()
        val now = java.time.LocalDateTime.now(zone)

        // 1. Try ISO date-time
        try {
            val ldt = java.time.LocalDateTime.parse(timestamp, DateTimeFormatter.ISO_DATE_TIME)
            var target = ldt
            if (target.isBefore(now)) {
                target = target.withYear(now.year).withMonth(now.monthValue).withDayOfMonth(now.dayOfMonth)
                if (target.isBefore(now) || target.isEqual(now)) {
                    target = target.plusDays(1)
                }
            }
            return target.atZone(zone).toInstant().toEpochMilli()
        } catch (_: Exception) {}

        // 2. Try ISO offset / instant
        try {
            val instant = java.time.Instant.parse(timestamp)
            val ldt = java.time.LocalDateTime.ofInstant(instant, zone)
            var target = ldt
            if (target.isBefore(now)) {
                target = target.withYear(now.year).withMonth(now.monthValue).withDayOfMonth(now.dayOfMonth)
                if (target.isBefore(now) || target.isEqual(now)) {
                    target = target.plusDays(1)
                }
            }
            return target.atZone(zone).toInstant().toEpochMilli()
        } catch (_: Exception) {}

        // 3. Try "HH:mm" time format
        val timeStr = if (timestamp.contains(":") && timestamp.length <= 8) {
            timestamp
        } else if (!displayTime.isNullOrBlank() && displayTime.contains(":")) {
            displayTime
        } else null

        if (timeStr != null) {
            val cleanTime = timeStr.trim().take(5)
            try {
                val localTime = LocalTime.parse(cleanTime, DateTimeFormatter.ofPattern("HH:mm"))
                var target = java.time.LocalDateTime.of(LocalDate.now(zone), localTime)
                if (target.isBefore(now) || target.isEqual(now)) {
                    target = target.plusDays(1)
                }
                return target.atZone(zone).toInstant().toEpochMilli()
            } catch (_: Exception) {}
        }

        return null
    }

    @Test
    fun futureTime_returnsTimestampInFuture() {
        val now = java.time.LocalDateTime.now()
        val futureTime = now.plusMinutes(15).format(DateTimeFormatter.ofPattern("HH:mm"))

        val triggerMillis = computeNextTriggerTime(futureTime)
        assertNotNull(triggerMillis)
        assertTrue(triggerMillis!! > System.currentTimeMillis())
    }

    @Test
    fun pastTime_rollsOverToNextDay() {
        val now = java.time.LocalDateTime.now()
        val pastTime = now.minusHours(2).format(DateTimeFormatter.ofPattern("HH:mm"))

        val triggerMillis = computeNextTriggerTime(pastTime)
        assertNotNull(triggerMillis)
        // Must be in the future (tomorrow)
        assertTrue(triggerMillis!! > System.currentTimeMillis())
    }

    @Test
    fun isoTimestamp_parsesCorrectly() {
        val now = java.time.LocalDateTime.now()
        val futureIso = now.plusHours(1).format(DateTimeFormatter.ISO_DATE_TIME)

        val triggerMillis = computeNextTriggerTime(futureIso)
        assertNotNull(triggerMillis)
        assertTrue(triggerMillis!! > System.currentTimeMillis())
    }
}
