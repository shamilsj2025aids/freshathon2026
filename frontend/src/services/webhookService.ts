import { Project, VaultFile } from '../types';
import { fileService } from './fileService';
import { projectService } from './projectService';

const wait = (durationMs: number) => new Promise((resolve) => window.setTimeout(resolve, durationMs));

export const webhookService = {
  async pollForUnlock(projectId: string, attempts = 15, intervalMs = 3000): Promise<{
    project: Project;
    files: VaultFile[];
  }> {
    for (let attempt = 0; attempt < attempts; attempt += 1) {
      const [project, files] = await Promise.all([
        projectService.getProject(projectId),
        fileService.listProjectFiles(projectId),
      ]);

      if (project.status === 'unlocked' || files.some((file) => file.status === 'unlocked')) {
        return { project, files };
      }

      await wait(intervalMs);
    }

    const [project, files] = await Promise.all([
      projectService.getProject(projectId),
      fileService.listProjectFiles(projectId),
    ]);

    return { project, files };
  },
};
