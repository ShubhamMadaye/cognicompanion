package com.cognicompanion.patient.data.model

import androidx.room.Entity
import androidx.room.PrimaryKey
import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass

// ─────────────────────────────────────────────────────────────────────────────
// Auth
// ─────────────────────────────────────────────────────────────────────────────

@JsonClass(generateAdapter = true)
data class LoginRequest(
    val email: String,
    val password: String
)

@JsonClass(generateAdapter = true)
data class RefreshRequest(
    @Json(name = "refresh_token") val refreshToken: String
)

@JsonClass(generateAdapter = true)
data class AccessTokenResponse(
    @Json(name = "access_token") val accessToken: String
)

@JsonClass(generateAdapter = true)
data class TokenResponse(
    @Json(name = "access_token") val accessToken: String,
    @Json(name = "refresh_token") val refreshToken: String,
    val user: UserResponse
)

@JsonClass(generateAdapter = true)
data class UserResponse(
    val id: String,
    val email: String,
    @Json(name = "full_name") val fullName: String,
    val role: String,
    @Json(name = "is_active") val isActive: Boolean,
    @Json(name = "created_at") val createdAt: String
)

// ─────────────────────────────────────────────────────────────────────────────
// Patient
// ─────────────────────────────────────────────────────────────────────────────

@JsonClass(generateAdapter = true)
data class PatientResponse(
    val id: String,
    @Json(name = "user_id") val userId: String,
    @Json(name = "date_of_birth") val dateOfBirth: String?,
    @Json(name = "preferred_language") val preferredLanguage: String,
    @Json(name = "profile_photo_url") val profilePhotoUrl: String?,
    @Json(name = "emergency_contact_name") val emergencyContactName: String?,
    @Json(name = "emergency_contact_phone") val emergencyContactPhone: String?,
    @Json(name = "created_at") val createdAt: String,
    val user: UserResponse
)

// ─────────────────────────────────────────────────────────────────────────────
// Dashboard
// ─────────────────────────────────────────────────────────────────────────────

@JsonClass(generateAdapter = true)
data class DashboardSummaryResponse(
    val patient: PatientResponse,
    val today: TodaySummary,
    val cognitive: CognitiveSummary,
    val memory: MemorySummary,
    val attention: AttentionSummary
)

@JsonClass(generateAdapter = true)
data class TodaySummary(
    @Json(name = "total_medications") val totalMedications: Int = 0,
    @Json(name = "taken_medications") val takenMedications: Int = 0,
    @Json(name = "pending_medications") val pendingMedications: Int = 0,
    @Json(name = "total_routines") val totalRoutines: Int = 0,
    @Json(name = "completed_routines") val completedRoutines: Int = 0,
    @Json(name = "total_events") val totalEvents: Int = 0
)

@JsonClass(generateAdapter = true)
data class CognitiveSummary(
    val status: String,
    @Json(name = "cpi_score") val cpiScore: Double?,
    @Json(name = "cpi_delta") val cpiDelta: Double?,
    @Json(name = "games_completed_today") val gamesCompletedToday: Int = 0,
    val disclaimer: String
)

@JsonClass(generateAdapter = true)
data class MemorySummary(
    @Json(name = "total_memories") val totalMemories: Int = 0,
    @Json(name = "total_people") val totalPeople: Int = 0,
    @Json(name = "latest_memory_title") val latestMemoryTitle: String?,
    @Json(name = "latest_memory_date") val latestMemoryDate: String?
)

@JsonClass(generateAdapter = true)
data class AttentionSummary(
    @Json(name = "pending_medication_names") val pendingMedicationNames: List<String> = emptyList(),
    @Json(name = "missed_medications") val missedMedications: Int = 0,
    val alerts: List<String> = emptyList()
)

// ─────────────────────────────────────────────────────────────────────────────
// Timeline
// ─────────────────────────────────────────────────────────────────────────────

@JsonClass(generateAdapter = true)
data class TimelineEntry(
    val kind: String,       // "routine" | "medication" | "event" | "memory"
    val id: String,
    val title: String,
    val description: String?,
    @Json(name = "icon_emoji") val iconEmoji: String?,
    val timestamp: String,
    @Json(name = "display_time") val displayTime: String,
    val metadata: Map<String, Any?> = emptyMap()
)

