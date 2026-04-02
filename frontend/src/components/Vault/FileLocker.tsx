import { ChangeEvent, useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { FolderLock, UploadCloud } from 'lucide-react';
import { Project, User, VaultFile } from '../../types';
import VaultCard from './VaultCard';

interface FileLockerProps {
  project: Project;
  user: User;
  files: VaultFile[];
  actionLoading: boolean;
  onUpload: (file: File) => Promise<void>;
  onDelete: (fileId: string) => Promise<void>;
  onDownload: (fileId: string) => Promise<void>;
  onOpenPayment: () => void;
}

export default function FileLocker({
  project,
  user,
  files,
  actionLoading,
  onUpload,
  onDelete,
  onDownload,
  onOpenPayment,
}: FileLockerProps) {
  const [uploadName, setUploadName] = useState<string | null>(null);
  const [downloadingFileId, setDownloadingFileId] = useState<string | null>(null);
  const isFreelancer = user.id === project.freelancerId;
  const canClientDownload = user.id === project.clientId && project.status === 'unlocked';

  const lockedSummary = useMemo(
    () => files.filter((file) => file.status === 'locked' || file.status === 'processing').length,
    [files]
  );

  const handleFileInput = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }

    setUploadName(file.name);
    try {
      await onUpload(file);
    } finally {
      setUploadName(null);
      event.target.value = '';
    }
  };

  const handleDownload = async (fileId: string) => {
    setDownloadingFileId(fileId);
    try {
      await onDownload(fileId);
    } finally {
      setDownloadingFileId(null);
    }
  };

  return (
    <section className="space-y-6">
      <div className="lux-panel rounded-[2rem] p-6">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="eyebrow">Vault control</p>
            <h2 className="mt-3 text-2xl text-white">Project vault</h2>
            <p className="mt-3 max-w-2xl text-sm leading-7 text-slate-300">
              Upload delivery files, hold them behind a payment lock, and let the client unlock
              the final handoff only when the project clears.
            </p>
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div className="stat-card">
              <span className="stat-label">Total files</span>
              <strong className="stat-value">{files.length}</strong>
            </div>
            <div className="stat-card">
              <span className="stat-label">Locked</span>
              <strong className="stat-value">{lockedSummary}</strong>
            </div>
            <div className="stat-card">
              <span className="stat-label">Unlocked</span>
              <strong className="stat-value">{files.filter((file) => file.status === 'unlocked').length}</strong>
            </div>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap gap-3">
          {isFreelancer ? (
            <label className="primary-button cursor-pointer">
              <UploadCloud className="h-4 w-4" />
              {actionLoading && uploadName ? `Uploading ${uploadName}` : 'Upload deliverable'}
              <input
                type="file"
                className="hidden"
                onChange={(event) => void handleFileInput(event)}
                disabled={actionLoading}
              />
            </label>
          ) : (
            <button type="button" className="primary-button" onClick={onOpenPayment}>
              <FolderLock className="h-4 w-4" />
              Unlock this vault
            </button>
          )}
        </div>
      </div>

      {files.length === 0 ? (
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          className="lux-panel rounded-[2rem] p-10 text-center"
        >
          <FolderLock className="mx-auto h-10 w-10 text-sky-100/70" />
          <h3 className="mt-4 text-xl text-white">Vault waiting for the first asset</h3>
          <p className="mt-3 text-sm leading-7 text-slate-400">
            {isFreelancer
              ? 'Upload the final deliverables here and Trust-Lock will keep them sealed until payment is complete.'
              : 'The freelancer has not uploaded any locked assets to this project yet.'}
          </p>
        </motion.div>
      ) : (
        <div className="grid gap-5 xl:grid-cols-2">
          {files.map((file) => (
            <VaultCard
              key={file.id}
              file={file}
              project={project}
              canDelete={isFreelancer}
              canDownload={isFreelancer || canClientDownload}
              downloading={downloadingFileId === file.id}
              onDelete={onDelete}
              onDownload={handleDownload}
              onPaymentRequired={onOpenPayment}
            />
          ))}
        </div>
      )}
    </section>
  );
}
