import { useState, useEffect, useContext } from 'react';
import api from '../api';
import { useNavigate, useParams } from 'react-router-dom';
import Layout from '../components/Layout';
import Stepper from '../components/Stepper';
import { AuthContext } from '../authContextObj';
import { fetchCachedList } from '../utils/cache';

export default function EditRequest() {
  const navigate = useNavigate();
  const { id } = useParams();
  const { user } = useContext(AuthContext);
  const [step, setStep] = useState(1);
  const [halls, setHalls] = useState([]);
  const [submitError, setSubmitError] = useState('');
  const [showConfirmModal, setShowConfirmModal] = useState(false);
  const [requestData, setRequestData] = useState(null);
  const [adminRemarks, setAdminRemarks] = useState('');

  const canEditField = (fieldName) => {
    if (!user) return false;
    if (user.is_superuser) return true;
    if (user.role === 'FACULTY') return true;
    
    if (user.role === 'HOD') {
      const allowed = [
        'function_name', 'function_type', 'start_date', 'end_date', 'number_of_days',
        'time_from', 'time_to', 'type_of_training', 'number_of_students', 'class_name',
        'student_transport_required', 'student_transport_details',
        'organizer_name', 'organizer_contact', 'chief_guest_name', 'chief_guest_designation',
        'chief_guest_organization'
      ];
      return allowed.includes(fieldName);
    }
    
    if (user.role === 'DEAN_COMPUTING') {
      const allowed = ['function_name', 'function_type', 'type_of_training'];
      return allowed.includes(fieldName);
    }
    
    if (user.role === 'MANAGEMENT') {
      const logistics = ['venue', 'guest_house', 'refreshment', 'power_camera', 'memento', 'transport'];
      return logistics.includes(fieldName);
    }
    
    return false;
  };
  
  // Step 1: Basic Function Details
  const [basic, setBasic] = useState({
    function_name: '', function_type: '', start_date: '', end_date: '',
    number_of_days: 1, time_from: '', time_to: '', venue: '', type_of_training: '',
    number_of_students: 0, class_name: '', organizer_name: '', organizer_contact: '',
    chief_guest_name: '', chief_guest_designation: '', chief_guest_organization: '',
    student_transport_required: false, student_transport_details: ''
  });

  // Step 2: Guest House
  const [guest, setGuest] = useState({
    required: false, number_of_persons: 0, from_date: '', to_date: ''
  });

  // Step 3: Refreshment
  const [refreshment, setRefreshment] = useState({
    tea_required: false, coffee_required: false, snacks_required: false,
    required_time: '', payment_through: 'ASSOCIATION', tiffin_count: 0,
    normal_lunch_count: 0, veg_lunch_count: 0, non_veg_lunch_count: 0,
    student_tea_required: false, student_coffee_required: false, student_snacks_required: false,
    student_required_time: '', lunch_required_time: ''
  });

  // Step 4: Power/System
  const [power, setPower] = useState({
    mic_required: false, mic_type: 'Cordless', number_of_mics: 0,
    ac_required: false, projector_required: false, laptop_required: false,
    photographer_required: false, photographer_type: 'LAB_TECHNICIAN'
  });

  // Step 5: Memento
  const [memento, setMemento] = useState({
    required: false, honorarium_worth: '', quantity: 0, dias_seats: 0,
    audience_seats: 0, table_cloths: 0, reception_items: ''
  });

  // Step 6: Transport
  const [transport, setTransport] = useState({
    required: false, date: '', pickup_location: '', pickup_time: '',
    drop_date: '', drop_time: '', drop_location: '', pickup_person_name: '', pickup_person_contact: ''
  });

  const [fetchingHalls, setFetchingHalls] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const hasTiming = Boolean(basic.start_date && basic.time_from && basic.time_to);

    const checkAvailability = async () => {
      setFetchingHalls(true);
      try {
        if (hasTiming) {
          const response = await api.get('halls/available/', {
            params: {
              start_date: basic.start_date,
              end_date: basic.end_date || basic.start_date,
              time_from: basic.time_from,
              time_to: basic.time_to,
              exclude_request_id: id
            },
            signal: controller.signal
          });
          setHalls(response.data);
        } else {
          const list = await fetchCachedList('halls', 'halls/');
          if (!controller.signal.aborted) {
            setHalls(list.map(h => ({ ...h, is_available: true })));
          }
        }
      } catch (err) {
        if (err.name !== 'CanceledError' && err.name !== 'AbortError') {
          console.error("Failed to check hall availability", err);
        }
      } finally {
        if (!controller.signal.aborted) {
          setFetchingHalls(false);
        }
      }
    };

    const delayMs = hasTiming ? 300 : 0;
    const timer = setTimeout(checkAvailability, delayMs);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [basic.start_date, basic.end_date, basic.time_from, basic.time_to, id]);

  useEffect(() => {
    if (id) {
      const fetchRequest = async () => {
        try {
          const res = await api.get(`requests/${id}/`);
          const data = res.data;
          setRequestData(data);
          
          setBasic({
            function_name: data.function_name || '', function_type: data.function_type || '', start_date: data.start_date || '', end_date: data.end_date || '',
            number_of_days: data.number_of_days || 1, time_from: data.time_from || '', time_to: data.time_to || '', venue: data.venue || '', type_of_training: data.type_of_training || '',
            number_of_students: data.number_of_students || 0, class_name: data.class_name || '', organizer_name: data.organizer_name || '', organizer_contact: data.organizer_contact || '',
            chief_guest_name: data.chief_guest_name || '', chief_guest_designation: data.chief_guest_designation || '', chief_guest_organization: data.chief_guest_organization || '',
            student_transport_required: data.student_transport_required || false,
            student_transport_details: data.student_transport_details || ''
          });

          const fallbackEmptyStrings = (obj) => {
            const res = { ...obj };
            for (const key in res) {
              if (res[key] === null) {
                res[key] = '';
              }
            }
            return res;
          };

          if (data.guest_house) setGuest(fallbackEmptyStrings(data.guest_house));
          if (data.refreshment) setRefreshment(fallbackEmptyStrings(data.refreshment));
          if (data.power_camera) setPower(fallbackEmptyStrings(data.power_camera));
          if (data.memento) setMemento(fallbackEmptyStrings(data.memento));
          if (data.transport) setTransport(fallbackEmptyStrings(data.transport));
          
        } catch (err) {
          console.error("Failed to fetch request", err);
        }
      };
      fetchRequest();
    }
  }, [id]);

  const handleNext = (e) => {
    e.preventDefault();
    if (step === 1 && basic.venue) {
      const selectedHall = halls.find(h => h.id.toString() === basic.venue.toString());
      if (selectedHall && parseInt(basic.number_of_students) > selectedHall.capacity) {
        setSubmitError(`Number of students (${basic.number_of_students}) exceeds the maximum capacity of ${selectedHall.hall_name} (${selectedHall.capacity} seats).`);
        return;
      }
    }
    setSubmitError('');
    setStep(prev => prev + 1);
  };

  const handlePrev = () => {
    setStep(prev => prev - 1);
  };

  const triggerConfirmation = (e) => {
    if (e) e.preventDefault();
    setShowConfirmModal(true);
  };

  const handleSubmit = async (resubmitVal = false) => {
    if (submitting) return;
    if (user?.role !== 'FACULTY' && !adminRemarks.trim()) {
      alert("Please provide a reason/remark for this modification.");
      return;
    }
    setSubmitError('');
    setSubmitting(true);
    try {
      const sanitizePayload = (obj) => {
        const sanitized = {};
        const charFields = [
          'function_name', 'function_type', 'type_of_training', 'class_name',
          'student_transport_details',
          'organizer_name', 'organizer_contact', 'chief_guest_name', 'chief_guest_designation', 'chief_guest_organization',
          'pickup_location', 'drop_location', 'pickup_person_name', 'pickup_person_contact',
          'honorarium_worth', 'reception_items', 'mic_type', 'photographer_type', 'payment_through', 'room_type'
        ];

        for (const key in obj) {
          if (obj[key] === "") {
            sanitized[key] = charFields.includes(key) ? "" : null;
          }
          else if (typeof obj[key] === 'object' && obj[key] !== null && !Array.isArray(obj[key])) {
            sanitized[key] = sanitizePayload(obj[key]);
          }
          else {
            sanitized[key] = obj[key];
          }
        }
        return sanitized;
      };

      let payload;
      if (user?.role === 'FACULTY' || user?.is_superuser) {
        payload = sanitizePayload({
          ...basic,
          guest_house: guest,
          refreshment: refreshment,
          power_camera: power,
          memento: memento,
          transport: transport,
          resubmit: resubmitVal,
          remarks: adminRemarks
        });
      } else if (user?.role === 'MANAGEMENT') {
        payload = sanitizePayload({
          venue: basic.venue,
          guest_house: guest,
          refreshment: refreshment,
          power_camera: power,
          memento: memento,
          transport: transport,
          resubmit: false,
          remarks: adminRemarks
        });
      } else {
        // HOD or DEAN_COMPUTING: send only permitted basic fields
        const filteredBasic = {};
        for (const key in basic) {
          if (canEditField(key)) {
            filteredBasic[key] = basic[key];
          }
        }
        payload = sanitizePayload({
          ...filteredBasic,
          resubmit: false,
          remarks: adminRemarks
        });
      }

      await api.put(`requests/${id}/`, payload);
      if (user?.role === 'FACULTY') {
        navigate('/my-requests');
      } else {
        navigate('/approvals');
      }
    } catch (err) {
      console.error(err);
      if (err.response && err.response.data) {
        setSubmitError(JSON.stringify(err.response.data));
      } else {
        setSubmitError("Failed to submit request.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Layout title={`Edit Request #${id}`}>
      <div style={{ maxWidth: '900px', margin: '0 auto', background: 'white', padding: '2rem', borderRadius: '8px', boxShadow: 'var(--shadow-md)'}}>
        
        <Stepper step={step} />

        {requestData?.status === 'RETURNED_FOR_CORRECTION' && (
          <div style={{
            padding: '1.25rem',
            background: '#fffbeb',
            color: '#b45309',
            borderRadius: '6px',
            border: '1px solid #fef3c7',
            marginBottom: '1.5rem',
            fontSize: '0.9rem'
          }}>
            <strong>⚠️ Returned for Correction:</strong> Please address the requested revisions below.
            {requestData.approval_logs && requestData.approval_logs.length > 0 && (
              <div style={{ marginTop: '0.5rem', fontStyle: 'italic', color: '#78350f' }}>
                Comments: &ldquo;{requestData.approval_logs[requestData.approval_logs.length - 1].remarks}&rdquo;
              </div>
            )}
          </div>
        )}

        {submitError && (
          <div style={{padding: '1rem', background: '#fee2e2', color: '#b91c1c', borderRadius: '4px', marginBottom: '1.5rem'}}>
            <strong>Error:</strong> {submitError}
          </div>
        )}

        <form onSubmit={step === 7 ? (e) => { e.preventDefault(); if (user?.role === 'FACULTY') { triggerConfirmation(e); } else { handleSubmit(false); } } : handleNext}>
          
          {step === 1 && (
            <div>
              <h3 style={{color: 'var(--primary-color)', marginBottom: '1.5rem'}}>1. Basic Function Details</h3>
              <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem'}}>
                <div>
                  <label className="form-label">Name of the Function *</label>
                  <input type="text" className="form-input" required value={basic.function_name} onChange={e => setBasic({...basic, function_name: e.target.value})} disabled={!canEditField('function_name')} />
                </div>
                <div>
                  <label className="form-label">Type of Function *</label>
                  <input type="text" className="form-input" required value={basic.function_type} onChange={e => setBasic({...basic, function_type: e.target.value})} disabled={!canEditField('function_type')} />
                </div>
                <div>
                  <label className="form-label">Start Date *</label>
                  <input type="date" className="form-input" required value={basic.start_date} onChange={e => setBasic({...basic, start_date: e.target.value})} disabled={!canEditField('start_date')} />
                </div>
                <div>
                  <label className="form-label">End Date</label>
                  <input type="date" className="form-input" value={basic.end_date} onChange={e => setBasic({...basic, end_date: e.target.value})} disabled={!canEditField('end_date')} />
                </div>
                <div>
                  <label className="form-label">Time From *</label>
                  <input type="time" className="form-input" required value={basic.time_from} onChange={e => setBasic({...basic, time_from: e.target.value})} disabled={!canEditField('time_from')} />
                </div>
                <div>
                  <label className="form-label">Time To *</label>
                  <input type="time" className="form-input" required value={basic.time_to} onChange={e => setBasic({...basic, time_to: e.target.value})} disabled={!canEditField('time_to')} />
                </div>
                <div>
                  <label className="form-label">No. of Days *</label>
                  <input type="number" className="form-input" required min="1" value={basic.number_of_days} onChange={e => setBasic({...basic, number_of_days: e.target.value})} disabled={!canEditField('number_of_days')} />
                </div>
                <div>
                  <label className="form-label">
                    Venue * {fetchingHalls && <span style={{fontSize: '0.8rem', color: 'var(--primary-color)', marginLeft: '0.5rem'}}>(Checking slot availability...)</span>}
                  </label>
                  <select className="form-input" required value={basic.venue} onChange={e => setBasic({...basic, venue: e.target.value})} disabled={!canEditField('venue')}>
                    <option value="">Select Venue...</option>
                    {halls.map(h => {
                      const isOccupied = h.is_available === false;
                      const conflict = h.conflict_details;
                      const label = isOccupied 
                        ? `${h.hall_name} ❌ [Booked: ${conflict?.function_name || 'Occupied'} (${conflict?.time_from?.slice(0,5)} - ${conflict?.time_to?.slice(0,5)})]`
                        : `${h.hall_name} (Capacity: ${h.capacity}) ✅`;
                      return (
                        <option 
                          key={h.id} 
                          value={h.id} 
                          disabled={isOccupied}
                          style={isOccupied ? { color: '#94a3b8', backgroundColor: '#f1f5f9' } : { color: '#0f172a' }}
                        >
                          {label}
                        </option>
                      );
                    })}
                  </select>
                </div>
                <div>
                  <label className="form-label">No. of Students / Class</label>
                  <div style={{display: 'flex', gap: '0.5rem'}}>
                    <input type="number" className="form-input" placeholder="Count" value={basic.number_of_students} onChange={e => setBasic({...basic, number_of_students: e.target.value})} disabled={!canEditField('number_of_students')} />
                    <input type="text" className="form-input" placeholder="Class Name" value={basic.class_name} onChange={e => setBasic({...basic, class_name: e.target.value})} disabled={!canEditField('class_name')} />
                  </div>
                </div>
                <div>
                  <label className="form-label">Type of Training</label>
                  <input type="text" className="form-input" value={basic.type_of_training} onChange={e => setBasic({...basic, type_of_training: e.target.value})} disabled={!canEditField('type_of_training')} />
                </div>
                <div style={{gridColumn: '1 / -1', background: '#f8fafc', padding: '1rem', borderRadius: '8px', border: '1px solid #e2e8f0', marginTop: '0.5rem'}}>
                  <label style={{display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 'bold', marginBottom: '0.5rem', cursor: 'pointer'}}>
                    <input type="checkbox" checked={basic.student_transport_required} onChange={e => setBasic({...basic, student_transport_required: e.target.checked})} disabled={!canEditField('student_transport_required')} />
                    Student Transport Required?
                  </label>
                  {basic.student_transport_required && (
                    <div>
                      <label className="form-label">If Yes, Name of the Stage & No. of Students</label>
                      <input type="text" className="form-input" placeholder="e.g. Coimbatore Junction (40), Sitra (50)" value={basic.student_transport_details} onChange={e => setBasic({...basic, student_transport_details: e.target.value})} disabled={!canEditField('student_transport_details')} />
                    </div>
                  )}
                </div>
              </div>

              <h4 style={{marginTop: '2rem', marginBottom: '1rem'}}>Organizer & Guest Details</h4>
              <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem'}}>
                <div>
                  <label className="form-label">Organizer Name *</label>
                  <input type="text" className="form-input" required value={basic.organizer_name} onChange={e => setBasic({...basic, organizer_name: e.target.value})} disabled={!canEditField('organizer_name')} />
                </div>
                <div>
                  <label className="form-label">Organizer Contact Number *</label>
                  <input type="text" className="form-input" required value={basic.organizer_contact} onChange={e => setBasic({...basic, organizer_contact: e.target.value})} disabled={!canEditField('organizer_contact')} />
                </div>
                <div>
                  <label className="form-label">Chief Guest Name</label>
                  <input type="text" className="form-input" value={basic.chief_guest_name} onChange={e => setBasic({...basic, chief_guest_name: e.target.value})} disabled={!canEditField('chief_guest_name')} />
                </div>
                <div>
                  <label className="form-label">Designation</label>
                  <input type="text" className="form-input" value={basic.chief_guest_designation} onChange={e => setBasic({...basic, chief_guest_designation: e.target.value})} disabled={!canEditField('chief_guest_designation')} />
                </div>
                <div style={{gridColumn: '1 / -1'}}>
                  <label className="form-label">College / Industry</label>
                  <input type="text" className="form-input" value={basic.chief_guest_organization} onChange={e => setBasic({...basic, chief_guest_organization: e.target.value})} disabled={!canEditField('chief_guest_organization')} />
                </div>
              </div>
            </div>
          )}

          {step === 2 && (
            <fieldset style={{ border: 'none', padding: 0, margin: 0 }} disabled={!canEditField('guest_house')}>
              <h3 style={{color: 'var(--primary-color)', marginBottom: '1.5rem'}}>2. Guest House Requirement</h3>
              <div style={{marginBottom: '1.5rem'}}>
                <label style={{display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 'bold'}}>
                  <input type="checkbox" checked={guest.required} onChange={e => setGuest({...guest, required: e.target.checked})} />
                  Guest House Required?
                </label>
              </div>
              {guest.required && (
                <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', padding: '1rem', background: '#f8fafc', borderRadius: '8px'}}>
                  <div style={{gridColumn: '1 / -1'}}>
                    <label className="form-label">Number of Persons</label>
                    <input type="number" className="form-input" value={guest.number_of_persons} onChange={e => setGuest({...guest, number_of_persons: e.target.value})} />
                  </div>
                  <div>
                    <label className="form-label">From Date</label>
                    <input type="date" className="form-input" value={guest.from_date} onChange={e => setGuest({...guest, from_date: e.target.value})} />
                  </div>
                  <div>
                    <label className="form-label">To Date</label>
                    <input type="date" className="form-input" value={guest.to_date} onChange={e => setGuest({...guest, to_date: e.target.value})} />
                  </div>
                </div>
              )}
            </fieldset>
          )}

          {step === 3 && (
            <fieldset style={{ border: 'none', padding: 0, margin: 0 }} disabled={!canEditField('refreshment')}>
              <h3 style={{color: 'var(--primary-color)', marginBottom: '1.5rem'}}>3. Refreshment / Lunch Requirement</h3>
              
              <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '2rem', marginBottom: '2rem'}}>
                {/* Guest Refreshment */}
                <div style={{background: '#f8fafc', padding: '1.5rem', borderRadius: '8px', border: '1px solid #e2e8f0'}}>
                  <h4 style={{margin: '0 0 1rem 0', color: 'var(--primary-color)'}}>Guest Refreshment</h4>
                  <div style={{display: 'flex', flexDirection: 'column', gap: '0.5rem', marginBottom: '1.5rem'}}>
                    <label style={{cursor: 'pointer'}}><input type="checkbox" checked={refreshment.tea_required} onChange={e => setRefreshment({...refreshment, tea_required: e.target.checked})} /> Tea</label>
                    <label style={{cursor: 'pointer'}}><input type="checkbox" checked={refreshment.coffee_required} onChange={e => setRefreshment({...refreshment, coffee_required: e.target.checked})} /> Coffee</label>
                    <label style={{cursor: 'pointer'}}><input type="checkbox" checked={refreshment.snacks_required} onChange={e => setRefreshment({...refreshment, snacks_required: e.target.checked})} /> Snacks</label>
                  </div>
                  <label className="form-label">Required Time</label>
                  <input type="time" className="form-input" value={refreshment.required_time} onChange={e => setRefreshment({...refreshment, required_time: e.target.value})} />
                </div>

                {/* Student Refreshment */}
                <div style={{background: '#f8fafc', padding: '1.5rem', borderRadius: '8px', border: '1px solid #e2e8f0'}}>
                  <h4 style={{margin: '0 0 1rem 0', color: 'var(--primary-color)'}}>Student Refreshment</h4>
                  <div style={{display: 'flex', flexDirection: 'column', gap: '0.5rem', marginBottom: '1.5rem'}}>
                    <label style={{cursor: 'pointer'}}><input type="checkbox" checked={refreshment.student_tea_required} onChange={e => setRefreshment({...refreshment, student_tea_required: e.target.checked})} /> Tea</label>
                    <label style={{cursor: 'pointer'}}><input type="checkbox" checked={refreshment.student_coffee_required} onChange={e => setRefreshment({...refreshment, student_coffee_required: e.target.checked})} /> Coffee</label>
                    <label style={{cursor: 'pointer'}}><input type="checkbox" checked={refreshment.student_snacks_required} onChange={e => setRefreshment({...refreshment, student_snacks_required: e.target.checked})} /> Snacks</label>
                  </div>
                  <label className="form-label">Required Time</label>
                  <input type="time" className="form-input" value={refreshment.student_required_time} onChange={e => setRefreshment({...refreshment, student_required_time: e.target.value})} />
                </div>
              </div>

              <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '2rem', marginBottom: '2rem'}}>
                <div>
                  <label className="form-label">Payment Through</label>
                  <select className="form-input" value={refreshment.payment_through} onChange={e => setRefreshment({...refreshment, payment_through: e.target.value})}>
                    <option value="ASSOCIATION">Association Account</option>
                    <option value="INSTITUTION">Institution Account</option>
                  </select>
                </div>
                <div>
                  <label className="form-label">Lunch Delivery Required Time</label>
                  <input type="time" className="form-input" value={refreshment.lunch_required_time} onChange={e => setRefreshment({...refreshment, lunch_required_time: e.target.value})} />
                </div>
              </div>

              <h4 style={{marginTop: '2rem', marginBottom: '1rem'}}>Exact Numbers</h4>
              <div style={{display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '1rem'}}>
                <div>
                  <label className="form-label">Tiffin</label>
                  <input type="number" className="form-input" value={refreshment.tiffin_count} onChange={e => setRefreshment({...refreshment, tiffin_count: e.target.value})} />
                </div>
                <div>
                  <label className="form-label">Normal Lunch</label>
                  <input type="number" className="form-input" value={refreshment.normal_lunch_count} onChange={e => setRefreshment({...refreshment, normal_lunch_count: e.target.value})} />
                </div>
                <div>
                  <label className="form-label">Special Lunch (Veg)</label>
                  <input type="number" className="form-input" value={refreshment.veg_lunch_count} onChange={e => setRefreshment({...refreshment, veg_lunch_count: e.target.value})} />
                </div>
                <div>
                  <label className="form-label">Special (Non-Veg)</label>
                  <input type="number" className="form-input" value={refreshment.non_veg_lunch_count} onChange={e => setRefreshment({...refreshment, non_veg_lunch_count: e.target.value})} />
                </div>
              </div>
            </fieldset>
          )}

          {step === 4 && (
            <fieldset style={{ border: 'none', padding: 0, margin: 0 }} disabled={!canEditField('power_camera')}>
              <h3 style={{color: 'var(--primary-color)', marginBottom: '1.5rem'}}>4. Power / System / Camera Requirement</h3>
              <div style={{display: 'flex', flexDirection: 'column', gap: '1.5rem'}}>
                <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', alignItems: 'center'}}>
                   <label style={{fontWeight: 'bold'}}><input type="checkbox" checked={power.mic_required} onChange={e => setPower({...power, mic_required: e.target.checked})} /> Mic Arrangement Required?</label>
                  {power.mic_required && (
                    <div style={{display: 'flex', gap: '0.5rem'}}>
                       <input type="text" className="form-input" placeholder="Type" value={power.mic_type} onChange={e => setPower({...power, mic_type: e.target.value})} />
                      <input type="number" className="form-input" style={{width: '80px'}} value={power.number_of_mics} onChange={e => setPower({...power, number_of_mics: e.target.value})} />
                    </div>
                  )}
                </div>
                <div style={{display: 'flex', gap: '2rem'}}>
                  <label style={{fontWeight: 'bold'}}><input type="checkbox" checked={power.ac_required} onChange={e => setPower({...power, ac_required: e.target.checked})} /> A/C Arrangement</label>
                  <label style={{fontWeight: 'bold'}}><input type="checkbox" checked={power.projector_required} onChange={e => setPower({...power, projector_required: e.target.checked})} /> LCD Projector</label>
                  <label style={{fontWeight: 'bold'}}><input type="checkbox" checked={power.laptop_required} onChange={e => setPower({...power, laptop_required: e.target.checked})} /> Laptop</label>
                </div>
                <div style={{gridColumn: '1 / -1', display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', alignItems: 'center'}}>
                  <label style={{fontWeight: 'bold'}}><input type="checkbox" checked={power.photographer_required} onChange={e => setPower({...power, photographer_required: e.target.checked})} /> Photograph Facility Required?</label>
                  {power.photographer_required && (
                    <div>
                      <select className="form-input" value={power.photographer_type} onChange={e => setPower({...power, photographer_type: e.target.value})}>
                        <option value="LAB_TECHNICIAN">Lab Technician</option>
                        <option value="OFFICIAL">Official Photographer</option>
                      </select>
                    </div>
                  )}
                </div>
              </div>
            </fieldset>
          )}

          {step === 5 && (
            <fieldset style={{ border: 'none', padding: 0, margin: 0 }} disabled={!canEditField('memento')}>
              <h3 style={{color: 'var(--primary-color)', marginBottom: '1.5rem'}}>5. Memento / Seating / Reception</h3>
              <div style={{marginBottom: '1.5rem'}}>
                <label style={{fontWeight: 'bold'}}><input type="checkbox" checked={memento.required} onChange={e => setMemento({...memento, required: e.target.checked})} /> Memento / Honorarium for Chief Guest?</label>
              </div>
              {memento.required && (
                <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', marginBottom: '2rem'}}>
                  <div>
                    <label className="form-label">Worth of (Rs)</label>
                    <input type="text" className="form-input" value={memento.honorarium_worth} onChange={e => setMemento({...memento, honorarium_worth: e.target.value})} />
                  </div>
                  <div>
                    <label className="form-label">Quantity</label>
                    <input type="number" className="form-input" value={memento.quantity} onChange={e => setMemento({...memento, quantity: e.target.value})} />
                  </div>
                </div>
              )}
              
              <h4 style={{marginBottom: '1rem'}}>No. of Seating Arrangements</h4>
              <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem', marginBottom: '1.5rem'}}>
                <div>
                  <label className="form-label">a) Dias</label>
                  <input type="number" className="form-input" value={memento.dias_seats} onChange={e => setMemento({...memento, dias_seats: e.target.value})} />
                </div>
                <div>
                  <label className="form-label">b) Audience</label>
                  <input type="number" className="form-input" value={memento.audience_seats} onChange={e => setMemento({...memento, audience_seats: e.target.value})} />
                </div>
                <div>
                  <label className="form-label">No. of Table Cloths</label>
                  <input type="number" className="form-input" value={memento.table_cloths} onChange={e => setMemento({...memento, table_cloths: e.target.value})} />
                </div>
              </div>
              <div>
                <label className="form-label">Reception Item Requirements</label>
                <textarea 
                  className="form-input" 
                  rows="3" 
                  value={memento.reception_items} 
                  onChange={e => setMemento({...memento, reception_items: e.target.value})}
                  placeholder="e.g., Flower Bouquet (3), Shawls (3), Welcome Kit (3), Name Plates (8), Drinking Water Bottles (300), Podium Decoration, Stage Floral Decoration"
                ></textarea>
              </div>
            </fieldset>
          )}

          {step === 6 && (
            <fieldset style={{ border: 'none', padding: 0, margin: 0 }} disabled={!canEditField('transport')}>
              <h3 style={{color: 'var(--primary-color)', marginBottom: '1.5rem'}}>6. Transport Requirement</h3>
              <div style={{marginBottom: '1.5rem'}}>
                <label style={{fontWeight: 'bold'}}><input type="checkbox" checked={transport.required} onChange={e => setTransport({...transport, required: e.target.checked})} /> Transport Required?</label>
              </div>
              {transport.required && (
                <div>
                  <h4 style={{marginBottom: '1rem', color: 'var(--text-secondary)'}}>Pickup Details</h4>
                  <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem', marginBottom: '2rem'}}>
                    <div>
                      <label className="form-label">Date</label>
                      <input type="date" className="form-input" value={transport.date} onChange={e => setTransport({...transport, date: e.target.value})} />
                    </div>
                    <div>
                      <label className="form-label">Time</label>
                      <input type="time" className="form-input" value={transport.pickup_time} onChange={e => setTransport({...transport, pickup_time: e.target.value})} />
                    </div>
                    <div>
                      <label className="form-label">Location</label>
                      <input type="text" className="form-input" value={transport.pickup_location} onChange={e => setTransport({...transport, pickup_location: e.target.value})} />
                    </div>
                  </div>

                  <h4 style={{marginBottom: '1rem', color: 'var(--text-secondary)'}}>Drop Details</h4>
                  <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem', marginBottom: '2rem'}}>
                    <div>
                      <label className="form-label">Date</label>
                      <input type="date" className="form-input" value={transport.drop_date} onChange={e => setTransport({...transport, drop_date: e.target.value})} />
                    </div>
                    <div>
                      <label className="form-label">Time</label>
                      <input type="time" className="form-input" value={transport.drop_time} onChange={e => setTransport({...transport, drop_time: e.target.value})} />
                    </div>
                    <div>
                      <label className="form-label">Location</label>
                      <input type="text" className="form-input" value={transport.drop_location} onChange={e => setTransport({...transport, drop_location: e.target.value})} />
                    </div>
                  </div>

                  <h4 style={{marginBottom: '1rem', color: 'var(--text-secondary)'}}>Contact Person (Driver No)</h4>
                  <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem'}}>
                    <div>
                      <label className="form-label">Name</label>
                      <input type="text" className="form-input" value={transport.pickup_person_name} onChange={e => setTransport({...transport, pickup_person_name: e.target.value})} />
                    </div>
                    <div>
                      <label className="form-label">Contact Number</label>
                      <input type="text" className="form-input" value={transport.pickup_person_contact} onChange={e => setTransport({...transport, pickup_person_contact: e.target.value})} />
                    </div>
                  </div>
                </div>
              )}
            </fieldset>
          )}

          {step === 7 && (
            <div style={{textAlign: 'center', padding: '2rem'}}>
              <div style={{fontSize: '4rem', marginBottom: '1rem'}}>📝</div>
              <h2>Ready to Update?</h2>
              <p style={{color: 'var(--text-secondary)', marginBottom: '2rem'}}>
                You have updated the sections. Click the button below to review your details and save the updated requirements.
              </p>
              
              <div style={{background: '#f8fafc', border: '1px solid #e2e8f0', padding: '1.5rem', borderRadius: '8px', textAlign: 'left', marginBottom: '2rem'}}>
                <h4 style={{margin: '0 0 1rem 0', color: 'var(--primary-color)', borderBottom: '2px solid var(--border-color)', paddingBottom: '0.5rem'}}>Full Request Summary</h4>
                
                <div className="form-grid-2">
                  <div>
                    <h5 style={{ color: 'var(--text-secondary)' }}>Basic Details</h5>
                    <ul style={{ listStyleType: 'none', padding: 0, margin: 0, fontSize: '0.875rem' }}>
                      <li><strong>Function:</strong> {basic.function_name} ({basic.function_type})</li>
                      <li><strong>Dates:</strong> {basic.start_date} to {basic.end_date || basic.start_date} ({basic.number_of_days} days)</li>
                      <li><strong>Timing:</strong> {basic.time_from} - {basic.time_to}</li>
                      <li><strong>Venue:</strong> {halls.find(h => h.id.toString() === basic.venue?.toString())?.hall_name || 'None'}</li>
                      <li><strong>Students / Class:</strong> {basic.number_of_students} / {basic.class_name || 'N/A'}</li>
                      <li><strong>Organizer:</strong> {basic.organizer_name} ({basic.organizer_contact})</li>
                      <li><strong>Chief Guest:</strong> {basic.chief_guest_name} - {basic.chief_guest_designation}</li>
                    </ul>
                  </div>

                  <div>
                    <h5 style={{ color: 'var(--text-secondary)' }}>Resource Requirements</h5>
                    <ul style={{ listStyleType: 'none', padding: 0, margin: 0, fontSize: '0.875rem' }}>
                      {guest.required && <li><strong>Guest House:</strong> {guest.number_of_persons || 0} person(s) ({guest.from_date || 'N/A'} to {guest.to_date || 'N/A'})</li>}
                      {(refreshment.tea_required || refreshment.coffee_required || refreshment.snacks_required || refreshment.student_tea_required || refreshment.student_coffee_required || refreshment.student_snacks_required || refreshment.tiffin_count > 0 || refreshment.normal_lunch_count > 0 || refreshment.veg_lunch_count > 0 || refreshment.non_veg_lunch_count > 0) && (
                        <li>
                          <strong>Refreshments / Meals:</strong>{' '}
                          {[
                            refreshment.tea_required && 'Guest Tea',
                            refreshment.coffee_required && 'Guest Coffee',
                            refreshment.snacks_required && 'Guest Snacks',
                            refreshment.student_tea_required && 'Student Tea',
                            refreshment.student_coffee_required && 'Student Coffee',
                            refreshment.student_snacks_required && 'Student Snacks',
                            refreshment.tiffin_count > 0 && `Tiffin (${refreshment.tiffin_count})`,
                            refreshment.normal_lunch_count > 0 && `Normal Lunch (${refreshment.normal_lunch_count})`,
                            refreshment.veg_lunch_count > 0 && `Veg Lunch (${refreshment.veg_lunch_count})`,
                            refreshment.non_veg_lunch_count > 0 && `Non-Veg Lunch (${refreshment.non_veg_lunch_count})`,
                          ].filter(Boolean).join(', ')}
                        </li>
                      )}
                      {(power.mic_required || power.ac_required || power.projector_required || power.laptop_required || power.photographer_required) && (
                        <li>
                          <strong>Power/Audio:</strong>{' '}
                          {[
                            power.mic_required && `Mic: ${power.mic_type || 'Standard'} (Qty: ${power.number_of_mics || 0})`,
                            power.ac_required && 'A/C',
                            power.projector_required && 'Projector',
                            power.laptop_required && 'Laptop',
                            power.photographer_required && `Photographer (${power.photographer_type})`,
                          ].filter(Boolean).join(', ')}
                        </li>
                      )}
                      {memento.required && <li><strong>Memento:</strong> {memento.quantity}x (Rs. {memento.honorarium_worth})</li>}
                      {transport.required && <li><strong>Transport:</strong> Pickup: {transport.pickup_location} @ {transport.pickup_time}</li>}
                    </ul>
                  </div>
                </div>

                {(memento.reception_items) && (
                  <div style={{marginTop: '1rem', paddingTop: '1rem', borderTop: '1px solid var(--border-color)'}}>
                    <h5 style={{ color: 'var(--text-secondary)', marginBottom: '0.5rem' }}>Reception & Other Details</h5>
                    <p style={{fontSize: '0.875rem', margin: 0}}><strong>Reception Items:</strong> {memento.reception_items}</p>
                    <p style={{fontSize: '0.875rem', margin: 0}}><strong>Seating:</strong> Dias ({memento.dias_seats}), Audience ({memento.audience_seats}), Table Cloths ({memento.table_cloths})</p>
                  </div>
                )}
                {user?.role !== 'FACULTY' && (
                  <div style={{ marginTop: '2rem', padding: '1.5rem', background: '#fffbeb', borderRadius: '8px', border: '1px solid #fef3c7', textAlign: 'left' }}>
                    <h4 style={{ margin: '0 0 0.5rem 0', color: '#b45309' }}>Administrative Audit Remarks</h4>
                    <label style={{ display: 'block', marginBottom: '0.5rem', fontSize: '0.875rem', fontWeight: 'bold' }}>
                      Reason for Modification *
                    </label>
                    <textarea
                      className="form-input"
                      rows="3"
                      value={adminRemarks}
                      onChange={(e) => setAdminRemarks(e.target.value)}
                      placeholder="Please document the reason for modifying the request requirements..."
                      style={{ background: '#fff', width: '100%', borderColor: '#fef3c7' }}
                      required
                    />
                  </div>
                )}
              </div>

            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: '2rem', paddingTop: '2rem', borderTop: '1px solid var(--border-color)' }}>
            <button type="button" onClick={handlePrev} className="btn btn-outline" disabled={step === 1}>
              &larr; Previous
            </button>
            
            {step < 7 ? (
              <button type="submit" className="btn btn-primary">
                Next Step &rarr;
              </button>
            ) : (
              <div style={{ display: 'flex', gap: '1rem' }}>
                {user?.role === 'FACULTY' ? (
                  <>
                    <button type="button" disabled={submitting} onClick={() => handleSubmit(false)} className="btn btn-outline" style={{ borderColor: 'var(--primary-color)', color: 'var(--primary-color)' }}>
                      {submitting ? 'Saving...' : '💾 Save Draft'}
                    </button>
                    {requestData?.status === 'RETURNED_FOR_CORRECTION' ? (
                      <button type="button" disabled={submitting} onClick={() => handleSubmit(true)} className="btn" style={{ background: '#f59e0b', color: 'white' }}>
                        {submitting ? 'Submitting...' : '🚀 Resubmit Request'}
                      </button>
                    ) : (
                      <button type="button" disabled={submitting} onClick={triggerConfirmation} className="btn" style={{ background: '#10b981', color: 'white' }}>
                        🚀 Confirm & Submit
                      </button>
                    )}
                  </>
                ) : (
                  <button type="button" disabled={submitting} onClick={() => handleSubmit(false)} className="btn" style={{ background: '#10b981', color: 'white' }}>
                    {submitting ? 'Saving...' : '💾 Save Modifications'}
                  </button>
                )}
              </div>
            )}
          </div>
        </form>
      </div>

      {showConfirmModal && (
        <div style={{position: 'fixed', top: 0, left: 0, right: 0, bottom: 0, background: 'rgba(0,0,0,0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000}}>
          <div style={{background: 'white', padding: '2rem', borderRadius: '8px', width: '500px', maxWidth: '90%', textAlign: 'left'}}>
            <h3 style={{color: 'var(--primary-color)', marginBottom: '1rem'}}>Confirm Updates</h3>
            <div style={{background: '#fef3c7', color: '#92400e', padding: '1rem', borderRadius: '6px', marginBottom: '1.5rem', fontSize: '0.875rem', lineHeight: '1.5'}}>
              <strong>Regulations & Final Warning:</strong>
              <ul style={{margin: '0.5rem 0 0 1.5rem', padding: 0}}>
                <li>I declare that the updated details provided above are true and accurate.</li>
                <li>Any additional resources requested here are subject to further approval.</li>
              </ul>
            </div>
            <p style={{marginBottom: '2rem'}}>Are you absolutely sure you want to save these changes?</p>
            <div style={{display: 'flex', justifyContent: 'flex-end', gap: '1rem'}}>
              <button disabled={submitting} onClick={() => setShowConfirmModal(false)} className="btn btn-outline">Go Back</button>
              <button disabled={submitting} onClick={() => handleSubmit(true)} className="btn" style={{background: '#10b981', color: 'white'}}>{submitting ? 'Submitting...' : 'I Agree, Save & Submit'}</button>
            </div>
          </div>
        </div>
      )}
    </Layout>
  );
}
