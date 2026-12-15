import { apiClient } from './client';
import {
  AdherenceReport,
  AdverseEventReport,
  Medication,
  MedicationAlertItem,
  MedicationReconciliationResponse,
  MedicationSafetyResponse,
  MedicineCatalogItem,
  TimelineEntry,
} from '../types';

export const medicationSafetyApi = {
  async searchCatalog(q?: string, limit = 25, offset = 0): Promise<{ items: MedicineCatalogItem[]; total: number }> {
    const res = await apiClient.get('/medications/catalog', {
      params: { q: q || undefined, limit, offset },
    });
    return res.data;
  },

  async listMedications(patientId: string): Promise<Medication[]> {
    const res = await apiClient.get(`/patients/${patientId}/medications`);
    return res.data;
  },

  async createMedication(
    patientId: string,
    payload: {
      name: string;
      dosage?: string;
      frequency: string;
      timing: string;
      scheduled_time?: string;
      instructions?: string;
      catalog_id?: string;
      medication_type?: 'prescribed' | 'otc' | 'supplement';
      is_prn?: boolean;
      schedules?: Array<{ scheduled_time: string; dose_amount?: string }>;
    }
  ): Promise<Medication> {
    const res = await apiClient.post(`/patients/${patientId}/medications`, payload);
    return res.data;
  },

  async getMedicationSchedule(patientId: string, day?: string): Promise<TimelineEntry[]> {
    const res = await apiClient.get(`/patients/${patientId}/medication-schedule`, {
      params: day ? { day } : undefined,
    });
    return res.data;
  },

  async getMedicationSafety(patientId: string): Promise<MedicationSafetyResponse> {
    const res = await apiClient.get(`/patients/${patientId}/medication-safety`);
    return res.data;
  },

  async acknowledgeAlert(patientId: string, alertId: string): Promise<MedicationAlertItem> {
    const res = await apiClient.post(`/patients/${patientId}/medication-safety/${alertId}/acknowledge`);
    return res.data;
  },

  async getAdherenceReport(
    patientId: string,
    startDate?: string,
    endDate?: string
  ): Promise<AdherenceReport> {
    const res = await apiClient.get(`/patients/${patientId}/adherence-report`, {
      params: { start_date: startDate, end_date: endDate },
    });
    return res.data;
  },

  async listAdverseEvents(patientId: string): Promise<AdverseEventReport[]> {
    const res = await apiClient.get(`/patients/${patientId}/adverse-events`);
    return res.data;
  },

  async createAdverseEvent(
    patientId: string,
    payload: {
      medication_ids: string[];
      symptoms: string;
      severity: 'mild' | 'moderate' | 'severe';
      recent_med_change: boolean;
      context_note?: string;
    }
  ): Promise<AdverseEventReport> {
    const res = await apiClient.post(`/patients/${patientId}/adverse-events`, payload);
    return res.data;
  },

  async getMedicationChanges(patientId: string): Promise<MedicationReconciliationResponse> {
    const res = await apiClient.get(`/patients/${patientId}/medication-changes`);
    return res.data;
  },
};
