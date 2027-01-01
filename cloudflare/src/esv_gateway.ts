const ENDPOINT = "https://api.esv.org/v3/passage/text/";
const OPTIONS = {
  "include-headings": "false",
  "include-verse-numbers": "true",
  "include-first-verse-numbers": "true",
  "include-footnotes": "false",
  "include-short-copyright": "true",
  "include-passage-references": "false",
  "line-length": "0",
} as const;

type Settings = {
  ESV_API_TOKEN?: string;
  ESV_PREVIEWS_ENABLED?: string;
  WEB_DISABLED?: string;
};

interface GatewayEnvironment extends Settings {
  AUTH_RATE_LIMITER: {
    getByName(name: string): { fetch(request: Request): Promise<Response> };
  };
}

export const esvContainerSettings = (env: Settings) => {
  const enabled = env.ESV_PREVIEWS_ENABLED === "true" && !!env.ESV_API_TOKEN?.trim();
  return {
    ESV_PREVIEWS_ENABLED: enabled ? "true" : "false",
    ESV_API_TOKEN: enabled ? "worker-managed" : "",
    WEB_DISABLED: enabled && env.WEB_DISABLED === "true" ? "true" : "false",
  };
};

// Python verifies the requested passage and the per-book limit. Restrict
// egress to a single chapter's verse range or one whole psalm.
const passageQuery = (request: Request): string | null => {
  const url = new URL(request.url);
  const params = url.searchParams;
  if (
    request.method !== "GET" ||
    request.headers.get("Authorization") !== "Token worker-managed" ||
    url.origin + url.pathname !== ENDPOINT ||
    url.username || url.password || url.hash ||
    params.size !== Object.keys(OPTIONS).length + 1 ||
    Object.entries(OPTIONS).some(([key, value]) => params.get(key) !== value)
  ) return null;
  const query = params.get("q") || "";
  if (/^Psalm (?:[1-9]|[1-9]\d|1[0-4]\d|150)$/.test(query)) return query;
  const match = /^(?:[123] )?[A-Za-z]{1,15}(?: [A-Za-z]{1,15}){0,2} [1-9]\d{0,2}:([1-9]\d{0,2})(?:-([1-9]\d{0,2}))?$/.exec(query);
  if (!match) return null;
  const count = Number(match[2] || match[1]) - Number(match[1]) + 1;
  return count > 0 && count <= 500 ? query : null;
};

const respond = (status: number, body: ReadableStream | null = null) =>
  new Response(body, {
    status,
    headers: { "Cache-Control": "private, no-store", "Content-Type": "application/json" },
  });

export const handleEsvRequest = async (
  request: Request,
  env: GatewayEnvironment,
  fetcher: (request: Request) => Promise<Response> = fetch,
): Promise<Response> => {
  const q = passageQuery(request);
  if (!q || !esvContainerSettings(env).ESV_API_TOKEN) return respond(403);

  try {
    const limiter = env.AUTH_RATE_LIMITER.getByName("esv-preview-global");
    const permit = await limiter.fetch(
      new Request("http://rate-limit.internal/esv-preview", { method: "POST" }),
    );
    if (permit.status !== 204) return respond(permit.status === 429 ? 429 : 503);
  } catch {
    return respond(503);
  }

  try {
    const url = new URL(ENDPOINT);
    url.search = new URLSearchParams({ q, ...OPTIONS }).toString();
    const upstream = await fetcher(new Request(url, {
      headers: { Authorization: `Token ${env.ESV_API_TOKEN!.trim()}` },
      redirect: "manual",
      cache: "no-store",
      signal: AbortSignal.timeout(4000),
    }));
    if (upstream.status !== 200) {
      await upstream.body?.cancel();
      return respond(upstream.status === 429 ? 429 : 502);
    }
    // The application bounds and validates the response as it reads the stream.
    return respond(200, upstream.body);
  } catch {
    return respond(502);
  }
};
