export const API_BASE_URL =
  (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1').replace(
    /\/api\/v1\/?$/,
    ''
  );

export interface BackendHealthStatus {
  reachable: boolean;
  status?: string;
  application?: string;
}

export async function checkBackendHealth(): Promise<BackendHealthStatus> {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 2500);
    const response = await fetch(`${API_BASE_URL}/health`, {
      signal: controller.signal,
    });
    clearTimeout(timer);
    if (!response.ok) return { reachable: false };
    const data = await response.json();
    return {
      reachable: true,
      status: data.status,
      application: data.application,
    };
  } catch {
    return { reachable: false };
  }
}
