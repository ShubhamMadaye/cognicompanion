import React, { useEffect, useState } from 'react';
import { Calendar, Check, FileText, Stethoscope, UserCheck, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import {
  AppointmentItem,
  doctorConnectApi,
  DoctorPatientListItem,
  DoctorPatientSummary,
} from '../api/doctorConnect';

export const DoctorPortal: React.FC = () => {
  const { user } = useAuth();
  const [patients, setPatients] = useState<DoctorPatientListItem[]>([]);
  const [selectedPatientId, setSelectedPatientId] = useState<string | null>(null);
  const [summary, setSummary] = useState<DoctorPatientSummary | null>(null);
  const [appointments, setAppointments] = useState<AppointmentItem[]>([]);
  const [needsProfile, setNeedsProfile] = useState(false);
  const [speciality, setSpeciality] = useState('Geriatric Medicine');
  const [city, setCity] = useState('');
  const [noteText, setNoteText] = useState('');
  const [followUpText, setFollowUpText] = useState('');
  const [error, setError] = useState<string | null>(null);

  const loadDoctorData = async () => {
    setError(null);
    try {
      const [pts, appts] = await Promise.all([
        doctorConnectApi.listDoctorPatients(),
        doctorConnectApi.listDoctorAppointments(),
      ]);
      setPatients(pts);
      setAppointments(appts);
      setNeedsProfile(false);
    } catch {
      setNeedsProfile(true);
    }
  };

  useEffect(() => {
    loadDoctorData();
  }, []);

  useEffect(() => {
    if (!selectedPatientId) {
      setSummary(null);
      return;
    }
    doctorConnectApi
      .getDoctorPatientSummary(selectedPatientId)
      .then((res) => {
        setSummary(res);
        setError(null);
      })
      .catch(() => {
        setSummary(null);
        setError('Patient has not granted data-sharing consent scopes yet.');
      });
  }, [selectedPatientId]);

  const handleCreateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    await doctorConnectApi.upsertProfile({
      full_name: user?.full_name || 'Doctor',
      speciality,
      city: city || undefined,
    });
    await loadDoctorData();
  };

  const handleSaveNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPatientId || !noteText.trim()) return;
    await doctorConnectApi.createConsultationNote(selectedPatientId, {
      notes: noteText.trim(),
      follow_up_instructions: followUpText.trim() || undefined,
    });
    setNoteText('');
    setFollowUpText('');
    const refreshed = await doctorConnectApi.getDoctorPatientSummary(selectedPatientId);
    setSummary(refreshed);
  };

  if (needsProfile) {
    return (
      <form onSubmit={handleCreateProfile} className="max-w-lg bg-white border border-slate-200 rounded-2xl p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Stethoscope className="w-5 h-5 text-[#184e5a]" />
          <h2 className="text-lg font-bold text-slate-900">Complete Your Doctor Profile</h2>
        </div>
        <p className="text-xs text-slate-500">
          Your profile will undergo verification before appearing in patient doctor discovery.
        </p>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Speciality</label>
          <input
            required
            value={speciality}
            onChange={(e) => setSpeciality(e.target.value)}
            className="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">City</label>
          <input
            value={city}
            onChange={(e) => setCity(e.target.value)}
            className="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs"
          />
        </div>
        <button type="submit" className="px-4 py-2 bg-[#184e5a] text-white rounded-xl text-xs font-semibold">
          Save Doctor Profile
        </button>
      </form>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Doctor Connect Workspace</h2>
        <p className="text-xs text-slate-500 mt-0.5">
          Connected patients, consent-filtered medication &amp; adverse-event records, appointments, and consultation notes.
        </p>
      </div>

      {error && (
        <div className="bg-amber-50 border border-amber-200 text-amber-900 rounded-xl p-3 text-xs">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Connected Patients & Pending Requests */}
        <section className="bg-white border border-slate-200 rounded-2xl p-4 space-y-3">
          <div className="flex items-center gap-2">
            <UserCheck className="w-4 h-4 text-[#184e5a]" />
            <h3 className="text-sm font-bold text-slate-900">Patients ({patients.length})</h3>
          </div>
          {patients.length === 0 ? (
            <p className="text-xs text-slate-500">No patient connections yet.</p>
          ) : (
            <div className="space-y-2">
              {patients.map((pt) => (
                <div
                  key={pt.connection_id}
                  className={`border rounded-xl p-3 text-xs space-y-1.5 cursor-pointer ${
                    selectedPatientId === pt.patient_id ? 'border-[#184e5a] bg-slate-50' : 'border-slate-200'
                  }`}
                  onClick={() => pt.connection_status === 'active' && setSelectedPatientId(pt.patient_id)}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-900">{pt.patient_name}</span>
                    <span className="uppercase text-[10px] font-semibold px-2 py-0.5 rounded bg-slate-100">
                      {pt.connection_status}
                    </span>
                  </div>
                  {pt.connection_status === 'pending' ? (
                    <div className="flex gap-2 pt-1">
                      <button
                        onClick={async (e) => {
                          e.stopPropagation();
                          await doctorConnectApi.respondConnection(pt.connection_id, true);
                          await loadDoctorData();
                        }}
                        className="px-2.5 py-1 bg-emerald-700 text-white rounded text-[11px] flex items-center gap-1"
                      >
                        <Check className="w-3 h-3" /> Accept
                      </button>
                      <button
                        onClick={async (e) => {
                          e.stopPropagation();
                          await doctorConnectApi.respondConnection(pt.connection_id, false);
                          await loadDoctorData();
                        }}
                        className="px-2.5 py-1 bg-slate-200 text-slate-700 rounded text-[11px] flex items-center gap-1"
                      >
                        <X className="w-3 h-3" /> Decline
                      </button>
                    </div>
                  ) : (
                    <p className="text-[11px] text-slate-500">
                      Consented: {pt.granted_scopes.length ? pt.granted_scopes.join(', ') : 'None'}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Patient Consent-Filtered Clinical Summary & Notes */}
        <section className="lg:col-span-2 bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
          {!summary ? (
            <p className="text-xs text-slate-500">Select an active connected patient to review authorised records.</p>
          ) : (
            <>
              <div className="flex items-center justify-between">
                <h3 className="text-base font-bold text-slate-900">{summary.patient_name}</h3>
                <span className="text-[11px] bg-emerald-50 text-emerald-800 px-2.5 py-0.5 rounded-full font-semibold">
                  Scopes: {summary.granted_scopes.join(', ')}
                </span>
              </div>

              {summary.medications && (
                <div>
                  <h4 className="text-xs font-bold text-slate-700 mb-1">Authorised Medications ({summary.medications.length})</h4>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {summary.medications.map((m) => (
                      <div key={m.id} className="border border-slate-100 rounded-lg p-2.5 text-xs">
                        <p className="font-bold">{m.name}</p>
                        <p className="text-slate-500">{m.dosage || 'Dose unspecified'} • {m.medication_type}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {summary.adverse_events && (
                <div>
                  <h4 className="text-xs font-bold text-slate-700 mb-1">Suspected Adverse Events ({summary.adverse_events.length})</h4>
                  {summary.adverse_events.map((ae) => (
                    <div key={ae.id} className="text-xs bg-amber-50 border border-amber-200 rounded-lg p-2.5 mb-1.5">
                      <span className="font-bold uppercase text-[10px] mr-2">{ae.severity}</span>
                      {ae.symptoms}
                    </div>
                  ))}
                </div>
              )}

              <form onSubmit={handleSaveNote} className="border-t border-slate-100 pt-3 space-y-2">
                <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
                  <FileText className="w-3.5 h-3.5" /> Add Consultation Note
                </div>
                <textarea
                  required
                  value={noteText}
                  onChange={(e) => setNoteText(e.target.value)}
                  placeholder="Clinical observations & discussion summary..."
                  className="w-full border border-slate-200 rounded-lg p-2 text-xs"
                  rows={2}
                />
                <input
                  value={followUpText}
                  onChange={(e) => setFollowUpText(e.target.value)}
                  placeholder="Follow-up instructions (optional)"
                  className="w-full border border-slate-200 rounded-lg p-2 text-xs"
                />
                <button type="submit" className="px-3 py-1.5 bg-[#184e5a] text-white rounded-lg text-xs font-semibold">
                  Save Consultation Note
                </button>
              </form>
            </>
          )}
        </section>
      </div>

      {/* Doctor Appointments */}
      <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
        <div className="flex items-center gap-2">
          <Calendar className="w-4 h-4 text-[#184e5a]" />
          <h3 className="text-sm font-bold text-slate-900">Appointments ({appointments.length})</h3>
        </div>
        {appointments.length === 0 ? (
          <p className="text-xs text-slate-500">No appointment requests yet.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {appointments.map((a) => (
              <div key={a.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div>
                  <span className="font-semibold">{new Date(a.requested_datetime).toLocaleString()}</span>
                  <span className="text-slate-500 ml-2">({a.consultation_mode}) {a.reason || ''}</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="uppercase text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100">{a.status}</span>
                  {a.status === 'requested' && (
                    <button
                      onClick={async () => {
                        await doctorConnectApi.updateAppointment(a.id, 'confirmed');
                        await loadDoctorData();
                      }}
                      className="px-2.5 py-1 bg-emerald-700 text-white rounded text-[11px]"
                    >
                      Confirm
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
