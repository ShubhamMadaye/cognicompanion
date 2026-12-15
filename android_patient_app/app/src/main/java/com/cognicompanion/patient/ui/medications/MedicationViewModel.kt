package com.cognicompanion.patient.ui.medications

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognicompanion.patient.data.model.*
import com.cognicompanion.patient.data.repository.PatientRepository
import com.cognicompanion.patient.data.repository.Result
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import javax.inject.Inject

data class MedicationUiState(
    val isLoading: Boolean = false,
    val error: String? = null,
    val medications: List<MedicationDto> = emptyList(),
    val todayDoses: List<TimelineEntry> = emptyList(),
    val historyDate: String = LocalDate.now().format(DateTimeFormatter.ISO_DATE),
    val historyDoses: List<TimelineEntry> = emptyList(),
    val catalogResults: List<MedicineCatalogItemDto> = emptyList(),
    val safetyResponse: MedicationSafetyResponseDto? = null,
    val adverseEvents: List<AdverseEventResponseDto> = emptyList(),
    val actionMessage: String? = null,
    val isSubmitting: Boolean = false
)

@HiltViewModel
class MedicationViewModel @Inject constructor(
    private val repository: PatientRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(MedicationUiState())
    val uiState: StateFlow<MedicationUiState> = _uiState.asStateFlow()

    init {
        loadOverview()
    }

    fun clearMessage() {
        _uiState.value = _uiState.value.copy(actionMessage = null, error = null)
    }

    fun loadOverview() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            val today = LocalDate.now().format(DateTimeFormatter.ISO_DATE)
            val medsRes = repository.listPatientMedications()
            val schedRes = repository.getMedicationSchedule(today)

            val meds = (medsRes as? Result.Success)?.data ?: emptyList()
            val doses = (schedRes as? Result.Success)?.data ?: emptyList()
            val err = (schedRes as? Result.Error)?.message ?: (medsRes as? Result.Error)?.message

            _uiState.value = _uiState.value.copy(
                isLoading = false,
                medications = meds,
                todayDoses = doses,
                error = if (meds.isEmpty() && doses.isEmpty()) err else null
            )
        }
    }

    fun logDoseAction(
        medicationId: String,
        scheduleId: String?,
        eventType: String,
        skipReason: String? = null
    ) {
        viewModelScope.launch {
            val today = LocalDate.now().format(DateTimeFormatter.ISO_DATE)
            repository.logMedication(
                medicationId = medicationId,
                taken = (eventType == "taken"),
                date = today,
                scheduleId = scheduleId,
                eventType = eventType,
                skipReason = skipReason
            )
            loadOverview()
        }
    }

    fun searchCatalog(query: String) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            when (val res = repository.searchCatalog(query)) {
                is Result.Success -> _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    catalogResults = res.data
                )
                is Result.Error -> _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    error = res.message
                )
            }
        }
    }

    fun saveMedication(
        catalogItem: MedicineCatalogItemDto?,
        customName: String,
        dosage: String,
        scheduledTime: String,
        instructions: String,
        medicationType: String = "prescribed",
        isPrn: Boolean = false,
        onSuccess: () -> Unit
    ) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isSubmitting = true, error = null)
            val cleanTime = if (scheduledTime.length == 5) "$scheduledTime:00" else scheduledTime
            val req = CreateMedicationRequestDto(
                name = catalogItem?.genericName ?: customName.trim(),
                dosage = dosage.trim().ifBlank { null },
                frequency = if (isPrn) "AS_NEEDED" else "ONCE_DAILY",
                timing = "SPECIFIC_TIME",
                scheduledTime = if (isPrn) null else cleanTime.ifBlank { null },
                instructions = instructions.trim().ifBlank { null },
                catalogId = catalogItem?.id,
                entryProvenance = "user_entered",
                medicationType = medicationType,
                isPrn = isPrn,
                schedules = if (!isPrn && cleanTime.isNotBlank()) {
                    listOf(
                        MedicationScheduleCreateDto(
                            scheduledTime = cleanTime,
                            doseAmount = dosage.trim().ifBlank { null }
                        )
                    )
                } else null
            )
            when (val res = repository.createPatientMedication(req)) {
                is Result.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isSubmitting = false,
                        actionMessage = "Medication recorded (user-provided)."
                    )
                    loadOverview()
                    onSuccess()
                }
                is Result.Error -> _uiState.value = _uiState.value.copy(
                    isSubmitting = false,
                    error = res.message
                )
            }
        }
    }

    fun loadHistory(dateStr: String) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, historyDate = dateStr, error = null)
            when (val res = repository.getMedicationSchedule(dateStr)) {
                is Result.Success -> _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    historyDoses = res.data
                )
                is Result.Error -> _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    error = res.message
                )
            }
        }
    }

    fun loadSafetyAlerts() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            when (val res = repository.getMedicationSafety()) {
                is Result.Success -> _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    safetyResponse = res.data
                )
                is Result.Error -> _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    error = res.message
                )
            }
        }
    }

    fun loadAdverseEvents() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            when (val res = repository.listAdverseEvents()) {
                is Result.Success -> _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    adverseEvents = res.data
                )
                is Result.Error -> _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    error = res.message
                )
            }
        }
    }

    fun submitAdverseEvent(
        medicationIds: List<String>,
        symptoms: String,
        onsetAtIso: String?,
        severity: String = "mild",
        recentMedChange: Boolean = false
    ) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isSubmitting = true, error = null, actionMessage = null)
            val req = AdverseEventRequestDto(
                medicationIds = medicationIds,
                symptoms = symptoms.trim(),
                onsetAt = onsetAtIso?.trim()?.ifBlank { null },
                severity = severity,
                recentMedChange = recentMedChange
            )
            when (val res = repository.submitAdverseEvent(req)) {
                is Result.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isSubmitting = false,
                        actionMessage = "Symptom report recorded. Please contact your doctor or caregiver if symptoms worsen."
                    )
                    loadAdverseEvents()
                }
                is Result.Error -> _uiState.value = _uiState.value.copy(
                    isSubmitting = false,
                    error = res.message
                )
            }
        }
    }
}
