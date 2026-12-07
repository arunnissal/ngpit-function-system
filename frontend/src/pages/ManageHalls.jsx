import { useState, useEffect, useCallback } from 'react';
import api from '../api';
import Layout from '../components/Layout';
import { unwrapList } from '../utils/pagination';
import { invalidateCache } from '../utils/cache';

export default function ManageHalls() {
  const [halls, setHalls] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [editId, setEditId] = useState(null);
  const [formError, setFormError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [formData, setFormData] = useState({
    hall_name: '',
    capacity: 100,
    location: '',
    facilities: ''
  });

  const fetchHalls = useCallback(async () => {
    try {
      const response = await api.get('halls/', { params: { page_size: 100 } });
      setHalls(unwrapList(response.data));
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    api.get('halls/', { params: { page_size: 100 } })
      .then((response) => {
        if (active) setHalls(unwrapList(response.data));
      })
      .catch((err) => {
        console.error(err);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: name === 'capacity' ? (value === '' ? '' : parseInt(value, 10) || 0) : value
    }));
  };

  const openModal = (hall = null) => {
    setFormError('');
    if (hall) {
      setEditId(hall.id);
      setFormData({
        hall_name: hall.hall_name || '',
        capacity: hall.capacity || 0,
        location: hall.location || '',
        facilities: hall.facilities || ''
      });
    } else {
      setEditId(null);
      setFormData({ hall_name: '', capacity: 100, location: '', facilities: '' });
    }
    setShowModal(true);
  };

  const closeModal = () => {
    setShowModal(false);
    setFormError('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');
    setSubmitting(true);
    try {
      const payload = {
        hall_name: formData.hall_name.trim(),
        capacity: parseInt(formData.capacity, 10),
        location: formData.location.trim(),
        facilities: formData.facilities.trim()
      };
      if (editId) {
        await api.put(`halls/${editId}/`, payload);
      } else {
        await api.post('halls/', payload);
      }
      invalidateCache('halls');
      closeModal();
      fetchHalls();
    } catch (err) {
      console.error(err);
      const errData = err.response?.data;
      if (errData && typeof errData === 'object') {
        setFormError(errData.detail || JSON.stringify(errData));
      } else {
        setFormError('Error saving hall.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (id) => {
    if (window.confirm("Are you sure you want to delete this hall?")) {
      try {
        await api.delete(`halls/${id}/`);
        invalidateCache('halls');
        fetchHalls();
      } catch (err) {
        console.error(err);
        alert(err.response?.data?.detail || 'Error deleting hall.');
      }
    }
  };

  return (
    <Layout title="Manage Seminar Halls">
      <div style={{ maxWidth: '1000px', margin: '0 auto'}}>
        <div style={{ background: 'white', borderRadius: '8px', boxShadow: 'var(--shadow-md)', overflow: 'hidden'}}>
          <div style={{padding: '1.5rem', borderBottom: '1px solid var(--border-color)', display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
            <h3 style={{margin: 0}}>Seminar Halls Directory</h3>
            <button onClick={() => openModal()} className="btn btn-primary" style={{padding: '0.5rem 1rem', fontSize: '0.875rem'}}>+ Add New Hall</button>
          </div>
          
          {loading ? (
            <div style={{padding: '2rem', textAlign: 'center', color: 'var(--text-secondary)'}}>Loading halls...</div>
          ) : halls.length === 0 ? (
            <div style={{padding: '4rem 2rem', textAlign: 'center'}}>
              <p style={{color: 'var(--text-secondary)'}}>No seminar halls found.</p>
            </div>
          ) : (
            <div style={{ overflowX: 'auto' }}>
              <table style={{width: '100%', borderCollapse: 'collapse'}}>
                <thead style={{backgroundColor: 'var(--bg-color)', borderBottom: '1px solid var(--border-color)'}}>
                  <tr>
                    <th style={{padding: '1rem', textAlign: 'left', fontWeight: '600', color: 'var(--text-secondary)'}}>Hall Name</th>
                    <th style={{padding: '1rem', textAlign: 'left', fontWeight: '600', color: 'var(--text-secondary)'}}>Location</th>
                    <th style={{padding: '1rem', textAlign: 'left', fontWeight: '600', color: 'var(--text-secondary)'}}>Capacity</th>
                    <th style={{padding: '1rem', textAlign: 'left', fontWeight: '600', color: 'var(--text-secondary)'}}>Facilities</th>
                    <th style={{padding: '1rem', textAlign: 'center', fontWeight: '600', color: 'var(--text-secondary)'}}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {halls.map(hall => (
                    <tr key={hall.id} style={{borderBottom: '1px solid var(--border-color)'}}>
                      <td style={{padding: '1rem', fontWeight: '500'}}>{hall.hall_name}</td>
                      <td style={{padding: '1rem'}}>{hall.location || 'N/A'}</td>
                      <td style={{padding: '1rem'}}>{hall.capacity} Seats</td>
                      <td style={{padding: '1rem', color: 'var(--text-secondary)', fontSize: '0.875rem'}}>
                        {hall.facilities || 'Standard'}
                      </td>
                      <td style={{padding: '1rem', textAlign: 'center', whiteSpace: 'nowrap'}}>
                        <button onClick={() => openModal(hall)} className="btn btn-outline" style={{padding: '0.2rem 0.5rem', fontSize: '0.75rem', marginRight: '0.5rem'}}>Edit</button>
                        <button onClick={() => handleDelete(hall.id)} className="btn btn-outline" style={{padding: '0.2rem 0.5rem', fontSize: '0.75rem', color: '#ef4444', borderColor: '#ef4444'}}>Delete</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {showModal && (
        <div style={{position: 'fixed', top: 0, left: 0, right: 0, bottom: 0, background: 'rgba(0,0,0,0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000}}>
          <div style={{background: 'white', padding: '2rem', borderRadius: '8px', width: '500px', maxWidth: '90%'}}>
            <h3 style={{marginTop: 0}}>{editId ? 'Edit Hall' : 'Add New Hall'}</h3>
            {formError && (
              <div style={{padding: '0.75rem', background: '#fee2e2', color: '#b91c1c', borderRadius: '4px', marginBottom: '1rem', fontSize: '0.875rem'}}>
                {formError}
              </div>
            )}
            <form onSubmit={handleSubmit}>
              <div style={{marginBottom: '1rem'}}>
                <label className="form-label">Hall Name *</label>
                <input type="text" className="form-input" name="hall_name" value={formData.hall_name} onChange={handleInputChange} required placeholder="e.g. Main Auditorium" />
              </div>
              <div style={{marginBottom: '1rem'}}>
                <label className="form-label">Location *</label>
                <input type="text" className="form-input" name="location" value={formData.location} onChange={handleInputChange} required placeholder="e.g. A Block" />
              </div>
              <div style={{marginBottom: '1rem'}}>
                <label className="form-label">Capacity *</label>
                <input type="number" className="form-input" name="capacity" value={formData.capacity} onChange={handleInputChange} required min="1" />
              </div>
              <div style={{marginBottom: '1rem'}}>
                <label className="form-label">Facilities</label>
                <textarea className="form-input" name="facilities" rows="2" value={formData.facilities} onChange={handleInputChange} placeholder="e.g. AC, Projector, Mic" />
              </div>
              <div style={{display: 'flex', justifyContent: 'flex-end', gap: '1rem', marginTop: '1.5rem'}}>
                <button type="button" onClick={closeModal} className="btn btn-outline" disabled={submitting}>Cancel</button>
                <button type="submit" className="btn btn-primary" disabled={submitting}>{submitting ? 'Saving...' : (editId ? 'Save Changes' : 'Create Hall')}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </Layout>
  );
}
