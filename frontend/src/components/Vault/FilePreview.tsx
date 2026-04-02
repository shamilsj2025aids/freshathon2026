import { FileImage, FileText, FileType2, Film } from 'lucide-react';
import { VaultFile } from '../../types';

const getPreviewIcon = (mimeType: string) => {
  if (mimeType.startsWith('image/')) {
    return FileImage;
  }

  if (mimeType.startsWith('video/')) {
    return Film;
  }

  if (mimeType.includes('pdf') || mimeType.includes('text')) {
    return FileText;
  }

  return FileType2;
};

export default function FilePreview({ file }: { file: VaultFile }) {
  const Icon = getPreviewIcon(file.fileMimeType);

  return (
    <div className="relative overflow-hidden rounded-[1.75rem] border border-white/10 bg-[radial-gradient(circle_at_top_left,rgba(125,211,252,0.18),transparent_45%),linear-gradient(145deg,rgba(255,255,255,0.08),rgba(255,255,255,0.03))] p-5">
      <div className="absolute inset-0 bg-[linear-gradient(135deg,rgba(248,211,122,0.08),transparent_50%)]" />
      <div className="relative flex h-28 items-center justify-center rounded-[1.5rem] border border-white/10 bg-slate-950/60">
        <Icon className="h-12 w-12 text-sky-100/85" />
      </div>
    </div>
  );
}
