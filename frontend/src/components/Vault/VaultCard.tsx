import { motion } from 'framer-motion';
import { Download, Lock, Sparkles, Trash2 } from 'lucide-react';
import { Project, VaultFile } from '../../types';
import { cn } from '../../utils/cn';
import { formatBytes, formatDate } from '../../utils/formatters';
import FilePreview from './FilePreview';

interface VaultCardProps {
  file: VaultFile;
  project: Project;
  canDelete: boolean;
  canDownload: boolean;
  downloading: boolean;
  onDelete: (fileId: string) => Promise<void>;
  onDownload: (fileId: string) => Promise<void>;
  onPaymentRequired: () => void;
}

const statusLabel: Record<VaultFile['status'], string> = {
  processing: 'Processing',
  locked: 'Locked',
  unlocked: 'Unlocked',
};

export default function VaultCard({
  file,
  project,
  canDelete,
  canDownload,
  downloading,
  onDelete,
  onDownload,
  onPaymentRequired,
}: VaultCardProps) {
  const isLockedForClient = !canDownload && file.status !== 'unlocked';

  return (
    <motion.article
      layout
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      className="lux-panel rounded-[2rem] p-5"
    >
      <div className="mb-4 flex items-start justify-between gap-4">
        <div>
          <p className="eyebrow">Vault asset</p>
          <h3 className="mt-2 text-lg text-white">{file.fileName}</h3>
          <p className="mt-2 text-sm text-slate-400">{formatBytes(file.fileSizeBytes)}</p>
        </div>
        <span
          className={cn(
            'inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs uppercase tracking-[0.25em]',
            file.status === 'unlocked'
              ? 'border-emerald-300/30 bg-emerald-500/15 text-emerald-100'
              : file.status === 'processing'
              ? 'border-sky-300/30 bg-sky-500/15 text-sky-100'
              : 'border-amber-300/30 bg-amber-500/15 text-amber-100'
          )}
        >
          <Sparkles className="h-3.5 w-3.5" />
          {statusLabel[file.status]}
        </span>
      </div>

      <FilePreview file={file} />

      <div className="mt-4 grid gap-3 text-sm text-slate-300">
        <div className="flex items-center justify-between rounded-2xl border border-white/10 bg-white/5 px-4 py-3">
          <span>Uploaded</span>
          <span>{formatDate(file.createdAt)}</span>
        </div>
        <div className="flex items-center justify-between rounded-2xl border border-white/10 bg-white/5 px-4 py-3">
          <span>Integrity hash</span>
          <span className="font-mono text-xs text-slate-400">{file.fileHash.slice(0, 12)}...</span>
        </div>
      </div>

      <div className="mt-5 flex flex-wrap gap-3">
        {canDownload ? (
          <button
            type="button"
            onClick={() => void onDownload(file.id)}
            disabled={downloading}
            className="primary-button"
          >
            <Download className="h-4 w-4" />
            {downloading ? 'Preparing...' : 'Download'}
          </button>
        ) : (
          <button type="button" onClick={onPaymentRequired} className="secondary-button">
            <Lock className="h-4 w-4" />
            Unlock {project.amountUsd.toFixed(2)} USD
          </button>
        )}

        {canDelete && (
          <button type="button" onClick={() => void onDelete(file.id)} className="secondary-button">
            <Trash2 className="h-4 w-4" />
            Delete
          </button>
        )}
      </div>

      {isLockedForClient && (
        <p className="mt-4 text-sm text-slate-400">
          This file stays sealed until the project payment clears and the vault unlocks.
        </p>
      )}
    </motion.article>
  );
}
