/**
 * Base URL for the DPDP-Shield API, configured via VITE_API_URL.
 * When unset, relative paths let Vite's dev proxy forward /api requests.
 */
export const API_BASE_URL: string = (import.meta.env.VITE_API_URL ?? '').replace(/\/+$/, '')

/**
 * Builds a full API endpoint URL from a path like "/api/health".
 */
export function apiUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  return `${API_BASE_URL}${normalizedPath}`
}