@JsonClass(generateAdapter = true)
data class LogMedicationRequest(
    @Json(name = "log_date") val logDate: String,
    val taken: Boolean,
    @Json(name = "schedule_id") val scheduleId: String? = null,
    @Json(name = "client_event_id") val clientEventId: String? = null,
    @Json(name = "event_type") val eventType: String? = null,
    @Json(name = "skip_reason") val skipReason: String? = null,
    @Json(name = "event_source") val eventSource: String? = "android_app"
)

// ─────────────────────────────────────────────────────────────────────────────
// Geriatric Medication Catalogue, Schedules, Safety & Adverse Events
// ─────────────────────────────────────────────────────────────────────────────

@JsonClass(generateAdapter = true)
data class MedicineSourceDto(
    val id: String,
    @Json(name = "source_code") val sourceCode: String,
    val title: String,
    val publisher: String,
    @Json(name = "source_url") val sourceUrl: String? = null
)

@JsonClass(generateAdapter = true)
data class MedicineCatalogItemDto(
    val id: String,
    @Json(name = "generic_name") val genericName: String,
    @Json(name = "normalized_ingredients") val normalizedIngredients: List<String> = emptyList(),
    @Json(name = "clinical_area") val clinicalArea: String,
    @Json(name = "therapeutic_class") val therapeuticClass: String,
    @Json(name = "general_info") val generalInfo: String? = null,
    @Json(name = "source_verified") val sourceVerified: Boolean = false,
    @Json(name = "review_status") val reviewStatus: String = "unreviewed",
    val source: MedicineSourceDto? = null
)

@JsonClass(generateAdapter = true)
data class MedicineCatalogPageDto(
    val items: List<MedicineCatalogItemDto> = emptyList(),
    val total: Int = 0,
    val limit: Int = 25,
    val offset: Int = 0
)

@JsonClass(generateAdapter = true)
data class MedicationScheduleCreateDto(
    @Json(name = "scheduled_time") val scheduledTime: String,
    @Json(name = "dose_amount") val doseAmount: String? = null,
    @Json(name = "days_of_week") val daysOfWeek: Int = 127,
    @Json(name = "timing_label") val timingLabel: String = "SPECIFIC_TIME"
)

@JsonClass(generateAdapter = true)
data class MedicationScheduleDto(
    val id: String,
    @Json(name = "medication_id") val medicationId: String,
    @Json(name = "scheduled_time") val scheduledTime: String,
    @Json(name = "dose_amount") val doseAmount: String? = null,
    @Json(name = "days_of_week") val daysOfWeek: Int = 127,
    @Json(name = "timing_label") val timingLabel: String = "SPECIFIC_TIME"
)

@JsonClass(generateAdapter = true)
data class CreateMedicationRequestDto(
    val name: String,
    val dosage: String? = null,
    val frequency: String = "ONCE_DAILY",
    val timing: String = "SPECIFIC_TIME",
    @Json(name = "scheduled_time") val scheduledTime: String? = null,
    val instructions: String? = null,
    @Json(name = "catalog_id") val catalogId: String? = null,
    @Json(name = "entry_provenance") val entryProvenance: String = "user_entered",
    @Json(name = "medication_type") val medicationType: String = "prescribed",
    @Json(name = "is_prn") val isPrn: Boolean = false,
    val schedules: List<MedicationScheduleCreateDto>? = null
)

@JsonClass(generateAdapter = true)
data class MedicationDto(
    val id: String,
    @Json(name = "patient_id") val patientId: String,
    @Json(name = "catalog_id") val catalogId: String? = null,
    val name: String,
    val dosage: String? = null,
    val frequency: String,
    val timing: String,
    @Json(name = "scheduled_time") val scheduledTime: String? = null,
    val instructions: String? = null,
    @Json(name = "entry_provenance") val entryProvenance: String = "user_entered",
    @Json(name = "verification_status") val verificationStatus: String = "unverified",
    @Json(name = "medication_type") val medicationType: String = "prescribed",
    @Json(name = "is_prn") val isPrn: Boolean = false,
    val schedules: List<MedicationScheduleDto> = emptyList()
)

@JsonClass(generateAdapter = true)
data class SafetyEvidenceDto(
    @Json(name = "source_title") val sourceTitle: String,
    @Json(name = "source_url") val sourceUrl: String? = null,
    @Json(name = "rule_version") val ruleVersion: String = "1.0",
    @Json(name = "source_verified") val sourceVerified: Boolean = false,
    @Json(name = "review_status") val reviewStatus: String = "unreviewed"
)

