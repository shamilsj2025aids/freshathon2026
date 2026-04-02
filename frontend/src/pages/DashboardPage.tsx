import { FormEvent, useEffect, useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { ArrowUpRight, FolderLock, Plus, Sparkles } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { useVault } from '../hooks/useVault';
import { CreateProjectInput, Project } from '../types';
import { formatCurrency, formatDate } from '../utils/formatters';
import { projectStatusTone } from '../styles/theme';

function DashboardProjectCard({ project, onOpen }: { project: Project; onOpen: () => void }) {
  return (
    <motion.article
      layout
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      className="lux-panel rounded-[2rem] p-5"
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="eyebrow">Project vault</p>
          <h3 className="mt-2 text-xl text-white">{project.title}</h3>
          <p className="mt-3 text-sm leading-7 text-slate-300">
            {project.description || 'Protected delivery flow ready for file uploads and client release.'}
          </p>
        </div>
        <span className={`inline-flex rounded-full border px-3 py-1 text-xs uppercase tracking-[0.25em] ${projectStatusTone[project.status]}`}>
          {project.status.replace('_', ' ')}
        </span>
      </div>

      <div className="mt-5 grid gap-3 md:grid-cols-3">
        <div className="stat-card">
          <span className="stat-label">Amount</span>
          <strong className="stat-value">{formatCurrency(project.amountUsd, project.currency)}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">Files</span>
          <strong className="stat-value">{project.fileCount}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">Updated</span>
          <strong className="stat-value">{formatDate(project.updatedAt)}</strong>
        </div>
      </div>

      <div className="mt-5 flex items-center justify-between rounded-2xl border border-white/10 bg-white/5 px-4 py-3">
        <div>
          <p className="text-sm text-white">{project.clientName || project.clientEmail || 'Assigned client'}</p>
          <p className="text-xs text-slate-400">Client side of the vault</p>
        </div>
        <button type="button" onClick={onOpen} className="secondary-button">
          Open vault
          <ArrowUpRight className="h-4 w-4" />
        </button>
      </div>
    </motion.article>
  );
}

export default function DashboardPage({ onNavigate }: { onNavigate: (path: string) => void }) {
  const { user } = useAuth();
  const { projects, loading, actionLoading, error, fetchProjects, createProject } = useVault();
  const [form, setForm] = useState<CreateProjectInput>({
    title: '',
    description: '',
    clientEmail: '',
    amountUsd: 0,
  });
  const [submittingError, setSubmittingError] = useState<string | null>(null);

  useEffect(() => {
    void fetchProjects();
  }, []);

  const roleProjects = useMemo(() => {
    if (!user) {
      return [];
    }

    return projects.filter((project) =>
      user.userRole === 'freelancer' ? project.freelancerId === user.id : project.clientId === user.id
    );
  }, [projects, user]);

  const handleCreateProject = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmittingError(null);

    try {
      const project = await createProject({
        ...form,
        amountUsd: Number(form.amountUsd),
      });
      setForm({
        title: '',
        description: '',
        clientEmail: '',
        amountUsd: 0,
      });
      onNavigate(`/vault/${project.id}`);
    } catch (err) {
      setSubmittingError(err instanceof Error ? err.message : 'Project creation failed.');
    }
  };

  if (!user) {
    return null;
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <section className="lux-panel rounded-[2.4rem] p-6 sm:p-8">
        <p className="eyebrow">Dashboard overview</p>
        <div className="mt-4 flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="font-['Palatino_Linotype','Book_Antiqua',serif] text-4xl text-white sm:text-5xl">
              {user.userRole === 'freelancer' ? 'Control every protected handoff' : 'Unlock projects with confidence'}
            </h1>
            <p className="mt-4 max-w-3xl text-sm leading-7 text-slate-300">
              {user.userRole === 'freelancer'
                ? 'Spin up new project vaults, assign them to clients, and drop final files into the delivery lock.'
                : 'Track assigned project vaults, review locked files, and unlock only when you are ready to release payment.'}
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="stat-card">
              <span className="stat-label">Projects</span>
              <strong className="stat-value">{roleProjects.length}</strong>
            </div>
            <div className="stat-card">
              <span className="stat-label">Locked</span>
              <strong className="stat-value">{roleProjects.filter((project) => project.status !== 'unlocked').length}</strong>
            </div>
            <div className="stat-card">
              <span className="stat-label">Unlocked</span>
              <strong className="stat-value">{roleProjects.filter((project) => project.status === 'unlocked').length}</strong>
            </div>
          </div>
        </div>
      </section>

      {user.userRole === 'freelancer' && (
        <section className="mt-8 grid gap-8 xl:grid-cols-[0.9fr_1.1fr]">
          <form onSubmit={handleCreateProject} className="lux-panel rounded-[2rem] p-6">
            <div className="mb-5 flex items-center gap-3">
              <div className="rounded-2xl border border-sky-200/20 bg-sky-300/10 p-3">
                <Plus className="h-5 w-5 text-sky-100" />
              </div>
              <div>
                <p className="eyebrow">Create a new vault</p>
                <h2 className="mt-2 text-2xl text-white">Start a protected project</h2>
              </div>
            </div>

            <div className="space-y-4">
              <input className="field-input standalone-field" placeholder="Project title" value={form.title} onChange={(event) => setForm((current) => ({ ...current, title: event.target.value }))} required />
              <textarea className="field-input standalone-field min-h-[8rem] resize-none" placeholder="Project description" value={form.description} onChange={(event) => setForm((current) => ({ ...current, description: event.target.value }))} />
              <input className="field-input standalone-field" placeholder="Client email" type="email" value={form.clientEmail} onChange={(event) => setForm((current) => ({ ...current, clientEmail: event.target.value }))} required />
              <input className="field-input standalone-field" placeholder="Amount in USD" type="number" min="1" step="0.01" value={form.amountUsd || ''} onChange={(event) => setForm((current) => ({ ...current, amountUsd: Number(event.target.value) }))} required />
            </div>

            {(submittingError || error) && (
              <p className="mt-4 rounded-2xl border border-rose-400/20 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
                {submittingError || error}
              </p>
            )}

            <button type="submit" disabled={actionLoading} className="primary-button mt-6 w-full justify-center">
              <FolderLock className="h-4 w-4" />
              {actionLoading ? 'Building vault...' : 'Create project vault'}
            </button>
          </form>

          <div className="space-y-5">
            {loading ? (
              <div className="lux-panel rounded-[2rem] p-8 text-center text-sm text-slate-300">Loading your protected projects...</div>
            ) : roleProjects.length === 0 ? (
              <div className="lux-panel rounded-[2rem] p-8 text-center">
                <Sparkles className="mx-auto h-10 w-10 text-sky-100/75" />
                <h3 className="mt-4 text-2xl text-white">No vaults yet</h3>
                <p className="mt-3 text-sm leading-7 text-slate-400">
                  Create your first project and assign it to a client to activate the secure delivery flow.
                </p>
              </div>
            ) : (
              roleProjects.map((project) => <DashboardProjectCard key={project.id} project={project} onOpen={() => onNavigate(`/vault/${project.id}`)} />)
            )}
          </div>
        </section>
      )}

      {user.userRole === 'client' && (
        <section className="mt-8 space-y-5">
          {loading ? (
            <div className="lux-panel rounded-[2rem] p-8 text-center text-sm text-slate-300">Loading your assigned vaults...</div>
          ) : roleProjects.length === 0 ? (
            <div className="lux-panel rounded-[2rem] p-8 text-center">
              <Sparkles className="mx-auto h-10 w-10 text-sky-100/75" />
              <h3 className="mt-4 text-2xl text-white">No assigned projects yet</h3>
              <p className="mt-3 text-sm leading-7 text-slate-400">
                Once a freelancer assigns a project to your account, it will appear here ready for review.
              </p>
            </div>
          ) : (
            roleProjects.map((project) => <DashboardProjectCard key={project.id} project={project} onOpen={() => onNavigate(`/vault/${project.id}`)} />)
          )}
        </section>
      )}
    </div>
  );
}
