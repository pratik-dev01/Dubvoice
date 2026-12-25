"use client";

import { getDownloadUrl } from "@/lib/api";

interface DownloadSectionProps {
  jobId: string;
  filename: string;
}

export function DownloadSection({ jobId, filename }: DownloadSectionProps) {
  const downloadUrl = getDownloadUrl(jobId);
  const dotIndex = filename.lastIndexOf(".");
  const stem = dotIndex > 0 ? filename.slice(0, dotIndex) : filename;
  const downloadName = `dubbed_${stem}.mp4`;

  return (
    <section className="rounded-2xl border border-emerald-200 bg-emerald-50 p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-emerald-700">
            3. Ready to Download
          </p>
          <h2 className="mt-1 text-lg font-semibold text-slate-900">
            Your Hindi-dubbed video is ready
          </h2>
          <p className="text-sm text-slate-600">{downloadName}</p>
        </div>

        <a
          href={downloadUrl}
          download={downloadName}
          className="inline-flex items-center justify-center rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-emerald-700"
        >
          Download Dubbed Video
        </a>
      </div>
    </section>
  );
}
