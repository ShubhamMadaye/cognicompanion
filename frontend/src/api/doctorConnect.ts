import { apiClient } from './client';

export interface DoctorProfile {
  id: string;
  user_id: string;
  full_name: string;
  qualifications?: string | null;
  speciality: string;
  registration_number?: string | null;
  clinic_name?: string | null;
  city?: string | null;
  locality?: string | null;
  languages: string[];
  consultation_modes: string[];
  availability_note?: string | null;
  verification_status: 'PENDING' | 'UNDER_REVIEW' | 'VERIFIED' | 'REJECTED' | 'SUSPENDED';
}

export interface DoctorPatientListItem {
  connection_id: string;
  patient_id: string;
  patient_name: string;
  connection_status: string;
  granted_scopes: string[];
}

export interface DoctorPatientSummary {
  patient_id: string;
  patient_name: string;
  granted_scopes: string[];
  medications?: Array<Record<string, any>> | null;
  adherence_report?: Record<string, any> | null;
  adverse_events?: Array<Record<string, any>> | null;
  appointments?: AppointmentItem[] | null;
  consultation_notes: Array<{
    id: string;
    notes: string;
    follow_up_instructions?: string | null;
    follow_up_date?: string | null;
    created_at: string;
  }>;
}

export interface AppointmentItem {
  id: string;
  patient_id: string;
  doctor_profile_id: string;
  requested_datetime: string;
  confirmed_datetime?: string | null;
  consultation_mode: string;
  reason?: string | null;
  status: string;
  doctor_profile?: DoctorProfile | null;
}

export interface DoctorConnectionItem {
  id: string;
  patient_id: string;
  doctor_profile_id?: string | null;
  invited_doctor_name?: string | null;
  invited_doctor_phone?: string | null;
  status: string;
  created_at: string;
  doctor_profile?: DoctorProfile | null;
}

export interface WhatsAppLogItem {
  id: string;
  recipient_phone: string;
  recipient_role: string;
  event_type: string;
  message_body: string;
  delivery_status: string;
  created_at: string;
}

export const doctorConnectApi = {
  // Doctor Role APIs
  async upsertProfile(payload: Partial<DoctorProfile>): Promise<DoctorProfile> {
    const res = await apiClient.post('/doctors/profile', payload);
    return res.data;
  },
  async listDoctorPatients(): Promise<DoctorPatientListItem[]> {
    const res = await apiClient.get('/doctor/patients');
    return res.data;
  },
  async respondConnection(connectionId: string, accept: boolean) {
    const res = await apiClient.post(`/doctor/connections/${connectionId}/respond`, { accept });
    return res.data;
  },
  async getDoctorPatientSummary(patientId: string): Promise<DoctorPatientSummary> {
    const res = await apiClient.get(`/doctor/patients/${patientId}/summary`);
    return res.data;
  },
  async createConsultationNote(
    patientId: string,
    payload: { notes: string; follow_up_instructions?: string; follow_up_date?: string }
  ) {
    const res = await apiClient.post(`/doctor/patients/${patientId}/consultations`, payload);
    return res.data;
  },
  async listDoctorAppointments(): Promise<AppointmentItem[]> {
    const res = await apiClient.get('/doctor/appointments');
    return res.data;
  },
  async updateAppointment(appointmentId: string, status: string) {
    const res = await apiClient.patch(`/doctor/appointments/${appointmentId}`, { status });
    return res.data;
  },

  // Patient / Caregiver APIs
  async discoverDoctors(q?: string, city?: string): Promise<DoctorProfile[]> {
    const res = await apiClient.get('/doctors', { params: { q: q || undefined, city: city || undefined } });
    return res.data;
  },
  async listPatientConnections(patientId: string): Promise<DoctorConnectionItem[]> {
    const res = await apiClient.get(`/patients/${patientId}/doctor-connections`);
    return res.data;
  },
  async requestConnection(patientId: string, doctorProfileId: string) {
    const res = await apiClient.post(`/patients/${patientId}/doctor-connections`, {
      doctor_profile_id: doctorProfileId,
    });
    return res.data;
  },
  async inviteDoctor(patientId: string, doctorName: string, doctorPhone?: string, doctorEmail?: string) {
    const res = await apiClient.post(`/patients/${patientId}/doctor-connections/invite`, {
      doctor_name: doctorName,
      doctor_phone: doctorPhone || undefined,
      doctor_email: doctorEmail || undefined,
    });
    return res.data;
  },
  async listPatientAppointments(patientId: string): Promise<AppointmentItem[]> {
    const res = await apiClient.get(`/patients/${patientId}/appointments`);
    return res.data;
  },
  async requestAppointment(
    patientId: string,
    payload: { doctor_profile_id: string; requested_datetime: string; reason?: string }
  ) {
    const res = await apiClient.post(`/patients/${patientId}/appointments`, payload);
    return res.data;
  },
  async listWhatsAppLogs(patientId: string): Promise<WhatsAppLogItem[]> {
    const res = await apiClient.get(`/patients/${patientId}/whatsapp/logs`);
    return res.data;
  },
};
