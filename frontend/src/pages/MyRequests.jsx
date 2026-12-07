import { useState, useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import api from '../api';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';
import { getAcademicYear, getSemester, getSemesterLabel, getAcademicYearsList } from '../utils/academicCalendar';
import { unwrapList } from '../utils/pagination';

export default function MyRequests() {
  const [searchParams] = useSearchParams();
  const filterParam = searchParams.get('filter');
  const navigate = useNavigate();
  
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [hasPrev, setHasPrev] = useState(false);
  const [currentFilter, setCurrentFilter] = useState(filterParam || 'ALL');
  const [selectedAY, setSelectedAY] = useState('');
  const [selectedSem, setSelectedSem] = useState('');

  useEffect(() => {
    let active = true;
    api.get('requests/', { params: { page, page_size: 25 } })
      .then((response) => {
        if (!active) return;
        const list = unwrapList(response.data);
        setRequests(list);
        setTotalCount(response.data?.count ?? list.length);
        setHasNext(Boolean(response.data?.next));
        setHasPrev(Boolean(response.data?.previous));
      })
      .catch((err) => {
        console.error(err);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [page]);

  const handlePageChange = (nextPage) => {
    setLoading(true);
    setPage(nextPage);
  };

  const filteredRequests = requests.filter(req => {
    if (selectedAY && getAcademicYear(req.start_date) !== selectedAY) return false;
    if (selectedSem && getSemester(req.start_date) !== selectedSem) return false;
    if (currentFilter === 'ALL') return true;
    if (currentFilter === 'APPROVED') return req.status === 'APPROVED';
    if (currentFilter === 'REJECTED') return req.status === 'REJECTED' || req.status === 'CANCELLED';
    if (currentFilter === 'RETURNED') return req.status === 'RETURNED_FOR_CORRECTION';
    if (currentFilter === 'PENDING') {
      return ['PENDING_HOD', 'PENDING_DEAN', 'PENDING_MANAGEMENT', 'PENDING_PRINCIPAL', 'PENDING_FINAL_CONFIRMATION', 'RETURNED_FOR_CORRECTION'].includes(req.status);
    }
    return true;
  });

  const handleDownloadPDF = async (reqId) => {
    try {
      const response = await api.get(`requests/${reqId}/generate_pdf/`, {
        responseType: 'blob'
      });
      const blob = new Blob([response.data], { type: 'application/pdf' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `function_request_${reqId}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Failed to download PDF", err);
      alert("Could not generate PDF. Please try again.");
    }
  };

  return (
    <Layout title="My Requests">
      <div style={{ maxWidth: '1000px', margin: '0 auto'}}>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '2rem'}}>
          <h2>Track Requests</h2>
          <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
            <select 
              value={selectedAY} 
              onChange={(e) => setSelectedAY(e.target.value)}
              className="form-input"
              style={{width: '180px'}}
            >
              <option value="">All Academic Years</option>
              {getAcademicYearsList(requests).map(ay => (
                <option key={ay} value={ay}>AY {ay}</option>
              ))}
            </select>

            <select 
              value={selectedSem} 
              onChange={(e) => setSelectedSem(e.target.value)}
              className="form-input"
              style={{width: '180px'}}
            >
              <option value="">All Semesters</option>
              <option value="ODD">Odd Semester (Jun-Dec)</option>
              <option value="EVEN">Even Semester (Dec-May)</option>
            </select>

            <select 
              value={currentFilter} 
              onChange={(e) => setCurrentFilter(e.target.value)}
              className="form-input"
              style={{width: '160px'}}
            >
              <option value="ALL">All Statuses</option>
              <option value="PENDING">Pending</option>
              <option value="RETURNED">Returned for Correction</option>
              <option value="APPROVED">Approved</option>
              <option value="REJECTED">Rejected / Cancelled</option>
            </select>
          </div>
        </div>

          <div style={{ background: 'white', borderRadius: '8px', boxShadow: 'var(--shadow-md)', overflow: 'hidden'}}>
            {loading ? (
              <div style={{padding: '2rem', textAlign: 'center', color: 'var(--text-secondary)'}}>Loading requests...</div>
            ) : filteredRequests.length === 0 ? (
              <div style={{padding: '4rem 2rem', textAlign: 'center'}}>
                <div style={{fontSize: '3rem', marginBottom: '1rem'}}>📄</div>
                <h3 style={{color: 'var(--text-primary)'}}>No requests found</h3>
                <p style={{color: 'var(--text-secondary)'}}>You haven't submitted any function requests yet matching the selected filters.</p>
              </div>
            ) : (
              <div className="table-responsive">
              <table style={{width: '100%', borderCollapse: 'collapse'}}>
                <thead style={{backgroundColor: 'var(--bg-color)', borderBottom: '1px solid var(--border-color)'}}>
                  <tr>
                    <th style={{padding: '1rem', textAlign: 'left', fontWeight: '600', color: 'var(--text-secondary)'}}>ID</th>
                    <th style={{padding: '1rem', textAlign: 'left', fontWeight: '600', color: 'var(--text-secondary)'}}>Function Name</th>
                    <th style={{padding: '1rem', textAlign: 'left', fontWeight: '600', color: 'var(--text-secondary)'}}>Venue</th>
                    <th style={{padding: '1rem', textAlign: 'left', fontWeight: '600', color: 'var(--text-secondary)'}}>Date & Academic Term</th>
                    <th style={{padding: '1rem', textAlign: 'left', fontWeight: '600', color: 'var(--text-secondary)'}}>Status</th>
                    <th style={{padding: '1rem', textAlign: 'center', fontWeight: '600', color: 'var(--text-secondary)'}}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredRequests.map(req => (
                    <tr key={req.id} style={{borderBottom: '1px solid var(--border-color)'}}>
                      <td style={{padding: '1rem', color: 'var(--text-secondary)'}}>#{req.id}</td>
                      <td style={{padding: '1rem', fontWeight: '500'}}>{req.function_name}</td>
                      <td style={{padding: '1rem'}}>{req.venue_name || 'N/A'}</td>
                      <td style={{padding: '1rem'}}>
                        <div>{req.start_date || 'N/A'}</div>
                        {req.start_date && (
                          <div style={{ display: 'flex', gap: '0.25rem', marginTop: '0.25rem' }}>
                            <span style={{ fontSize: '0.68rem', padding: '0.1rem 0.4rem', borderRadius: '4px', background: '#e0f2fe', color: '#0369a1', fontWeight: '600' }}>
                              AY {getAcademicYear(req.start_date)}
                            </span>
                            <span style={{ fontSize: '0.68rem', padding: '0.1rem 0.4rem', borderRadius: '4px', background: '#fef3c7', color: '#92400e', fontWeight: '600' }}>
                              {getSemesterLabel(req.start_date)}
                            </span>
                          </div>
                        )}
                      </td>
                      <td style={{padding: '1rem'}}><StatusBadge status={req.status} /></td>
                      <td style={{padding: '1rem', display: 'flex', gap: '0.5rem', justifyContent: 'center', alignItems: 'center'}}>
                        <button onClick={() => navigate(`/request/${req.id}`)} className="btn btn-outline" style={{padding: '0.4rem 0.8rem', fontSize: '0.875rem', borderColor: '#3b82f6', color: '#3b82f6'}}>
                          View
                        </button>
                        <button onClick={() => handleDownloadPDF(req.id)} className="btn btn-outline" style={{padding: '0.4rem 0.8rem', fontSize: '0.875rem', borderColor: '#64748b', color: '#64748b'}}>
                          📄 PDF
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              </div>
            )}
          </div>
          {(hasPrev || hasNext) && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '1rem', padding: '0 0.25rem' }}>
              <span style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>Page {page} • {totalCount} total requests</span>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <button className="btn btn-outline" disabled={!hasPrev} onClick={() => handlePageChange(Math.max(1, page - 1))}>← Previous</button>
                <button className="btn btn-outline" disabled={!hasNext} onClick={() => handlePageChange(page + 1)}>Next →</button>
              </div>
            </div>
          )}
        </div>
    </Layout>
  );
}