@JsonClass(generateAdapter = true)
data class MedicationAlertDto(
    val id: String? = null,
    @Json(name = "rule_code") val ruleCode: String,
    val category: String,
    val severity: String,
    val message: String,
    @Json(name = "medicine_ids") val medicineIds: List<String> = emptyList(),
    val evidence: SafetyEvidenceDto,
    val action: String,
    val status: String = "open"
)

@JsonClass(generateAdapter = true)
data class MedicationSafetyResponseDto(
    @Json(name = "patient_id") val patientId: String,
    @Json(name = "checked_at") val checkedAt: String,
    val alerts: List<MedicationAlertDto> = emptyList(),
    val disclaimer: String
)

@JsonClass(generateAdapter = true)
data class AdverseEventRequestDto(
    @Json(name = "medication_ids") val medicationIds: List<String> = emptyList(),
    val symptoms: String,
    @Json(name = "onset_at") val onsetAt: String? = null,
    val severity: String = "mild",
    @Json(name = "recent_med_change") val recentMedChange: Boolean = false
)

@JsonClass(generateAdapter = true)
data class AdverseEventResponseDto(
    val id: String,
    @Json(name = "patient_id") val patientId: String,
    @Json(name = "medication_ids") val medicationIds: List<String> = emptyList(),
    val symptoms: String,
    @Json(name = "onset_at") val onsetAt: String? = null,
    @Json(name = "reported_at") val reportedAt: String,
    @Json(name = "escalation_status") val escalationStatus: String,
    val severity: String = "mild",
    @Json(name = "recent_med_change") val recentMedChange: Boolean = false
)

// ─────────────────────────────────────────────────────────────────────────────
// Doctor Connect, Consent & Appointments
// ─────────────────────────────────────────────────────────────────────────────

@JsonClass(generateAdapter = true)
data class DoctorProfileDto(
    val id: String,
    @Json(name = "user_id") val userId: String,
    @Json(name = "full_name") val fullName: String,
    val qualifications: String? = null,
    val speciality: String,
    @Json(name = "clinic_name") val clinicName: String? = null,
    val city: String? = null,
    @Json(name = "verification_status") val verificationStatus: String
)

@JsonClass(generateAdapter = true)
data class DoctorConnectionDto(
    val id: String,
    @Json(name = "patient_id") val patientId: String,
    @Json(name = "doctor_profile_id") val doctorProfileId: String? = null,
    @Json(name = "invited_doctor_name") val invitedDoctorName: String? = null,
    val status: String,
    @Json(name = "doctor_profile") val doctorProfile: DoctorProfileDto? = null
)

@JsonClass(generateAdapter = true)
data class CreateConnectionRequestDto(
    @Json(name = "doctor_profile_id") val doctorProfileId: String
)

@JsonClass(generateAdapter = true)
data class InviteDoctorRequestDto(
    @Json(name = "doctor_name") val doctorName: String,
    @Json(name = "doctor_phone") val doctorPhone: String? = null
)

@JsonClass(generateAdapter = true)
data class ConsentRecordDto(
    val id: String,
    @Json(name = "recipient_user_id") val recipientUserId: String,
    @Json(name = "recipient_type") val recipientType: String,
    val scope: String,
    @Json(name = "revoked_at") val revokedAt: String? = null
)

@JsonClass(generateAdapter = true)
data class GrantConsentRequestDto(
    @Json(name = "recipient_user_id") val recipientUserId: String,
    @Json(name = "recipient_type") val recipientType: String = "doctor",
    val scopes: List<String>
)

@JsonClass(generateAdapter = true)
data class AppointmentDto(
    val id: String,
    @Json(name = "patient_id") val patientId: String,
    @Json(name = "doctor_profile_id") val doctorProfileId: String,
    @Json(name = "requested_datetime") val requestedDatetime: String,
    val reason: String? = null,
    val status: String,
    @Json(name = "doctor_profile") val doctorProfile: DoctorProfileDto? = null
)

@JsonClass(generateAdapter = true)
data class CreateAppointmentRequestDto(
    @Json(name = "doctor_profile_id") val doctorProfileId: String,
    @Json(name = "requested_datetime") val requestedDatetime: String,
    val reason: String? = null
)

