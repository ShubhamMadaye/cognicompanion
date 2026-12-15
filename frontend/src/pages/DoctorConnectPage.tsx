import React, { useEffect, useState } from 'react';
import { Calendar, MessageSquare, Search, Stethoscope, UserPlus } from 'lucide-react';
import { usePatient } from '../context/PatientContext';
import {
  AppointmentItem,
  doctorConnectApi,
  DoctorConnectionItem,
  DoctorProfile,
  WhatsAppLogItem,
} from '../api/doctorConnect';

export const DoctorConnectPage: React.FC = () => {
  const { selectedPatient } = usePatient();
  const [doctors, setDoctors] = useState<DoctorProfile[]>([]);
  const [connections, setConnections] = useState<DoctorConnectionItem[]>([]);
  const [appointments, setAppointments] = useState<AppointmentItem[]>([]);
  const [waLogs, setWaLogs] = useState<WhatsAppLogItem[]>([]);
  const [searchQ, setSearchQ] = useState('');
  const [inviteName, setInviteName] = useState('');
  const [invitePhone, setInvitePhone] = useState('');
  const [message, setMessage] = useState<string | null>(null);

  const loadAll = async () => {
    if (!selectedPatient?.id) return;
    const [docs, conns, appts, logs] = await Promise.all([
      doctorConnectApi.discoverDoctors(searchQ),
      doctorConnectApi.listPatientConnections(selectedPatient.id),
      doctorConnectApi.listPatientAppointments(selectedPatient.id),
      doctorConnectApi.listWhatsAppLogs(selectedPatient.id),
    ]);
    setDoctors(docs);
    setConnections(conns);
    setAppointments(appts);
    setWaLogs(logs);
  };

  useEffect(() => {
    loadAll();
  }, [selectedPatient?.id]);

  if (!selectedPatient) {
    return <div className="p-6 text-sm text-slate-500">Select a patient to manage Doctor Connect &amp; WhatsApp updates.</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Doctor Connect &amp; WhatsApp Coordination</h2>
        <p className="text-xs text-slate-500 mt-0.5">
          Connect verified doctors or invite the patient&apos;s existing family doctor, coordinate appointments, and view WhatsApp notification logs.
        </p>
      </div>

      {message && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-xl p-3 text-xs font-medium">
          {message}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Discover Verified Doctors */}
        <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Stethoscope className="w-4 h-4 text-[#184e5a]" />
            <h3 className="text-sm font-bold text-slate-900">Find Verified Doctors</h3>
          </div>
          <div className="flex gap-2">
            <input
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              placeholder="Search by doctor name..."
              className="flex-1 border border-slate-200 rounded-lg px-3 py-1.5 text-xs"
            />
            <button onClick={loadAll} className="px-3 py-1.5 bg-slate-900 text-white rounded-lg text-xs flex items-center gap-1">
              <Search className="w-3.5 h-3.5" /> Search
            </button>
          </div>
          {doctors.length === 0 ? (
            <p className="text-xs text-slate-500">No verified doctors found matching your search.</p>
          ) : (
            <div className="space-y-2">
              {doctors.map((d) => (
                <div key={d.id} className="border border-slate-100 rounded-xl p-3 flex items-center justify-between text-xs">
                  <div>
                    <p className="font-bold text-slate-900">{d.full_name}</p>
                    <p className="text-slate-500">{d.speciality} {d.city ? `• ${d.city}` : ''}</p>
                  </div>
                  <button
                    onClick={async () => {
                      await doctorConnectApi.requestConnection(selectedPatient.id, d.id);
                      setMessage(`Connection request sent to ${d.full_name}.`);
                      await loadAll();
                    }}
                    className="px-3 py-1.5 bg-[#184e5a] text-white rounded-lg text-[11px] font-semibold"
                  >
                    Connect
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Invite Existing Family Doctor */}
        <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <UserPlus className="w-4 h-4 text-[#184e5a]" />
            <h3 className="text-sm font-bold text-slate-900">Invite Existing Family Doctor</h3>
          </div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!inviteName.trim()) return;
              await doctorConnectApi.inviteDoctor(selectedPatient.id, inviteName.trim(), invitePhone.trim());
              setMessage(`Invitation recorded for ${inviteName.trim()}.`);
              setInviteName('');
              setInvitePhone('');
              await loadAll();
            }}
            className="space-y-2.5"
          >
            <input
              required
              value={inviteName}
              onChange={(e) => setInviteName(e.target.value)}
              placeholder="Doctor's full name"
              className="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs"
            />
            <input
              value={invitePhone}
              onChange={(e) => setInvitePhone(e.target.value)}
              placeholder="WhatsApp phone (e.g. +919876543210)"
              className="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs"
            />
            <button type="submit" className="px-4 py-2 bg-[#184e5a] text-white rounded-lg text-xs font-semibold">
              Send Invitation
            </button>
          </form>

          <div className="pt-2 border-t border-slate-100">
            <h4 className="text-xs font-bold text-slate-700 mb-1.5">Current Connections ({connections.length})</h4>
            {connections.map((c) => (
              <div key={c.id} className="text-xs flex justify-between py-1">
                <span>{c.doctor_profile?.full_name || c.invited_doctor_name}</span>
                <span className="uppercase text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100">{c.status}</span>
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Appointments & WhatsApp Logs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-2">
          <div className="flex items-center gap-2">
            <Calendar className="w-4 h-4 text-[#184e5a]" />
            <h3 className="text-sm font-bold text-slate-900">Appointments ({appointments.length})</h3>
          </div>
          {appointments.length === 0 ? (
            <p className="text-xs text-slate-500">No appointments scheduled.</p>
          ) : (
            appointments.map((a) => (
              <div key={a.id} className="text-xs border border-slate-100 rounded-lg p-2.5 flex justify-between">
                <span>{a.doctor_profile?.full_name || 'Doctor'} — {new Date(a.requested_datetime).toLocaleString()}</span>
                <span className="uppercase text-[10px] font-bold">{a.status}</span>
              </div>
            ))
          )}
        </section>

        <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-2">
          <div className="flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-emerald-700" />
            <h3 className="text-sm font-bold text-slate-900">WhatsApp Notification Logs ({waLogs.length})</h3>
          </div>
          {waLogs.length === 0 ? (
            <p className="text-xs text-slate-500">No WhatsApp notifications sent yet.</p>
          ) : (
            waLogs.slice(0, 8).map((l) => (
              <div key={l.id} className="text-[11px] bg-slate-50 rounded-lg p-2.5 space-y-0.5">
                <div className="flex justify-between font-semibold">
                  <span>{l.event_type} ({l.recipient_phone})</span>
                  <span className="uppercase text-[10px] text-emerald-700">{l.delivery_status}</span>
                </div>
                <p className="text-slate-600">{l.message_body}</p>
              </div>
            ))
          )}
        </section>
      </div>
    </div>
  );
};
