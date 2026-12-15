package com.cognicompanion.patient.ui.doctorconnect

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
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import javax.inject.Inject

data class DoctorConnectUiState(
    val isLoading: Boolean = false,
    val error: String? = null,
    val message: String? = null,
    val doctors: List<DoctorProfileDto> = emptyList(),
    val connections: List<DoctorConnectionDto> = emptyList(),
    val consents: List<ConsentRecordDto> = emptyList(),
    val appointments: List<AppointmentDto> = emptyList()
)

@HiltViewModel
class DoctorConnectViewModel @Inject constructor(
    private val repository: PatientRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(DoctorConnectUiState())
    val uiState: StateFlow<DoctorConnectUiState> = _uiState.asStateFlow()

    init {
        loadAll()
    }

    fun loadAll(query: String? = null) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            val docsRes = repository.discoverDoctors(query)
            val connsRes = repository.listDoctorConnections()
            val consRes = repository.listConsents()
            val apptsRes = repository.listAppointments()

            _uiState.value = _uiState.value.copy(
                isLoading = false,
                doctors = (docsRes as? Result.Success)?.data ?: emptyList(),
                connections = (connsRes as? Result.Success)?.data ?: emptyList(),
                consents = (consRes as? Result.Success)?.data ?: emptyList(),
                appointments = (apptsRes as? Result.Success)?.data ?: emptyList(),
                error = (connsRes as? Result.Error)?.message
            )
        }
    }

    fun connectDoctor(doctorProfileId: String) {
        viewModelScope.launch {
            when (val res = repository.requestDoctorConnection(doctorProfileId)) {
                is Result.Success -> {
                    _uiState.value = _uiState.value.copy(message = "Connection request sent.")
                    loadAll()
                }
                is Result.Error -> _uiState.value = _uiState.value.copy(error = res.message)
            }
        }
    }

    fun inviteDoctor(name: String, phone: String) {
        viewModelScope.launch {
            when (val res = repository.inviteFamilyDoctor(name.trim(), phone.trim())) {
                is Result.Success -> {
                    _uiState.value = _uiState.value.copy(message = "Invitation sent.")
                    loadAll()
                }
                is Result.Error -> _uiState.value = _uiState.value.copy(error = res.message)
            }
        }
    }

    fun revokeConnection(connectionId: String) {
        viewModelScope.launch {
            repository.revokeDoctorConnection(connectionId)
            loadAll()
        }
    }

    fun toggleConsent(recipientUserId: String, scope: String, currentlyActiveConsentId: String?) {
        viewModelScope.launch {
            if (currentlyActiveConsentId != null) {
                repository.revokeConsent(currentlyActiveConsentId)
            } else {
                repository.grantConsents(recipientUserId, listOf(scope))
            }
            loadAll()
        }
    }

    fun requestAppointment(doctorProfileId: String, reason: String) {
        viewModelScope.launch {
            val iso = ZonedDateTime.now().plusDays(1).format(DateTimeFormatter.ISO_OFFSET_DATE_TIME)
            when (val res = repository.requestAppointment(doctorProfileId, iso, reason)) {
                is Result.Success -> {
                    _uiState.value = _uiState.value.copy(message = "Appointment requested.")
                    loadAll()
                }
                is Result.Error -> _uiState.value = _uiState.value.copy(error = res.message)
            }
        }
    }
}