// ─────────────────────────────────────────────────────────────────────────────
// Memories
// ─────────────────────────────────────────────────────────────────────────────

@JsonClass(generateAdapter = true)
data class MemoryListItem(
    val id: String,
    @Json(name = "patient_id") val patientId: String,
    @Json(name = "memory_type") val memoryType: String,
    val title: String,
    @Json(name = "event_date") val eventDate: String,
    @Json(name = "is_significant") val isSignificant: Boolean,
    val location: String?,
    @Json(name = "media_count") val mediaCount: Int = 0,
    @Json(name = "created_at") val createdAt: String
)

@JsonClass(generateAdapter = true)
data class PersonResponse(
    val id: String,
    @Json(name = "patient_id") val patientId: String,
    val name: String,
    val relationship: String?,
    val description: String?,
    @Json(name = "photo_url") val photoUrl: String?,
    @Json(name = "is_active") val isActive: Boolean,
    @Json(name = "created_at") val createdAt: String
)

// ─────────────────────────────────────────────────────────────────────────────
// Voice / Assistant
// ─────────────────────────────────────────────────────────────────────────────

@JsonClass(generateAdapter = true)
data class AskAssistantRequest(
    val query: String,
    @Json(name = "conversation_id") val conversationId: String? = null,
    @Json(name = "language_code") val languageCode: String = "en-IN",
    @Json(name = "image_base64") val imageBase64: String? = null
)

@JsonClass(generateAdapter = true)
data class ConfidenceInfo(
    val score: Double,
    val level: String
)

@JsonClass(generateAdapter = true)
data class GroundedSource(
    @Json(name = "source_type") val sourceType: String,
    val id: String,
    val title: String,
    val summary: String?,
    val date: String?
)

@JsonClass(generateAdapter = true)
data class AskAssistantResponse(
    @Json(name = "conversation_id") val conversationId: String,
    val answer: String,
    val reply: String,
    val intent: String,
    val confidence: Double,
    @Json(name = "confidence_info") val confidenceInfo: ConfidenceInfo,
    val sources: List<GroundedSource> = emptyList(),
    val grounded: Boolean = true,
    @Json(name = "audio_base64") val audioBase64: String?,
    @Json(name = "created_at") val createdAt: String
)

@JsonClass(generateAdapter = true)
data class VoiceConverseResponse(
    @Json(name = "conversation_id") val conversationId: String,
    val transcript: String,
    val answer: String,
    val reply: String,
    val intent: String,
    val confidence: Double,
    val sources: List<GroundedSource> = emptyList(),
    val grounded: Boolean = true,
    @Json(name = "audio_base64") val audioBase64: String?,
    @Json(name = "created_at") val createdAt: String
)

@JsonClass(generateAdapter = true)
data class ConversationMessage(
    val id: String,
    val role: String,   // "user" | "assistant"
    val content: String,
    @Json(name = "intent_type") val intentType: String?,
    @Json(name = "confidence_score") val confidenceScore: Double?,
    @Json(name = "created_at") val createdAt: String
)

@JsonClass(generateAdapter = true)
data class ConversationResponse(
    val id: String,
    @Json(name = "patient_id") val patientId: String,
    @Json(name = "started_at") val startedAt: String,
    @Json(name = "language_code") val languageCode: String?,
    @Json(name = "message_count") val messageCount: Int,
    val messages: List<ConversationMessage> = emptyList()
)

// ─────────────────────────────────────────────────────────────────────────────
// Games
// ─────────────────────────────────────────────────────────────────────────────

@JsonClass(generateAdapter = true)
data class GameResponse(
    val id: String,
    @Json(name = "game_type") val gameType: String,
    val name: String,
    val description: String?,
    val instructions: String?,
    @Json(name = "min_difficulty") val minDifficulty: String,
    @Json(name = "max_difficulty") val maxDifficulty: String,
    @Json(name = "estimated_duration_seconds") val estimatedDurationSeconds: Int,
    @Json(name = "icon_emoji") val iconEmoji: String?
)

@JsonClass(generateAdapter = true)
data class GameCardItem(
    val id: String,
    @Json(name = "pair_id") val pairId: String,
    val label: String,
    val emoji: String?
)

