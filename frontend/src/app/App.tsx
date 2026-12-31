import { BrowserRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Gate } from "../features/account/Gate";
import { onSignedOut, Refused, type Account } from "../lib/api";
import { Shell } from "./Shell";

// A refusal is an answer, not a hiccup: asking again would get the same one.
const queries = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, retry: (failures, error) => !(error instanceof Refused) && failures < 1 } },
});
// When the server stops recognising the session, the door closes and asks for the password again.
onSignedOut(() =>
  queries.setQueryData<Account>(["account"], (known) => known && { ...known, signed_in: false, name: null }),
);

/** The whole application: what it has fetched, its addresses, and the door in front of every screen. */
export function App() {
  return (
    <QueryClientProvider client={queries}>
      <BrowserRouter>
        <Gate>
          <Shell />
        </Gate>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
