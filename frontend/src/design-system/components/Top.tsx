import { dayLine } from "../../lib/strings";

/** The head of a screen that opens the application: the logotype and, when it is known, the day. */
export function Top({ day }: { day?: string }) {
  return (
    <header className="top">
      <img className="logo" src="/brand/goodfood.svg" alt="goodfood" width="349" height="141" />
      {day && <time dateTime={day}>{dayLine(day)}</time>}
    </header>
  );
}
