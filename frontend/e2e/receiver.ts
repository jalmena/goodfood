// What takes goodfood's notices during a run, as the home's own system would: every POST is kept, and
// `GET /taken` gives them back. `POST /refuse` makes it turn away what comes next and `POST /accept` take it
// again, so that a run can see a notice that does not go out.
// Playwright starts it (see playwright.config.ts); Node runs it as it is, without a build.
import { createServer } from "node:http";

interface Taken {
  path: string;
  json: unknown;
}

const port = Number(process.env.RECEIVER_PORT ?? 8796);
const taken: Taken[] = [];
let refusing = false;

createServer((request, response) => {
  const chunks: Buffer[] = [];
  request.on("data", (chunk: Buffer) => chunks.push(chunk));
  request.on("end", () => {
    const path = request.url ?? "/";
    if (request.method === "GET") {
      response.writeHead(200, { "Content-Type": "application/json" });
      response.end(JSON.stringify(path === "/taken" ? taken : { listening: true }));
    } else if (path === "/refuse" || path === "/accept") {
      refusing = path === "/refuse";
      response.writeHead(204).end();
    } else if (refusing) {
      response.writeHead(503).end();
    } else {
      taken.push({ path, json: JSON.parse(Buffer.concat(chunks).toString("utf8")) });
      response.writeHead(200).end();
    }
  });
}).listen(port, "127.0.0.1");
