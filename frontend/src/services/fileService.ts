import { UploadUrlPayload, VaultFile } from '../types';
import { apiClient } from './apiClient';
import { supabase } from './supabaseClient';

const calculateFileHash = async (file: File): Promise<string> => {
  const buffer = await file.arrayBuffer();
  const hashBuffer = await crypto.subtle.digest('SHA-256', buffer);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map((value) => value.toString(16).padStart(2, '0')).join('');
};

export const fileService = {
  listProjectFiles: (projectId: string) => apiClient.request<VaultFile[]>(`/files/project/${projectId}`),

  async uploadFile(projectId: string, file: File): Promise<VaultFile> {
    const uploadTarget = await apiClient.request<UploadUrlPayload>('/files/upload-url', {
      method: 'POST',
      body: JSON.stringify({
        projectId,
        fileName: file.name,
      }),
    });

    const uploadResult = await supabase.storage
      .from(uploadTarget.bucket)
      .uploadToSignedUrl(uploadTarget.storagePath, uploadTarget.token, file, {
        cacheControl: '3600',
        contentType: file.type,
      });

    if (uploadResult.error) {
      throw new Error(uploadResult.error.message);
    }

    const fileHash = await calculateFileHash(file);

    return apiClient.request<VaultFile>('/files', {
      method: 'POST',
      body: JSON.stringify({
        projectId,
        fileName: file.name,
        fileSizeBytes: file.size,
        fileMimeType: file.type || 'application/octet-stream',
        storagePath: uploadTarget.storagePath,
        fileHash,
      }),
    });
  },

  deleteFile: (fileId: string) =>
    apiClient.request<null>(`/files/${fileId}`, {
      method: 'DELETE',
    }),

  async getDownloadUrl(fileId: string): Promise<string> {
    const payload = await apiClient.request<{ url: string; expiresIn: number }>(`/files/${fileId}/download-url`);
    return payload.url;
  },
};
