"use client";

import { ChangeEvent, DragEvent, useRef, useState } from "react";

import { formatBytes, uploadVideo } from "@/lib/api";
import { ALLOWED_EXTENSIONS, type UploadResponse } from "@/types/api";

interface UploadSectionProps {
  disabled?: boolean;
  uploadedVideo: UploadResponse | null;
  onUploadSuccess: (response: UploadResponse) => void;
  onReset: () => void;
}

export function UploadSection({
  disabled = false,
  uploadedVideo,
  onUploadSuccess,
  onReset,
}: UploadSectionProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  function validateFile(file: File): string | null {
    const dotIndex = file.name.lastIndexOf(".");
    const ext = dotIndex >= 0 ? file.name.slice(dotIndex).toLowerCase() : "";
    if (!ALLOWED_EXTENSIONS.includes(ext as (typeof ALLOWED_EXTENSIONS)[number])) {
      return `Unsupported format '${ext || "unknown"}'. Allowed: ${ALLOWED_EXTENSIONS.join(", ")}.`;
    }
    if (file.size === 0) {
      return "Selected file is empty.";
    }
    return null;
  }

  async function handleFile(file: File) {
    setError(null);
    const validationError = validateFile(file);
    if (validationError) {
      setSelectedFile(null);
      setError(validationError);
      return;
    }

    setSelectedFile(file);
    setIsUploading(true);
    setProgress(0);

    try {
      const response = await uploadVideo(file, setProgress);
      setProgress(100);
      onUploadSuccess(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setIsUploading(false);
    }
  }

  function onInputChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) {
      void handleFile(file);
    }
    event.target.value = "";
  }

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
    if (disabled || isUploading) return;
    const file = event.dataTransfer.files?.[0];
    if (file) {
      void handleFile(file);
    }
  }

  function handleReset() {
    setSelectedFile(null);
    setProgress(0);
    setError(null);
    onReset();
  }

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            1. Upload English Video
          </h2>
          <p className="text-sm text-slate-500">
            Supported formats: MP4, MOV, MKV (streamed directly to backend).
          </p>
        </div>
        {uploadedVideo && (
          <button
            type="button"
            onClick={handleReset}
            disabled={disabled || isUploading}
            className="text-sm font-medium text-indigo-600 hover:text-indigo-700 disabled:opacity-50"
          >
            Upload another
          </button>
        )}
      </div>

      {!uploadedVideo ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            if (!disabled && !isUploading) setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={onDrop}
          className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors ${
            isDragging
              ? "border-indigo-500 bg-indigo-50"
              : "border-slate-300 bg-slate-50 hover:border-slate-400"
          }`}
        >
          <p className="text-sm font-medium text-slate-700">
            Drag and drop your video here, or
          </p>
          <button
            type="button"
            disabled={disabled || isUploading}
            onClick={() => inputRef.current?.click()}
            className="mt-3 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isUploading ? "Uploading…" : "Choose Video File"}
          </button>
          <input
            ref={inputRef}
            type="file"
            accept=".mp4,.mov,.mkv,video/mp4,video/quicktime,video/x-matroska"
            onChange={onInputChange}
            className="hidden"
          />

          {selectedFile && (
            <div className="mt-4 w-full max-w-md text-left">
              <div className="flex items-center justify-between text-xs text-slate-600">
                <span className="truncate font-medium">{selectedFile.name}</span>
                <span>{formatBytes(selectedFile.size)}</span>
              </div>
              {isUploading && (
                <div className="mt-2">
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                    <div
                      className="h-full bg-indigo-600 transition-all"
                      style={{ width: `${progress}%` }}
                    />
                  </div>
                  <p className="mt-1 text-right text-xs text-slate-500">
                    {progress}%
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-0">
              <p className="text-xs font-semibold uppercase tracking-wide text-emerald-700">
                Upload Complete
              </p>
              <p className="truncate text-sm font-medium text-slate-900">
                {uploadedVideo.filename}
              </p>
              <p className="text-xs text-slate-600">
                {formatBytes(uploadedVideo.file_size)} · File ID:{" "}
                <code className="rounded bg-white px-1.5 py-0.5 text-slate-800">
                  {uploadedVideo.file_id}
                </code>
              </p>
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}
    </section>
  );
}
