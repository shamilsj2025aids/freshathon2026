import React, { createContext, useMemo, useState } from 'react';
import { CreateProjectInput, Project, VaultContextType, VaultFile } from '../types';
import { fileService } from '../services/fileService';
import { projectService } from '../services/projectService';

export const VaultContext = createContext<VaultContextType | undefined>(undefined);

export const VaultProvider = ({ children }: { children: React.ReactNode }) => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [currentProject, setCurrentProject] = useState<Project | null>(null);
  const [files, setFiles] = useState<VaultFile[]>([]);
  const [loading, setLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchProjects = async () => {
    setLoading(true);
    try {
      const nextProjects = await projectService.listProjects();
      setProjects(nextProjects);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load projects.');
    } finally {
      setLoading(false);
    }
  };

  const fetchProject = async (projectId: string) => {
    setLoading(true);
    try {
      const project = await projectService.getProject(projectId);
      setCurrentProject(project);
      setProjects((currentProjects) => {
        const hasProject = currentProjects.some((item) => item.id === project.id);
        if (hasProject) {
          return currentProjects.map((item) => (item.id === project.id ? project : item));
        }

        return [project, ...currentProjects];
      });
      setError(null);
      return project;
    } catch (err) {
      setCurrentProject(null);
      setError(err instanceof Error ? err.message : 'Failed to load the project.');
      return null;
    } finally {
      setLoading(false);
    }
  };

  const fetchFiles = async (projectId: string) => {
    setLoading(true);
    try {
      const nextFiles = await fileService.listProjectFiles(projectId);
      setFiles(nextFiles);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load the vault files.');
    } finally {
      setLoading(false);
    }
  };

  const refreshProjectData = async (projectId: string) => {
    setLoading(true);
    try {
      const [project, nextFiles] = await Promise.all([
        projectService.getProject(projectId),
        fileService.listProjectFiles(projectId),
      ]);

      setCurrentProject(project);
      setFiles(nextFiles);
      setProjects((currentProjects) =>
        currentProjects.some((item) => item.id === project.id)
          ? currentProjects.map((item) => (item.id === project.id ? project : item))
          : [project, ...currentProjects]
      );
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to refresh project data.');
    } finally {
      setLoading(false);
    }
  };

  const createProject = async (input: CreateProjectInput) => {
    setActionLoading(true);
    try {
      const project = await projectService.createProject(input);
      setProjects((currentProjects) => [project, ...currentProjects]);
      setCurrentProject(project);
      setError(null);
      return project;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to create the project.';
      setError(message);
      throw err;
    } finally {
      setActionLoading(false);
    }
  };

  const uploadFile = async (projectId: string, file: File) => {
    setActionLoading(true);
    try {
      const nextFile = await fileService.uploadFile(projectId, file);
      setFiles((currentFiles) => [nextFile, ...currentFiles]);
      setError(null);
      return nextFile;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to upload the file.';
      setError(message);
      throw err;
    } finally {
      setActionLoading(false);
    }
  };

  const deleteFile = async (fileId: string) => {
    setActionLoading(true);
    try {
      await fileService.deleteFile(fileId);
      setFiles((currentFiles) => currentFiles.filter((file) => file.id !== fileId));
      setError(null);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to delete the file.';
      setError(message);
      throw err;
    } finally {
      setActionLoading(false);
    }
  };

  const getDownloadUrl = async (fileId: string) => fileService.getDownloadUrl(fileId);

  const value = useMemo<VaultContextType>(
    () => ({
      projects,
      currentProject,
      files,
      loading,
      actionLoading,
      error,
      fetchProjects,
      fetchProject,
      fetchFiles,
      refreshProjectData,
      createProject,
      uploadFile,
      deleteFile,
      getDownloadUrl,
    }),
    [actionLoading, currentProject, error, files, loading, projects]
  );

  return <VaultContext.Provider value={value}>{children}</VaultContext.Provider>;
};
