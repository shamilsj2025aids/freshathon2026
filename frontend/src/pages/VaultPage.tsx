import { useEffect, useMemo, useState } from 'react';
import { ArrowLeft, ShieldCheck } from 'lucide-react';
import PaymentModal from '../components/Vault/PaymentModal';
import FileLocker from '../components/Vault/FileLocker';
import LoadingSpinner from '../components/Shared/LoadingSpinner';
import { useAuth } from '../hooks/useAuth';
import { usePayment } from '../hooks/usePayment';
import { useVault } from '../hooks/useVault';
import { formatCurrency, formatDate } from '../utils/formatters';
import { webhookService } from '../services/webhookService';
import NotFoundPage from './NotFoundPage';

export default function VaultPage({ projectId, onNavigate }: { projectId: string; onNavigate: (path: string) => void }) {
  const { user } = useAuth();
  const {
    currentProject,
    files,
    loading,
    actionLoading,
    error,
    fetchProject,
    fetchFiles,
    refreshProjectData,
    uploadFile,
    deleteFile,
    getDownloadUrl,
  } = useVault();
  const { openPayment, closePayment, setPaymentStatus } = usePayment();
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      await fetchProject(projectId);
      await fetchFiles(projectId);
    })();
  }, [projectId]);

  useEffect(() => {
    if (!currentProject || currentProject.id !== projectId || currentProject.status !== 'payment_pending') {
      return;
    }

    const interval = window.setInterval(() => {
      void refreshProjectData(projectId);
    }, 4000);

    return () => window.clearInterval(interval);
  }, [currentProject?.id, currentProject?.status, projectId]);

  const partnerLabel = useMemo(() => {
    if (!currentProject || !user) {
      return null;
    }

    return user.id === currentProject.freelancerId
      ? currentProject.clientName || currentProject.clientEmail
      : currentProject.freelancerName || currentProject.freelancerEmail;
  }, [currentProject, user]);

  const handleDownload = async (fileId: string) => {
    const url = await getDownloadUrl(fileId);
    window.open(url, '_blank', 'noopener,noreferrer');
  };

  const handlePaymentFlow = async () => {
    setStatusMessage('Payment confirmed. Waiting for the vault to unlock...');
    const result = await webhookService.pollForUnlock(projectId);
    await refreshProjectData(projectId);
    setPaymentStatus(result.project.status === 'unlocked' ? 'succeeded' : 'pending');
    setStatusMessage(
      result.project.status === 'unlocked'
        ? 'Vault unlocked. Your files are ready to download.'
        : 'Payment is processing. The vault will refresh automatically.'
    );
  };

  if (loading && !currentProject) {
    return <LoadingSpinner fullScreen label="Loading vault..." />;
  }

  if (!currentProject || currentProject.id !== projectId || !user) {
    return <NotFoundPage onNavigate={onNavigate} />;
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <button type="button" className="secondary-button mb-6" onClick={() => onNavigate('/dashboard')}>
        <ArrowLeft className="h-4 w-4" />
        Back to dashboard
      </button>

      <section className="lux-panel rounded-[2.4rem] p-6 sm:p-8">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="eyebrow">Vault detail</p>
            <h1 className="mt-4 font-['Palatino_Linotype','Book_Antiqua',serif] text-4xl text-white sm:text-5xl">
              {currentProject.title}
            </h1>
            <p className="mt-4 max-w-3xl text-sm leading-7 text-slate-300">
              {currentProject.description || 'Protected project vault with payment-triggered file release.'}
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="stat-card">
              <span className="stat-label">Amount</span>
              <strong className="stat-value">{formatCurrency(currentProject.amountUsd, currentProject.currency)}</strong>
            </div>
            <div className="stat-card">
              <span className="stat-label">Counterparty</span>
              <strong className="stat-value text-base">{partnerLabel || 'Pending'}</strong>
            </div>
            <div className="stat-card">
              <span className="stat-label">Created</span>
              <strong className="stat-value">{formatDate(currentProject.createdAt)}</strong>
            </div>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap items-center gap-3">
          <span className="rounded-full border border-sky-300/20 bg-sky-300/10 px-4 py-2 text-xs uppercase tracking-[0.25em] text-sky-100">
            {currentProject.status.replace('_', ' ')}
          </span>
          <span className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-xs uppercase tracking-[0.25em] text-slate-300">
            {files.length} file{files.length === 1 ? '' : 's'}
          </span>
          {currentProject.status === 'unlocked' && (
            <span className="inline-flex items-center gap-2 rounded-full border border-emerald-300/20 bg-emerald-500/10 px-4 py-2 text-xs uppercase tracking-[0.25em] text-emerald-100">
              <ShieldCheck className="h-3.5 w-3.5" />
              Unlocked on {formatDate(currentProject.unlockedAt)}
            </span>
          )}
        </div>

        {statusMessage && (
          <p className="mt-5 rounded-2xl border border-sky-300/20 bg-sky-500/10 px-4 py-3 text-sm text-sky-100">
            {statusMessage}
          </p>
        )}

        {error && (
          <p className="mt-5 rounded-2xl border border-rose-400/20 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
            {error}
          </p>
        )}
      </section>

      <div className="mt-8">
        <FileLocker
          project={currentProject}
          user={user}
          files={files}
          actionLoading={actionLoading}
          onUpload={(file) => uploadFile(projectId, file).then(() => refreshProjectData(projectId))}
          onDelete={(fileId) => deleteFile(fileId).then(() => refreshProjectData(projectId))}
          onDownload={handleDownload}
          onOpenPayment={() =>
            void openPayment(currentProject).catch((err) => {
              setStatusMessage(err instanceof Error ? err.message : 'Failed to open the payment modal.');
              closePayment();
            })
          }
        />
      </div>

      <PaymentModal onPaid={handlePaymentFlow} />
    </div>
  );
}
