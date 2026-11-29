const API_BASE = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8765/api/v1";
export type Health = { status: string; service: string };
export async function getHealth(): Promise<Health> {
  const response = await fetch(API_BASE + "/health");
  if (!response.ok) throw new Error("Backend returned " + response.status);
  return response.json() as Promise<Health>;
}
