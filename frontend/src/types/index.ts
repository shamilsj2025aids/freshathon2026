export type UserRole = 'freelancer' | 'client';
export type ProjectStatus = 'draft' | 'locked' | 'payment_pending' | 'unlocked' | 'completed' | 'disputed';
export type FileStatus = 'processing' | 'locked' | 'unlocked';
export type TransactionStatus = 'idle' | 'pending' | 'succeeded' | 'failed';

export interface Profile {
  id: string;
  email: string;
  userRole: UserRole;
  fullName: string | null;
  avatarUrl: string | null;
  stripeCustomerId: string | null;
  bio: string | null;
  createdAt: string;
  updatedAt: string | null;
}

export interface User extends Profile {
  isAuthenticated: boolean;
}

export interface Project {
  id: string;
  freelancerId: string;
  clientId: string;
  title: string;
  description: string | null;
  status: ProjectStatus;
  amountUsd: number;
  currency: string;
  stripePaymentIntentId: string | null;
  createdAt: string;
  updatedAt: string;
  lockedAt: string | null;
  unlockedAt: string | null;
  freelancerName: string | null;
  freelancerEmail: string | null;
  clientName: string | null;
  clientEmail: string | null;
  fileCount: number;
  lockedFileCount: number;
  unlockedFileCount: number;
}

export interface VaultFile {
  id: string;
  projectId: string;
  uploadedBy: string;
  fileName: string;
  fileSizeBytes: number;
  fileMimeType: string;
  storagePath: string;
  fileHash: string;
  status: FileStatus;
  isWatermarked: boolean;
  metadataStripped: boolean;
  n8nWorkflowId: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface UploadUrlPayload {
  bucket: string;
  storagePath: string;
  token: string;
  signedUrl: string;
}

export interface PaymentIntentPayload {
  clientSecret: string | null;
  paymentIntentId: string;
}

export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
  message?: string;
}

export interface AuthContextType {
  user: User | null;
  loading: boolean;
  error: string | null;
  signUp: (email: string, password: string, role: UserRole, fullName?: string) => Promise<void>;
  signIn: (email: string, password: string, role: UserRole) => Promise<void>;
  signInWithOAuth: (provider: 'google' | 'github', role?: UserRole) => Promise<void>;
  signOut: () => Promise<void>;
  updateProfile: (data: Partial<Profile>) => Promise<void>;
  refreshProfile: () => Promise<void>;
}

export interface VaultContextType {
  projects: Project[];
  currentProject: Project | null;
  files: VaultFile[];
  loading: boolean;
  actionLoading: boolean;
  error: string | null;
  fetchProjects: () => Promise<void>;
  fetchProject: (projectId: string) => Promise<Project | null>;
  fetchFiles: (projectId: string) => Promise<void>;
  refreshProjectData: (projectId: string) => Promise<void>;
  createProject: (input: CreateProjectInput) => Promise<Project>;
  uploadFile: (projectId: string, file: File) => Promise<VaultFile>;
  deleteFile: (fileId: string) => Promise<void>;
  getDownloadUrl: (fileId: string) => Promise<string>;
}

export interface PaymentContextType {
  isPaymentOpen: boolean;
  activeProject: Project | null;
  clientSecret: string | null;
  paymentStatus: TransactionStatus;
  paymentLoading: boolean;
  paymentError: string | null;
  openPayment: (project: Project) => Promise<void>;
  closePayment: () => void;
  preparePayment: (projectId: string) => Promise<string | null>;
  setPaymentStatus: (status: TransactionStatus) => void;
}

export interface CreateProjectInput {
  title: string;
  description?: string;
  clientEmail: string;
  amountUsd: number;
}

export interface NavigationItem {
  label: string;
  path: string;
}
