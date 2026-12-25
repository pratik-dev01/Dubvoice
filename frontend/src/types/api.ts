export type JobStatus = "pending" | "processing" | "completed" | "failed";

export interface HealthResponse {
  status: string;
  service: string;
}

export interface UploadResponse {
  file_id: string;
  filename: string;
  file_size: number;
  upload_status: string;
}

export interface StartDubResponse {
  job_id: string;
  file_id: string;
  status: JobStatus;
  current_stage: string;
}

export interface JobStatusResponse {
  job_id: string;
  status: JobStatus;
  filename: string;
  current_stage: string | null;
  error: string | null;
  output_available: boolean;
}

export const PIPELINE_STAGES = [
  { key: "extracting_audio", label: "Extracting Audio" },
  { key: "transcribing", label: "Speech Recognition" },
  { key: "translating", label: "Translating (EN → HI)" },
  { key: "generating_speech", label: "Generating Hindi Speech" },
  { key: "synchronizing_audio", label: "Synchronizing Audio" },
  { key: "rendering_video", label: "Rendering Video" },
] as const;

export const ALLOWED_EXTENSIONS = [".mp4", ".mov", ".mkv"] as const;
