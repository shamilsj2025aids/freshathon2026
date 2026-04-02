import { CreateProjectInput, Project } from '../types';
import { apiClient } from './apiClient';

export const projectService = {
  listProjects: () => apiClient.request<Project[]>('/projects'),
  getProject: (projectId: string) => apiClient.request<Project>(`/projects/${projectId}`),
  createProject: (input: CreateProjectInput) =>
    apiClient.request<Project>('/projects', {
      method: 'POST',
      body: JSON.stringify(input),
    }),
};
