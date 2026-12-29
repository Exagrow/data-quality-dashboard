// Content negotiation: a client that asks for Markdown gets the page's text version, written by
// scripts/write_text.py. Browsers and search crawlers never ask for it by name (a wildcard does
// not count), so they get the page exactly as before. If this function fails, Netlify serves
// the page.

const FILES = {"/": "/index.md", "/data-quality": "/data-quality.md"};

// The q-value a media type is given by name in an Accept header; 0 when it is not named.
function quality(accept, type) {
  for (const part of accept.toLowerCase().split(",")) {
    const [name, ...params] = part.split(";").map((s) => s.trim());
    if (name !== type) continue;
    const q = params.find((p) => p.startsWith("q="));
    return q ? Number(q.slice(2)) || 0 : 1;
  }
  return 0;
}

export function wantsMarkdown(accept) {
  if (!accept) return false;
  const md = quality(accept, "text/markdown");
  return md > 0 && md >= quality(accept, "text/html");
}

export default async function markdown(request, context) {
  const wants = wantsMarkdown(request.headers.get("accept"));
  const page = wants
    ? await fetch(new URL(FILES[new URL(request.url).pathname] ?? "/index.md", request.url), {method: request.method})
    : await context.next();
  const response = new Response(page.body, page);
  response.headers.append("Vary", "Accept");
  if (wants) response.headers.set("Content-Type", "text/markdown; charset=utf-8");
  return response;
}

export const config = {path: ["/", "/data-quality"], onError: "bypass"};
