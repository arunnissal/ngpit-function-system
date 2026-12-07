import { useContext, lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './AuthContext';
import { AuthContext } from './authContextObj';

const Login = lazy(() => import('./pages/Login'));
const Dashboard = lazy(() => import('./pages/Dashboard'));
const NewRequest = lazy(() => import('./pages/NewRequest'));
const MyRequests = lazy(() => import('./pages/MyRequests'));
const ApprovalQueue = lazy(() => import('./pages/ApprovalQueue'));
const EventTracker = lazy(() => import('./pages/EventTracker'));
const ManageHalls = lazy(() => import('./pages/ManageHalls'));
const ManageDepartments = lazy(() => import('./pages/ManageDepartments'));
const ManageStaff = lazy(() => import('./pages/ManageStaff'));
const ChangePassword = lazy(() => import('./pages/ChangePassword'));
const EditRequest = lazy(() => import('./pages/EditRequest'));
const ViewRequest = lazy(() => import('./pages/ViewRequest'));

const PageLoader = () => (
  <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
    Loading...
  </div>
);

const ProtectedRoute = ({ children, allowedRoles, requireSuperuser }) => {
  const { user, loading } = useContext(AuthContext);
  if (loading) return <PageLoader />;
  if (!user) return <Navigate to="/login" replace />;
  if (requireSuperuser && !user.is_superuser && user.role !== 'MANAGEMENT') {
    return <Navigate to="/dashboard" replace />;
  }
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
};

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/dashboard" element={
              <ProtectedRoute>
                <Dashboard />
              </ProtectedRoute>
            } />
            <Route path="/new-request" element={
              <ProtectedRoute allowedRoles={['FACULTY']}>
                <NewRequest />
              </ProtectedRoute>
            } />
            <Route path="/edit-request/:id" element={
              <ProtectedRoute allowedRoles={['FACULTY', 'HOD', 'MANAGEMENT', 'PRINCIPAL', 'DEAN_COMPUTING']}>
                <EditRequest />
              </ProtectedRoute>
            } />
            <Route path="/request/:id" element={
              <ProtectedRoute>
                <ViewRequest />
              </ProtectedRoute>
            } />
            <Route path="/my-requests" element={
              <ProtectedRoute>
                <MyRequests />
              </ProtectedRoute>
            } />
            <Route path="/approvals" element={
              <ProtectedRoute>
                <ApprovalQueue />
              </ProtectedRoute>
            } />
            <Route path="/calendar" element={
              <ProtectedRoute>
                <EventTracker />
              </ProtectedRoute>
            } />
            <Route path="/manage-halls" element={
              <ProtectedRoute requireSuperuser={true}>
                <ManageHalls />
              </ProtectedRoute>
            } />
            <Route path="/manage-departments" element={
              <ProtectedRoute requireSuperuser={true}>
                <ManageDepartments />
              </ProtectedRoute>
            } />
            <Route path="/manage-staff" element={
              <ProtectedRoute requireSuperuser={true}>
                <ManageStaff />
              </ProtectedRoute>
            } />
            <Route path="/change-password" element={
              <ProtectedRoute>
                <ChangePassword />
              </ProtectedRoute>
            } />
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </AuthProvider>
  );
}
