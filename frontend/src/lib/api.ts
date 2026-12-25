import type {
  HealthResponse,
  JobStatusResponse,
  StartDubResponse,
  UploadResponse,
} from "@/types/api";

const RAW_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, "");

async function parseErrorDetail(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: string };
    if (typeof data.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
  } catch {
    // Fallback to HTTP status text below.
  }
  return `Request failed with status ${response.status} ${response.statusText}`.trim();
}

export async function checkHealth(): Promise<HealthResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/health`, { cache: "no-store" });
  } catch {
    throw new Error(
      `Cannot reach backend at ${API_BASE_URL}. Make sure FastAPI is running.`
    );
  }
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response));
  }
  return (await response.json()) as HealthResponse;
}

export function uploadVideo(
  file: File,
  onProgress?: (percent: number) => void
): Promise<UploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/upload`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as UploadResponse);
        } catch {
          reject(new Error("Invalid response received from upload endpoint."));
        }
        return;
      }

      try {
        const body = JSON.parse(xhr.responseText) as { detail?: string };
        reject(new Error(body.detail || `Upload failed (${xhr.status}).`));
      } catch {
        reject(new Error(`Upload failed with status ${xhr.status}.`));
      }
    };

    xhr.onerror = () => {
      reject(
        new Error(
          `Cannot reach backend at ${API_BASE_URL}. Make sure FastAPI is running.`
        )
      );
    };

    const formData = new FormData();
    formData.append("file", file);
    xhr.send(formData);
  });
}

export async function startDubbing(fileId: string): Promise<StartDubResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/dub/${encodeURIComponent(fileId)}`, {
      method: "POST",
    });
  } catch {
    throw new Error(
      `Cannot reach backend at ${API_BASE_URL}. Make sure FastAPI is running.`
    );
  }
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response));
  }
  return (await response.json()) as StartDubResponse;
}

export async function getJobStatus(jobId: string): Promise<JobStatusResponse> {
  let response: Response;
  try {
    response = await fetch(
      `${API_BASE_URL}/status/${encodeURIComponent(jobId)}`,
      { cache: "no-store" }
    );
  } catch {
    throw new Error(
      `Lost connection to backend at ${API_BASE_URL} while checking job status.`
    );
  }
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response));
  }
  return (await response.json()) as JobStatusResponse;
}

export function getDownloadUrl(jobId: string): string {
  return `${API_BASE_URL}/download/${encodeURIComponent(jobId)}`;
}

export function formatBytes(bytes: number): string {
  if (bytes === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const index = Math.min(
    Math.floor(Math.log(bytes) / Math.log(1024)),
    units.length - 1
  );
  const value = bytes / Math.pow(1024, index);
  return `${value.toFixed(index === 0 ? 0 : 2)} ${units[index]}`;
}
