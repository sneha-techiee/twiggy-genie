import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './context/AuthContext.jsx';
import { AuthPage } from './pages/AuthPage.jsx';
import { GeniePage } from './pages/GeniePage.jsx';
import { ProfilePage } from './pages/ProfilePage.jsx';
import { CheckoutPage } from './pages/CheckoutPage.jsx';
import { OrderTrackingPage } from './pages/OrderTrackingPage.jsx';
import { GroupOrderPage } from './pages/GroupOrderPage.jsx';
import { AppShell, PageLoader } from './components/Layout.jsx';
import './styles/app.css';

function Protected({ children }) {
  const { token, ready } = useAuth();
  if (!ready) return <PageLoader label="Checking your session" />;
  if (!token) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  const { token } = useAuth();
  return <Routes>
    <Route path="/login" element={token ? <Navigate to="/" replace /> : <AuthPage mode="login" />} />
    <Route path="/signup" element={token ? <Navigate to="/" replace /> : <AuthPage mode="signup" />} />
    <Route path="/group/:inviteToken" element={<GroupOrderPage />} />
    <Route element={<Protected><AppShell /></Protected>}>
      <Route index element={<GeniePage />} />
      <Route path="/profile" element={<ProfilePage />} />
      <Route path="/checkout" element={<CheckoutPage />} />
      <Route path="/orders/:orderId" element={<OrderTrackingPage />} />
    </Route>
    <Route path="*" element={<Navigate to={token ? '/' : '/login'} replace />} />
  </Routes>;
}
