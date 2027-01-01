// The visitor's country, used as the default for "Where to watch". Vercel adds
// this header (a two-letter code guessed from the IP address) to every request
// on all plans; it is absent when running locally. Nothing is stored.
export async function GET(request: Request) {
  return Response.json(
    { country: request.headers.get("x-vercel-ip-country") },
    { headers: { "Cache-Control": "private, no-store" } },
  );
}
