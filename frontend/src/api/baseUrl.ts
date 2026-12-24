/**
 * Where the browser sends API requests, from VITE_API_URL at build time.
 *
 * - unset: the local API (`npm run dev` without Docker);
 * - empty: the page's own origin, behind a reverse proxy that routes /api to the API
 *   (the published images, docker-compose.aws.yml);
 * - a URL: that API, e.g. http://localhost:8000.
 */
export function apiBaseUrl(configured: string | undefined): string {
  if (configured === undefined) return "http://localhost:8000";
  return configured.replace(/\/+$/, "");
}