@JsonClass(generateAdapter = true)
data class GameQuestionItem(
    @Json(name = "question_text") val questionText: String,
    val options: List<String>,
    @Json(name = "correct_option") val correctOption: String,
    @Json(name = "memory_id") val memoryId: String?
)

@JsonClass(generateAdapter = true)
data class GameContentResponse(
    @Json(name = "game_type") val gameType: String,
    @Json(name = "difficulty_level") val difficultyLevel: String,
    @Json(name = "is_personalized") val isPersonalized: Boolean,
    val instructions: String,
    val cards: List<GameCardItem>?,
    val sequence: List<String>?,
    val questions: List<GameQuestionItem>?,
    @Json(name = "target_objects") val targetObjects: List<String>?,
    @Json(name = "candidate_objects") val candidateObjects: List<String>?
)

@JsonClass(generateAdapter = true)
data class CreateGameSessionRequest(
    @Json(name = "game_type") val gameType: String,
    @Json(name = "difficulty_level") val difficultyLevel: String = "MEDIUM",
    val score: Int = 0,
    val accuracy: Double = 1.0,
    @Json(name = "reaction_time_ms") val reactionTimeMs: Int? = null,
    val mistakes: Int = 0,
    @Json(name = "total_items") val totalItems: Int = 1,
    @Json(name = "correct_items") val correctItems: Int = 1,
    @Json(name = "duration_seconds") val durationSeconds: Int? = null
)

@JsonClass(generateAdapter = true)
data class GameSessionResponse(
    val id: String,
    @Json(name = "patient_id") val patientId: String,
    @Json(name = "game_type") val gameType: String?,
    val status: String,
    @Json(name = "difficulty_level") val difficultyLevel: String,
    val score: Int?,
    val accuracy: Double?,
    val mistakes: Int?,
    @Json(name = "total_items") val totalItems: Int?,
    @Json(name = "correct_items") val correctItems: Int?,
    @Json(name = "next_difficulty") val nextDifficulty: String?,
    @Json(name = "duration_seconds") val durationSeconds: Int?,
    @Json(name = "started_at") val startedAt: String,
    @Json(name = "completed_at") val completedAt: String?
)

// ─────────────────────────────────────────────────────────────────────────────
// Language support
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Supported languages with their BCP-47 locale tags.
 * Only languages that have been verified through the full STT→PME→TTS pipeline.
 */
enum class SupportedLanguage(
    val displayName: String,
    val nativeName: String,
    val bcp47Code: String,
    val voiceSupported: Boolean
) {
    ENGLISH("English", "English", "en-IN", true),
    HINDI("Hindi", "हिंदी", "hi-IN", true),
    ASSAMESE("Assamese", "অসমীয়া", "as-IN", true),
    MEITEI("Meitei (Manipuri)", "মৈতৈলোন্", "mni-IN", true),
    KHASI("Khasi", "Ka Ktien Khasi", "kha-IN", false),   // TTS not available, text only
    GARO("Garo", "Abeng", "grt-IN", false),
    MIZO("Mizo", "Mizo ṭawng", "lus-IN", false),
    KOKBOROK("Kokborok", "ককবরক", "trp-IN", false),
    NAGA("Nagamese", "Nagamese", "nag-IN", false),
    NYISHI("Nyishi", "Nyishi", "njz-IN", false),
    PNAR("Pnar", "Pnar", "pbv-IN", false);

    companion object {
        fun fromCode(code: String): SupportedLanguage =
            entries.firstOrNull { it.bcp47Code == code } ?: ENGLISH
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Room cache entity — offline timeline
// ─────────────────────────────────────────────────────────────────────────────

@Entity(tableName = "cached_timeline")
data class CachedTimelineEntity(
    @PrimaryKey val id: String,
    val kind: String,
    val title: String,
    val description: String?,
    val displayTime: String,
    val timestamp: String,
    val metadataJson: String,   // JSON-encoded metadata map
    val cachedAt: Long = System.currentTimeMillis()
)

// Pending medication log to sync when back online
@Entity(tableName = "pending_medication_logs")
data class PendingMedicationLog(
    @PrimaryKey val localId: String,
    val medicationId: String,
    val logDate: String,
    val taken: Boolean,
    val scheduleId: String? = null,
    val eventType: String = if (taken) "taken" else "missed",
    val skipReason: String? = null,
    val createdAt: Long = System.currentTimeMillis()
)
