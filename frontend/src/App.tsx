import { AuthProvider } from './context/AuthContext';
import { PaymentProvider } from './context/PaymentContext';
import { VaultProvider } from './context/VaultContext';
import Header from './components/Navigation/Header';
import LoadingSpinner from './components/Shared/LoadingSpinner';
import { useAuth } from './hooks/useAuth';
import { matchVaultRoute, useHashRoute } from './hooks/useHashRoute';
import DashboardPage from './pages/DashboardPage';
import HomePage from './pages/HomePage';
import NotFoundPage from './pages/NotFoundPage';
import VaultPage from './pages/VaultPage';

function AuthenticatedApp() {
  const { user, loading, signOut } = useAuth();
  const { path, navigate } = useHashRoute();

  if (loading) {
    return <LoadingSpinner fullScreen />;
  }

  if (!user) {
    return <HomePage />;
  }

  const vaultMatch = matchVaultRoute(path);
  const navItems = [{ label: 'Dashboard', path: '/dashboard' }];

  return (
    <div className="min-h-screen">
      <Header
        user={user}
        items={navItems}
        currentPath={path === '/' ? '/dashboard' : path}
        onNavigate={navigate}
        onSignOut={signOut}
      />

      {path === '/' || path === '/dashboard' ? (
        <DashboardPage onNavigate={navigate} />
      ) : vaultMatch ? (
        <VaultPage projectId={vaultMatch.projectId} onNavigate={navigate} />
      ) : (
        <NotFoundPage onNavigate={navigate} />
      )}
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <VaultProvider>
        <PaymentProvider>
          <div className="app-shell">
            <div className="bg-orb bg-orb-a" />
            <div className="bg-orb bg-orb-b" />
            <div className="bg-grid" />
            <AuthenticatedApp />
          </div>
        </PaymentProvider>
      </VaultProvider>
    </AuthProvider>
  );
}
