"use client";

interface HeaderProps {
  backendOnline: boolean | null;
  apiBaseUrl: string;
}

export function Header({ backendOnline, apiBaseUrl }: HeaderProps) {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-lg font-bold text-white shadow-sm">
            DV
          </div>
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-900">
              DubVoice
            </h1>
            <p className="text-xs text-slate-500">
              English → Hindi Video Dubbing
            </p>
          </div>
        </div>

        <div
          className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700"
          title={`Backend URL: ${apiBaseUrl}`}
        >
          <span
            className={`h-2 w-2 rounded-full ${
              backendOnline === null
                ? "bg-slate-400"
                : backendOnline
                  ? "bg-emerald-500"
                  : "bg-rose-500"
            }`}
          />
          <span>
            {backendOnline === null
              ? "Checking backend…"
              : backendOnline
                ? "Backend Online"
                : "Backend Offline"}
          </span>
        </div>
      </div>
    </header>
  );
}
