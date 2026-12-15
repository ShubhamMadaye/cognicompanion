import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  Pill,
  Plus,
  Printer,
  RotateCw,
  ShieldAlert,
} from 'lucide-react';
import { usePatient } from '../context/PatientContext';
import { medicationSafetyApi } from '../api/medicationSafety';
import {
  AdherenceReport,
  AdverseEventReport,
  Medication,
  MedicationReconciliationResponse,
  MedicationSafetyResponse,
  MedicineCatalogItem,
  TimelineEntry,
} from '../types';

export const MedicationSafetyDashboard: React.FC = () => {
  const { selectedPatient } = usePatient();
  const today = new Date().toISOString().split('T')[0];
  const weekAgo = new Date(Date.now() - 6 * 86400000).toISOString().split('T')[0];

  const [startDate, setStartDate] = useState(weekAgo);
  const [endDate, setEndDate] = useState(today);
  const [medications, setMedications] = useState<Medication[]>([]);
  const [todayDoses, setTodayDoses] = useState<TimelineEntry[]>([]);
  const [safety, setSafety] = useState<MedicationSafetyResponse | null>(null);
  const [report, setReport] = useState<AdherenceReport | null>(null);
  const [reconciliation, setReconciliation] = useState<MedicationReconciliationResponse | null>(null);
  const [adverseEvents, setAdverseEvents] = useState<AdverseEventReport[]>([]);
  const [showAdrForm, setShowAdrForm] = useState(false);
  const [adrMedId, setAdrMedId] = useState('');
  const [adrSymptoms, setAdrSymptoms] = useState('');
  const [adrSeverity, setAdrSeverity] = useState<'mild' | 'moderate' | 'severe'>('mild');
  const [adrRecentChange, setAdrRecentChange] = useState(false);
  const [adrContext, setAdrContext] = useState('');
  const [submittingAdr, setSubmittingAdr] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Add Medication modal state
  const [showAddForm, setShowAddForm] = useState(false);
  const [catalogQuery, setCatalogQuery] = useState('');
  const [catalogItems, setCatalogItems] = useState<MedicineCatalogItem[]>([]);
  const [selectedCatalog, setSelectedCatalog] = useState<MedicineCatalogItem | null>(null);
  const [medName, setMedName] = useState('');
  const [dosage, setDosage] = useState('');
  const [scheduleTime, setScheduleTime] = useState('08:00');
  const [instructions, setInstructions] = useState('');
  const [isSaving, setIsSaving] = useState(false);

  const loadAll = async () => {
    if (!selectedPatient?.id) return;
    setIsLoading(true);
    setError(null);
    try {
      const [meds, doses, safetyRes, repRes, aeRes, recRes] = await Promise.all([
        medicationSafetyApi.listMedications(selectedPatient.id),
        medicationSafetyApi.getMedicationSchedule(selectedPatient.id, today),
        medicationSafetyApi.getMedicationSafety(selectedPatient.id),
        medicationSafetyApi.getAdherenceReport(selectedPatient.id, startDate, endDate),
        medicationSafetyApi.listAdverseEvents(selectedPatient.id),
        medicationSafetyApi.getMedicationChanges(selectedPatient.id),
      ]);
      setMedications(meds);
      setTodayDoses(doses);
      setSafety(safetyRes);
      setReport(repRes);
      setAdverseEvents(aeRes);
      setReconciliation(recRes);
    } catch {
      setError('Could not load medication safety data. Verify backend connection and caregiver permissions.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [selectedPatient?.id, startDate, endDate]);

  useEffect(() => {
    if (!showAddForm) return;
    medicationSafetyApi
      .searchCatalog(catalogQuery)
      .then((res) => setCatalogItems(res.items))
      .catch(() => setCatalogItems([]));
  }, [showAddForm, catalogQuery]);

  const handleAcknowledge = async (alertId: string) => {
    if (!selectedPatient?.id) return;
    try {
      await medicationSafetyApi.acknowledgeAlert(selectedPatient.id, alertId);
      await loadAll();
    } catch {
      setError('Failed to acknowledge alert.');
    }
  };

  const handleCreateMedication = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPatient?.id || !medName.trim()) return;
    setIsSaving(true);
    try {
      const cleanTime = scheduleTime.length === 5 ? `${scheduleTime}:00` : scheduleTime;
      await medicationSafetyApi.createMedication(selectedPatient.id, {
        name: medName.trim(),
        dosage: dosage.trim() || undefined,
        frequency: 'ONCE_DAILY',
        timing: 'SPECIFIC_TIME',
        scheduled_time: cleanTime,
        instructions: instructions.trim() || undefined,
        catalog_id: selectedCatalog?.id,
        schedules: [{ scheduled_time: cleanTime, dose_amount: dosage.trim() || undefined }],
      });
      setShowAddForm(false);
      setSelectedCatalog(null);
      setMedName('');
      setDosage('');
      setInstructions('');
      await loadAll();
    } catch {
      setError('Could not save medication.');
    } finally {
      setIsSaving(false);
    }
  };

  if (!selectedPatient) {
    return (
      <div className="p-6 text-sm text-slate-500">
        Select a patient to view medication adherence and safety screening.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 print:hidden">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Medications &amp; Safety Support</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Recorded medicines, deterministic rule screening, adherence metrics, and adverse-event reports.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowAddForm(!showAddForm)}
            className="px-3 py-2 bg-[#184e5a] text-white rounded-xl text-xs font-semibold flex items-center gap-1.5 hover:opacity-90"
          >
            <Plus className="w-3.5 h-3.5" />
            Add Medicine
          </button>
          <button
            onClick={() => window.print()}
            className="px-3 py-2 bg-white border border-slate-200 text-slate-700 rounded-xl text-xs font-semibold flex items-center gap-1.5 hover:bg-slate-50"
          >
            <Printer className="w-3.5 h-3.5" />
            Print Report
          </button>
          <button
            onClick={loadAll}
            disabled={isLoading}
            className="p-2 bg-white border border-slate-200 text-slate-700 rounded-xl hover:bg-slate-50"
            title="Refresh"
          >
            <RotateCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-800 rounded-xl p-4 flex items-center justify-between text-xs">
          <span>{error}</span>
          <button onClick={loadAll} className="underline font-semibold">Retry</button>
        </div>
      )}

      {/* Add Medication Form */}
      {showAddForm && (
        <form onSubmit={handleCreateMedication} className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4 print:hidden">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900">Add Medication from Curated Catalogue</h3>
            <span className="text-[11px] bg-amber-50 text-amber-800 border border-amber-200 px-2 py-0.5 rounded">
              User-entered — not clinically verified
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Search Catalogue (25 Generics)</label>
              <input
                type="text"
                value={catalogQuery}
                onChange={(e) => setCatalogQuery(e.target.value)}
                placeholder="e.g. Metformin, Amlodipine..."
                className="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs"
              />
              {catalogItems.length > 0 && !selectedCatalog && (
                <div className="mt-1 max-h-36 overflow-y-auto border border-slate-200 rounded-lg divide-y">
                  {catalogItems.slice(0, 8).map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        setSelectedCatalog(item);
                        setMedName(item.generic_name);
                      }}
                      className="w-full text-left px-3 py-1.5 text-xs hover:bg-slate-50 flex justify-between"
                    >
                      <span className="font-semibold">{item.generic_name}</span>
                      <span className="text-slate-400">{item.clinical_area}</span>
                    </button>
                  ))}
                </div>
              )}
              {selectedCatalog && (
                <p className="text-[11px] text-emerald-700 mt-1">
                  Linked to catalogue: <strong>{selectedCatalog.generic_name}</strong> ({selectedCatalog.review_status})
                </p>
              )}
            </div>

            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Display Name *</label>
                <input
                  required
                  type="text"
                  value={medName}
                  onChange={(e) => setMedName(e.target.value)}
                  className="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Prescribed Dose</label>
                  <input
                    type="text"
                    value={dosage}
                    onChange={(e) => setDosage(e.target.value)}
                    placeholder="e.g. 500 mg"
                    className="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Schedule Time</label>
                  <input
                    type="time"
                    value={scheduleTime}
                    onChange={(e) => setScheduleTime(e.target.value)}
                    className="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Prescribed Instructions</label>
                <input
                  type="text"
                  value={instructions}
                  onChange={(e) => setInstructions(e.target.value)}
                  placeholder="e.g. After breakfast with water"
                  className="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs"
                />
              </div>
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowAddForm(false)} className="px-3 py-1.5 text-xs text-slate-600">
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className="px-4 py-1.5 bg-[#184e5a] text-white rounded-lg text-xs font-semibold"
            >
              {isSaving ? 'Saving...' : 'Save Medication'}
            </button>
          </div>
        </form>
      )}

      {/* Daily Adherence Summary Cards */}
      {report && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          <StatCard label="Scheduled" value={report.scheduled_doses} tone="slate" />
          <StatCard label="Taken" value={report.confirmed_taken_doses} tone="emerald" />
          <StatCard label="Missed" value={report.missed_doses} tone="red" />
          <StatCard label="Skipped" value={report.skipped_doses} tone="amber" />
          <StatCard label="Snoozed" value={report.snoozed_doses} tone="blue" />
        </div>
      )}

      {/* Medication Safety Screening Panel */}
      <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-amber-600" />
            <h3 className="text-sm font-bold text-slate-900">Medication Safety Screening</h3>
          </div>
          {safety && (
            <span className="text-[11px] text-slate-400">
              Checked: {new Date(safety.checked_at).toLocaleTimeString()}
            </span>
          )}
        </div>

        <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 text-[11px] text-amber-900">
          {safety?.disclaimer ||
            'This screening is limited to configured rules and is not a clinical assessment. Do not change medication without consulting a clinician or pharmacist.'}
        </div>

        {!isLoading && (!safety || safety.alerts.length === 0) ? (
          <p className="text-xs text-slate-500">No configured safety alerts triggered for active medicines.</p>
        ) : (
          <div className="space-y-2.5">
            {safety?.alerts.map((alert, idx) => (
              <div key={alert.id || idx} className="border border-slate-200 rounded-xl p-3.5 space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-red-100 text-red-800">
                      {alert.category} • {alert.severity}
                    </span>
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      Review status: {alert.evidence.review_status}
                    </span>
                  </div>
                  {alert.status === 'acknowledged' ? (
                    <span className="text-[11px] text-emerald-700 font-semibold flex items-center gap-1">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Acknowledged
                    </span>
                  ) : (
                    alert.id && (
                      <button
                        onClick={() => handleAcknowledge(alert.id!)}
                        className="px-2.5 py-1 text-[11px] font-semibold bg-slate-900 text-white rounded-lg hover:opacity-90 print:hidden"
                      >
                        Acknowledge
                      </button>
                    )
                  )}
                </div>
                <p className="text-xs font-semibold text-slate-900">{alert.message}</p>
                <p className="text-[11px] text-slate-600">
                  Source: {alert.evidence.source_title} (v{alert.evidence.rule_version})
                </p>
                <p className="text-[11px] font-medium text-slate-700">{alert.action}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Current Medications & Today's Schedule */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Pill className="w-4 h-4 text-[#184e5a]" />
            <h3 className="text-sm font-bold text-slate-900">Recorded Medications ({medications.length})</h3>
          </div>
          {medications.length === 0 ? (
            <p className="text-xs text-slate-500">No active medications recorded.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {medications.map((m) => (
                <div key={m.id} className="py-2.5 space-y-0.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-900">{m.name}</span>
                    <span className="text-[10px] px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                      {m.entry_provenance || 'user_entered'} • {m.verification_status || 'unverified'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-600">
                    {m.dosage || 'Dose not specified'} {m.instructions ? `— ${m.instructions}` : ''}
                  </p>
                  {m.schedules && m.schedules.length > 0 && (
                    <p className="text-[11px] text-slate-500">
                      Schedules: {m.schedules.map((s) => s.scheduled_time.slice(0, 5)).join(', ')}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-600" />
            <h3 className="text-sm font-bold text-slate-900">Today&apos;s Doses &amp; Adverse Events</h3>
          </div>
          {todayDoses.length === 0 ? (
            <p className="text-xs text-slate-500">No doses scheduled today.</p>
          ) : (
            <div className="space-y-1.5">
              {todayDoses.map((d, i) => (
                <div key={`${d.id}-${i}`} className="flex items-center justify-between text-xs border border-slate-100 rounded-lg px-3 py-2">
                  <div>
                    <span className="font-semibold text-slate-900">{d.title}</span>
                    <span className="text-slate-400 ml-2">{d.display_time}</span>
                  </div>
                  <span className="text-[11px] font-semibold uppercase text-slate-700">
                    {String(d.metadata?.event_type || (d.metadata?.taken ? 'taken' : 'pending'))}
                  </span>
                </div>
              ))}
            </div>
          )}

          <div className="pt-2 border-t border-slate-100">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <h4 className="text-xs font-bold text-slate-800">
                Pharmacovigilance / ADR Reports ({adverseEvents.length})
              </h4>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setShowAdrForm((v) => !v)}
                  className="px-2.5 py-1 rounded border border-[#184e5a] text-[#184e5a] text-[11px] font-semibold hover:bg-[#184e5a] hover:text-white transition-colors"
                >
                  {showAdrForm ? 'Cancel' : '+ Report Suspected ADR'}
                </button>
                {adverseEvents.length > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      const header = 'Reported At,Symptoms,Severity,Status,Recent Med Change\n';
                      const rows = adverseEvents
                        .map(
                          (ev) =>
                            `"${new Date(ev.reported_at).toISOString()}","${(ev.symptoms || '').replace(/"/g, '""')}","${ev.severity || 'mild'}","${ev.escalation_status}","${ev.recent_med_change ? 'Yes' : 'No'}"`
                        )
                        .join('\n');
                      const blob = new Blob([header + rows], { type: 'text/csv;charset=utf-8;' });
                      const url = URL.createObjectURL(blob);
                      const a = document.createElement('a');
                      a.href = url;
                      a.download = 'adr_pharmacovigilance_report.csv';
                      a.click();
                      URL.revokeObjectURL(url);
                    }}
                    className="px-2.5 py-1 rounded border border-slate-300 text-slate-700 text-[11px] font-semibold hover:bg-slate-100 transition-colors"
                  >
                    Export CSV
                  </button>
                )}
                <a
                  href="https://ipc.gov.in/PvPI/about.html"
                  target="_blank"
                  rel="noreferrer"
                  className="text-[11px] text-[#184e5a] underline font-medium"
                >
                  PvPI (IPC India)
                </a>
              </div>
            </div>

            {showAdrForm && selectedPatient?.id && (
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!adrSymptoms.trim()) return;
                  setSubmittingAdr(true);
                  try {
                    const created = await medicationSafetyApi.createAdverseEvent(selectedPatient.id, {
                      medication_ids: adrMedId ? [adrMedId] : [],
                      symptoms: adrSymptoms.trim(),
                      severity: adrSeverity,
                      recent_med_change: adrRecentChange,
                      context_note: adrContext.trim() || undefined,
                    });
                    setAdverseEvents((prev) => [created, ...prev]);
                    setAdrSymptoms('');
                    setAdrContext('');
                    setAdrMedId('');
                    setAdrRecentChange(false);
                    setShowAdrForm(false);
                  } finally {
                    setSubmittingAdr(false);
                  }
                }}
                className="mb-3 p-3 rounded-lg border border-slate-200 bg-slate-50 space-y-2.5"
              >
                <p className="text-[11px] text-slate-600">
                  Records a suspected adverse drug reaction for pharmacist/doctor review. Does not establish causality.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                      Suspected Medicine
                    </label>
                    <select
                      value={adrMedId}
                      onChange={(e) => setAdrMedId(e.target.value)}
                      className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800"
                    >
                      <option value="">General / Unspecified</option>
                      {medications.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.name} ({m.dosage})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                      Severity
                    </label>
                    <select
                      value={adrSeverity}
                      onChange={(e) => setAdrSeverity(e.target.value as 'mild' | 'moderate' | 'severe')}
                      className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800"
                    >
                      <option value="mild">Mild</option>
                      <option value="moderate">Moderate</option>
                      <option value="severe">Severe</option>
                    </select>
                  </div>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                    Reported Symptom(s) *
                  </label>
                  <input
                    type="text"
                    required
                    value={adrSymptoms}
                    onChange={(e) => setAdrSymptoms(e.target.value)}
                    placeholder="e.g., Dizziness after morning dose"
                    className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                    Action Taken / Outcome Notes
                  </label>
                  <input
                    type="text"
                    value={adrContext}
                    onChange={(e) => setAdrContext(e.target.value)}
                    placeholder="e.g., Reported to doctor; symptoms improving"
                    className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800"
                  />
                </div>
                <label className="flex items-center gap-2 text-[11px] text-slate-700">
                  <input
                    type="checkbox"
                    checked={adrRecentChange}
                    onChange={(e) => setAdrRecentChange(e.target.checked)}
                    className="rounded border-slate-300"
                  />
                  Occurred after a recent medication or dosage change
                </label>
                <button
                  type="submit"
                  disabled={submittingAdr}
                  className="px-3 py-1.5 rounded bg-[#184e5a] text-white text-xs font-semibold hover:bg-[#123c46] disabled:opacity-50"
                >
                  {submittingAdr ? 'Submitting...' : 'Submit ADR Report'}
                </button>
              </form>
            )}
            {adverseEvents.length === 0 ? (
              <p className="text-[11px] text-slate-500">No adverse-event symptom reports recorded.</p>
            ) : (
              <div className="space-y-2">
                {adverseEvents.map((ev) => (
                  <div
                    key={ev.id}
                    className={`text-[11px] rounded-lg p-2.5 space-y-1.5 border ${
                      ev.severity === 'severe'
                        ? 'bg-red-50/70 border-red-200'
                        : 'bg-slate-50 border-slate-200'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="font-semibold text-slate-800">{ev.symptoms}</p>
                      <div className="flex items-center gap-1.5 shrink-0">
                        {ev.severity === 'severe' && (
                          <span className="px-1.5 py-0.5 rounded bg-red-600 text-white uppercase text-[9px] font-bold">
                            Serious — Prompt Review
                          </span>
                        )}
                        <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 uppercase text-[10px] font-bold">
                          {ev.severity || 'mild'}
                        </span>
                      </div>
                    </div>
                    <p className="text-slate-500">
                      Reported {new Date(ev.reported_at).toLocaleString()} • Status: {ev.escalation_status}
                      {ev.recent_med_change ? ' • Recent med change noted' : ''}
                    </p>
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-slate-200/70">
                      <span className="text-[10px] text-slate-600 font-medium">
                        Follow-up / Pharmacist Review:
                      </span>
                      <select
                        defaultValue="ongoing"
                        className="rounded border border-slate-300 bg-white px-2 py-0.5 text-[10px] text-slate-700"
                      >
                        <option value="ongoing">Ongoing — Under Observation</option>
                        <option value="improving">Improving</option>
                        <option value="worsened">Worsened — Escalate to Doctor</option>
                        <option value="resolved">Resolved — Reviewed</option>
                      </select>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      </div>

      {/* Adherence Report Table (Printable) */}
      <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <FileText className="w-4 h-4 text-[#184e5a]" />
            <h3 className="text-sm font-bold text-slate-900">Adherence Report</h3>
          </div>
          <div className="flex items-center gap-2 text-xs print:hidden">
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="border border-slate-200 rounded-lg px-2 py-1"
            />
            <span>to</span>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="border border-slate-200 rounded-lg px-2 py-1"
            />
          </div>
        </div>

        {report && (
          <>
            <div className="text-xs text-slate-600 flex flex-wrap gap-4">
              <span>Period: <strong>{report.start_date}</strong> to <strong>{report.end_date}</strong></span>
              <span>
                Adherence Rate:{' '}
                <strong>{report.on_time_adherence_percent != null ? `${report.on_time_adherence_percent}%` : 'N/A'}</strong>
              </span>
              <span>
                Avg Confirmation Delay:{' '}
                <strong>
                  {report.average_confirmation_delay_minutes != null
                    ? `${report.average_confirmation_delay_minutes} min`
                    : 'N/A'}
                </strong>
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3">Medication</th>
                    <th className="py-2 pr-3">Scheduled</th>
                    <th className="py-2 pr-3">Taken</th>
                    <th className="py-2 pr-3">Missed</th>
                    <th className="py-2 pr-3">Skipped</th>
                    <th className="py-2 pr-3">Snoozed</th>
                    <th className="py-2">Adherence %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {report.medications.map((row) => (
                    <tr key={row.medication_id}>
                      <td className="py-2 pr-3 font-semibold text-slate-900">{row.medication_name}</td>
                      <td className="py-2 pr-3">{row.scheduled_doses}</td>
                      <td className="py-2 pr-3 text-emerald-700 font-semibold">{row.taken_doses}</td>
                      <td className="py-2 pr-3 text-red-700">{row.missed_doses}</td>
                      <td className="py-2 pr-3 text-amber-700">{row.skipped_doses}</td>
                      <td className="py-2 pr-3 text-blue-700">{row.snoozed_doses}</td>
                      <td className="py-2 font-semibold">
                        {row.adherence_rate_percent != null ? `${row.adherence_rate_percent}%` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {report.missed_dose_patterns && report.missed_dose_patterns.length > 0 && (
              <div className="bg-red-50 border border-red-200 rounded-xl p-3 text-xs text-red-900 space-y-1">
                <p className="font-bold">Missed-Dose Patterns</p>
                {report.missed_dose_patterns.map((p, i) => (
                  <p key={i}>• {p}</p>
                ))}
              </div>
            )}

            <p className="text-[11px] text-slate-500 border-t border-slate-100 pt-2">
              <strong>Limitations:</strong> {report.limitations}
            </p>
          </>
        )}
      </section>

      {/* Medication Reconciliation & Change History */}
      {reconciliation && (
        <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-slate-900">Medication Reconciliation &amp; Change History</h3>
            <div className="flex flex-wrap gap-2 text-[11px]">
              <span className="px-2 py-0.5 rounded bg-slate-100">Prescribed: {reconciliation.prescribed_count}</span>
              <span className="px-2 py-0.5 rounded bg-slate-100">OTC: {reconciliation.otc_count}</span>
              <span className="px-2 py-0.5 rounded bg-slate-100">Supplement: {reconciliation.supplement_count}</span>
              <span className="px-2 py-0.5 rounded bg-slate-100">PRN: {reconciliation.prn_count}</span>
            </div>
          </div>
          {reconciliation.changes.length === 0 ? (
            <p className="text-xs text-slate-500">No medication changes recorded yet.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {reconciliation.changes.slice(0, 15).map((ch) => (
                <div key={ch.id} className="py-2 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                  <div>
                    <span className="font-bold uppercase text-[10px] px-1.5 py-0.5 rounded bg-slate-100 mr-2">
                      {ch.action}
                    </span>
                    <span className="font-semibold text-slate-800">
                      {ch.after_snapshot?.name || ch.before_snapshot?.name || 'Medication'}
                    </span>
                    {ch.after_snapshot?.dosage && (
                      <span className="text-slate-500 ml-2">({ch.after_snapshot.dosage})</span>
                    )}
                  </div>
                  <span className="text-[11px] text-slate-400">
                    By {ch.actor_role} • {new Date(ch.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
};

const StatCard: React.FC<{ label: string; value: number; tone: string }> = ({ label, value, tone }) => {
  const toneMap: Record<string, string> = {
    slate: 'bg-slate-50 border-slate-200 text-slate-800',
    emerald: 'bg-emerald-50 border-emerald-200 text-emerald-800',
    red: 'bg-red-50 border-red-200 text-red-800',
    amber: 'bg-amber-50 border-amber-200 text-amber-800',
    blue: 'bg-blue-50 border-blue-200 text-blue-800',
  };
  return (
    <div className={`border rounded-xl p-3 ${toneMap[tone] || toneMap.slate}`}>
      <p className="text-[11px] font-medium opacity-80">{label}</p>
      <p className="text-xl font-bold mt-0.5">{value}</p>
    </div>
  );
};
