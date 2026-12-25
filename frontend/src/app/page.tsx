"use client";

import { useEffect, useState } from "react";

import { DownloadSection } from "@/components/DownloadSection";
import { Header } from "@/components/Header";
import { JobStatusSection } from "@/components/JobStatusSection";
import { UploadSection } from "@/components/UploadSection";
import {
  API_BASE_URL,
  checkHealth,
  getJobStatus,
  startDubbing,
} from "@/lib/api";
import type { JobStatusResponse, UploadResponse } from "@/types/api";

const POLL_INTERVAL_MS = 2500;

export default function HomePage() {
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);
  const [uploadedVideo, setUploadedVideo] = useState<UploadResponse | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobStatus, setJobStatus] = useState<JobStatusResponse | null>(null);
  const [isStarting, setIsStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const [pollError, setPollError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    checkHealth()
      .then(() => {
        if (active) setBackendOnline(true);
      })
      .catch(() => {
        if (active) setBackendOnline(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!jobId) return;
    if (jobStatus?.status === "completed" || jobStatus?.status === "failed") {
      return;
    }

    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    async function poll() {
      try {
        const latest = await getJobStatus(jobId!);
        if (cancelled) return;
        setJobStatus(latest);
        setPollError(null);
        setBackendOnline(true);

        if (latest.status !== "completed" && latest.status !== "failed") {
          timer = setTimeout(poll, POLL_INTERVAL_MS);
        }
      } catch (err) {
        if (cancelled) return;
        setBackendOnline(false);
        setPollError(
          err instanceof Error
            ? err.message
            : "Unable to fetch job status from backend."
        );
        timer = setTimeout(poll, POLL_INTERVAL_MS * 2);
      }
    }

    void poll();

    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [jobId, jobStatus?.status]);

  function handleReset() {
    setUploadedVideo(null);
    setJobId(null);
    setJobStatus(null);
    setStartError(null);
    setPollError(null);
  }

  async function handleStartDubbing() {
    if (!uploadedVideo || isStarting || jobId) return;
    setIsStarting(true);
    setStartError(null);

    try {
      const response = await startDubbing(uploadedVideo.file_id);
      setJobId(response.job_id);
      setJobStatus({
        job_id: response.job_id,
        status: response.status,
        filename: uploadedVideo.filename,
        current_stage: response.current_stage,
        error: null,
        output_available: false,
      });
      setBackendOnline(true);
    } catch (err) {
      setStartError(
        err instanceof Error ? err.message : "Failed to start dubbing job."
      );
    } finally {
      setIsStarting(false);
    }
  }

  const isJobActive =
    jobStatus?.status === "pending" || jobStatus?.status === "processing";

  return (
    <div className="min-h-screen bg-slate-50">
      <Header backendOnline={backendOnline} apiBaseUrl={API_BASE_URL} />

      <main className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6">
        {backendOnline === false && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            Backend is unreachable at <code>{API_BASE_URL}</code>. Start FastAPI
            with <code>uvicorn backend.src.api:app --reload</code> and refresh.
          </div>
        )}

        <UploadSection
          disabled={isStarting || isJobActive}
          uploadedVideo={uploadedVideo}
          onUploadSuccess={(res) => {
            setUploadedVideo(res);
            setJobId(null);
            setJobStatus(null);
            setStartError(null);
            setPollError(null);
          }}
          onReset={handleReset}
        />

        {uploadedVideo && (
          <JobStatusSection
            filename={uploadedVideo.filename}
            jobId={jobId}
            jobStatus={jobStatus}
            isStarting={isStarting}
            startError={startError}
            pollError={pollError}
            onStartDubbing={() => void handleStartDubbing()}
          />
        )}

        {jobId &&
          jobStatus?.status === "completed" &&
          jobStatus.output_available && (
            <DownloadSection jobId={jobId} filename={uploadedVideo?.filename ?? jobStatus.filename} />
          )}
      </main>
    </div>
  );
}
