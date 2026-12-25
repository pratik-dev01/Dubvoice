"use client";

import { PIPELINE_STAGES, type JobStatusResponse } from "@/types/api";

interface JobStatusSectionProps {
  filename: string;
  jobId: string | null;
  jobStatus: JobStatusResponse | null;
  isStarting: boolean;
  startError: string | null;
  pollError: string | null;
  onStartDubbing: () => void;
}

const STATUS_STYLES: Record<string, string> = {
  pending: "bg-amber-100 text-amber-800 border-amber-200",
  processing: "bg-indigo-100 text-indigo-800 border-indigo-200",
  completed: "bg-emerald-100 text-emerald-800 border-emerald-200",
  failed: "bg-rose-100 text-rose-800 border-rose-200",
};

export function JobStatusSection({
  filename,
  jobId,
  jobStatus,
  isStarting,
  startError,
  pollError,
  onStartDubbing,
}: JobStatusSectionProps) {
  const status = jobStatus?.status ?? (jobId ? "pending" : null);
  const currentStage = jobStatus?.current_stage ?? null;
  const activeStageIndex = PIPELINE_STAGES.findIndex(
    (stage) => stage.key === currentStage
  );
  const canStart = !jobId && !isStarting;

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            2. Dubbing Job &amp; Progress
          </h2>
          <p className="text-sm text-slate-500">
            Target video: <span className="font-medium text-slate-700">{filename}</span>
          </p>
        </div>

        <button
          type="button"
          onClick={onStartDubbing}
          disabled={!canStart}
          className="rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isStarting
            ? "Starting…"
            : jobId
              ? status === "completed"
                ? "Dubbing Completed"
                : status === "failed"
                  ? "Job Failed"
                  : "Dubbing in Progress…"
              : "Start Dubbing"}
        </button>
      </div>

      {startError && (
        <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {startError}
        </div>
      )}

      {jobId && (
        <div className="mt-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="min-w-0 text-sm">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Job ID
              </p>
              <code className="break-all text-slate-900">{jobId}</code>
            </div>

            {status && (
              <span
                className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-semibold capitalize ${
                  STATUS_STYLES[status] ?? "bg-slate-100 text-slate-700 border-slate-200"
                }`}
              >
                {status}
              </span>
            )}
          </div>

          <ol className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {PIPELINE_STAGES.map((stage, index) => {
              const isCompleted =
                status === "completed" ||
                (activeStageIndex >= 0 && index < activeStageIndex);
              const isActive =
                status === "processing" && stage.key === currentStage;

              return (
                <li
                  key={stage.key}
                  className={`flex items-center gap-2.5 rounded-lg border px-3 py-2 text-xs font-medium ${
                    isCompleted
                      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                      : isActive
                        ? "border-indigo-300 bg-indigo-50 text-indigo-800"
                        : "border-slate-200 bg-white text-slate-500"
                  }`}
                >
                  <span
                    className={`h-2 w-2 shrink-0 rounded-full ${
                      isCompleted
                        ? "bg-emerald-500"
                        : isActive
                          ? "animate-pulse bg-indigo-600"
                          : "bg-slate-300"
                    }`}
                  />
                  <span>{stage.label}</span>
                </li>
              );
            })}
          </ol>

          {pollError && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
              {pollError}
            </div>
          )}

          {status === "failed" && jobStatus?.error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              <p className="font-semibold">Pipeline Error</p>
              <p className="mt-1 break-words">{jobStatus.error}</p>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
