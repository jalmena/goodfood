import { useState, type FormEvent, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { claimAccount, fetchAccount, Refused, signIn, type Account } from "../../lib/api";
import { keepAccount, lastAccount } from "../../lib/outbox";
import { Top } from "../../design-system/components/Top";
import { es } from "../../lib/strings";

const a = es.account;

/** Why the last try did not work, in words. */
function reason(error: unknown): string {
  if (error instanceof Refused && error.status === 401) return a.wrong;
  if (error instanceof Refused && error.status === 429) return a.tooMany;
  return a.failed;
}

/** The first visit: whoever arrives makes this goodfood theirs. */
function Claim({ onDone }: { onDone: (account: Account) => void }) {
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string>();

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFailed(undefined);
    try {
      onDone(await claimAccount(name.trim(), password));
    } catch (error) {
      setFailed(reason(error));
      setBusy(false);
    }
  }

  return (
    <main className="page">
      <Top />
      <h1>{a.claimTitle}</h1>
      <p className="lead">{a.claimLead}</p>
      <form className="form" onSubmit={(event) => void submit(event)}>
        <div className="field">
          <label htmlFor="name">{a.name}</label>
          <input
            id="name"
            name="username"
            autoComplete="username"
            required
            maxLength={40}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="password">{a.password}</label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            minLength={10}
            maxLength={200}
            aria-describedby="password-hint"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <p className="hint" id="password-hint">
            {a.passwordHint}
          </p>
        </div>
        {failed && (
          <p className="alert flush" role="alert">
            {failed}
          </p>
        )}
        <p>
          <button type="submit" className="button" disabled={busy}>
            {a.claim}
          </button>
        </p>
      </form>
    </main>
  );
}

function SignIn({ onDone }: { onDone: (account: Account) => void }) {
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string>();

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFailed(undefined);
    try {
      onDone(await signIn(password));
    } catch (error) {
      setFailed(reason(error));
      setBusy(false);
    }
  }

  return (
    <main className="page">
      <Top />
      <h1>{a.signInTitle}</h1>
      <p className="lead">{a.signInLead}</p>
      <form className="form" onSubmit={(event) => void submit(event)}>
        <div className="field">
          <label htmlFor="password">{a.password}</label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            maxLength={200}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </div>
        {failed && (
          <p className="alert flush" role="alert">
            {failed}
          </p>
        )}
        <p>
          <button type="submit" className="button" disabled={busy}>
            {a.signIn}
          </button>
        </p>
      </form>
    </main>
  );
}

/** The door: claim this goodfood, sign in to it, or walk in. What is behind it is only drawn for its owner. */
export function Gate({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const { data, isPending, isError, refetch } = useQuery({
    queryKey: ["account"],
    // With no way through to the server, the door opens for whoever was signed in on this phone: what is
    // behind it then is only what the phone itself kept. The server still asks for the session at every step.
    queryFn: async () => {
      try {
        const account = await fetchAccount();
        keepAccount(account);
        return account;
      } catch (error) {
        const known = lastAccount();
        if (error instanceof Refused || !known?.signed_in) throw error;
        return known;
      }
    },
    staleTime: Infinity,
  });
  const enter = (account: Account) => {
    keepAccount(account);
    client.setQueryData(["account"], account);
  };

  if (!data) {
    return (
      <div className="app">
        <main className="page" aria-busy={isPending}>
          <Top />
          {isError ? (
            <div className="state">
              <p role="alert">{a.failed}</p>
              <button type="button" className="button" onClick={() => void refetch()}>
                {es.common.retry}
              </button>
            </div>
          ) : (
            <p className="visually-hidden" role="status">
              {a.loading}
            </p>
          )}
        </main>
      </div>
    );
  }
  if (!data.claimed) {
    return (
      <div className="app">
        <Claim onDone={enter} />
      </div>
    );
  }
  if (!data.signed_in) {
    return (
      <div className="app">
        <SignIn onDone={enter} />
      </div>
    );
  }
  return children;
}
